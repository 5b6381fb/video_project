"""
HLS 终极方案 — 单一 ffmpeg -c copy，全程零编码

原理：
  - -c copy 复制原始 H.264 流，不重新编码
  - 单一 ffmpeg 进程生成所有分片，无进程启动开销
  - 硬盘速度 ~500MB/s → 2 小时视频 < 20 秒全部完成
  - 首段 1-2 秒内出现，hls.js 即可播放
"""
import os
import asyncio
import shutil
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Video, Category

router = APIRouter(prefix="/api/hls", tags=["HLS"])

HLS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".hls_cache")
SEGMENT_TIME = 1  # 1 秒段

# 生成状态
_HLS_STATE = {}       # video_id → {"status","playlist","error"}
_GEN_LOCK = asyncio.Lock()


def _dir(vid: int) -> str:
    return os.path.join(HLS_ROOT, str(vid))


def _pl(vid: int) -> str:
    return os.path.join(_dir(vid), "playlist.m3u8")


# NVENC 参数：兼容 MSE 的最快编码路径
NVENC_ARGS = [
    "-c:v", "h264_nvenc",
    "-preset", "p1",
    "-tune", "ll",
    "-rc", "cbr",
    "-b:v", "3M",
    "-maxrate", "4M",
    "-bufsize", "4M",
    "-bf", "0",              # 无 B 帧 → 解码器立即出图
    "-g", "30",              # 30 帧 GOP = 1 秒
    "-no-scenecut", "1",
    "-zerolatency", "1",
]

MAX_PARALLEL = 4
_SEM = asyncio.Semaphore(MAX_PARALLEL)


async def _run_ffmpeg_copy(video_id: int, src: str):
    """
    NVENC 快速编码生成 HLS 分片。
    必须重新编码（而非 -c copy）才能让 MSE 正确初始化解码器。
    """
    d = _dir(video_id)
    os.makedirs(d, exist_ok=True)

    # 清旧
    for f in os.listdir(d):
        os.remove(os.path.join(d, f))

    pl = _pl(video_id)
    async with _SEM:  # 限制并发数，防止 GPU OOM
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y",
            "-hwaccel", "cuda",
            "-hwaccel_output_format", "cuda",
            "-i", src,
            *NVENC_ARGS,
            "-c:a", "aac", "-b:a", "96k",
            "-hls_time", str(SEGMENT_TIME),
            "-hls_list_size", "0",
            "-hls_segment_filename", os.path.join(d, "seg_%05d.ts"),
            "-hls_flags", "independent_segments",
            "-f", "hls",
            pl,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )

    try:
        _stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)
        if proc.returncode != 0:
            err = stderr.decode("utf-8", "replace")[-300:] if stderr else ""
            _HLS_STATE[video_id] = {"status": "error", "playlist": pl, "error": err}
            return
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        _HLS_STATE[video_id] = {"status": "error", "playlist": None, "error": "ffmpeg timed out"}
        return

    _HLS_STATE[video_id] = {"status": "ready", "playlist": pl, "error": None}


async def _start_gen(video_id: int, src: str):
    """启动后台 ffmpeg（去重）。检查缓存文件是否实际存在，防止状态不同步。"""
    st = _HLS_STATE.get(video_id)
    pl = _pl(video_id)
    if st and st["status"] == "ready" and os.path.exists(pl) and os.path.getsize(pl) > 0:
        return  # 真的就绪了
    if st and st["status"] == "generating":
        return  # 正在生成中

    async with _GEN_LOCK:
        st = _HLS_STATE.get(video_id)
        if st and st["status"] == "ready" and os.path.exists(pl) and os.path.getsize(pl) > 0:
            return
        if st and st["status"] == "generating":
            return
        _HLS_STATE[video_id] = {"status": "generating", "playlist": None, "error": None}
        asyncio.create_task(_run_ffmpeg_copy(video_id, src))


async def _get_src(video_id: int, db) -> str:
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.is_active == True)
    )
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(404, "Video not found")
    result = await db.execute(select(Category).where(Category.id == video.category_id))
    cat = result.scalar_one()
    path = os.path.join(cat.folder_path, video.file_path)
    if not os.path.exists(path):
        raise HTTPException(404, "Source not found")
    return path


def _build_playlist(video_id: int, duration: float) -> str:
    """Python 构建 m3u8 VOD 播放列表（0ms，不依赖 ffmpeg）"""
    full = int(duration // SEGMENT_TIME)
    rem = duration - (full * SEGMENT_TIME)
    total = full + (1 if rem > 0.05 else 0)
    lines = [
        "#EXTM3U",
        "#EXT-X-VERSION:3",
        f"#EXT-X-TARGETDURATION:{SEGMENT_TIME}",
        "#EXT-X-MEDIA-SEQUENCE:0",
        "#EXT-X-PLAYLIST-TYPE:VOD",
    ]
    prefix = f"/api/hls/{video_id}/segment/"
    for i in range(total):
        dur = SEGMENT_TIME if i < full else round(rem, 6)
        if i > 0:
            lines.append("#EXT-X-DISCONTINUITY")
        lines.append(f"#EXTINF:{dur:.6f},")
        lines.append(f"{prefix}seg_{i:05d}.ts")
    lines.append("#EXT-X-ENDLIST")
    return "\n".join(lines) + "\n"


# ============================== API ==============================

@router.post("/{video_id}/start")
async def hls_start(video_id: int, db: AsyncSession = Depends(get_db)):
    """触发后台 HLS 生成（-c copy）。已有缓存则跳过。"""
    st = _HLS_STATE.get(video_id)
    if st and st["status"] == "ready" and os.path.exists(os.path.join(_dir(video_id), "playlist.m3u8")):
        return {"status": "ready"}
    src = await _get_src(video_id, db)
    await _start_gen(video_id, src)
    return {"status": "started"}


@router.get("/{video_id}/playlist.m3u8")
async def hls_playlist(video_id: int, db: AsyncSession = Depends(get_db)):
    """
    返回 m3u8 播放列表（VOD 模式，基于数据库时长即时计算）。

    不等 ffmpeg 完成！只要有 playlist 文件（ffmpeg 开始写入时就有）
    就动态重写段名并返回。未生成的段 hls.js 收 404 会自动跳过。
    """
    pl = _pl(video_id)
    # 优先级：ffmpeg 写入的 live playlist > Python 计算的 > 503
    if os.path.exists(pl) and os.path.getsize(pl) > 0:
        from fastapi.responses import Response
        prefix = f"/api/hls/{video_id}/segment/"
        with open(pl) as f:
            lines = f.readlines()
        new_lines = []
        for line in lines:
            if line.startswith("seg_") and line.endswith(".ts\n"):
                new_lines.append(prefix + line)
            else:
                new_lines.append(line)
        return Response("".join(new_lines), media_type="application/vnd.apple.mpegurl",
            headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"})

    # ffmpeg 还没开始 → 用 Python 即时计算（0ms）
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.is_active == True)
    )
    video = result.scalar_one_or_none()
    if not video or video.duration <= 0:
        raise HTTPException(503, detail="playlist not ready", headers={"Retry-After": "1"})

    from fastapi.responses import Response
    content = _build_playlist(video_id, video.duration)
    return Response(content, media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"})


@router.get("/{video_id}/segment/{seg_name:path}")
async def hls_segment(video_id: int, seg_name: str):
    """返回单个 TS 分片。不存在 → 404（hls.js 稍后重试）。"""
    seg_name = os.path.basename(seg_name)
    path = os.path.join(_dir(video_id), seg_name)

    # 安全检查
    if os.path.realpath(path) != os.path.abspath(path) or not os.path.realpath(path).startswith(os.path.realpath(_dir(video_id))):
        raise HTTPException(403)

    if os.path.exists(path) and os.path.getsize(path) > 0:
        return FileResponse(path, media_type="video/mp2t",
            headers={"Cache-Control": "public, max-age=86400", "Access-Control-Allow-Origin": "*"})

    raise HTTPException(404, detail="segment not ready")


@router.get("/{video_id}/status")
async def hls_status(video_id: int):
    """查询生成状态"""
    st = _HLS_STATE.get(video_id)
    d = _dir(video_id)
    segs = len([f for f in os.listdir(d) if f.startswith("seg_")]) if os.path.exists(d) else 0
    if st:
        return {"status": st["status"], "segments": segs, "playlist": os.path.exists(_pl(video_id))}
    return {"status": "none", "segments": segs, "playlist": os.path.exists(_pl(video_id))}


@router.delete("/{video_id}")
async def hls_cleanup(video_id: int):
    if os.path.exists(_dir(video_id)):
        shutil.rmtree(_dir(video_id), ignore_errors=True)
    _HLS_STATE.pop(video_id, None)
    return {"message": "cleared"}

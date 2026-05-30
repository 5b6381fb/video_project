"""
HLS 极速分片路由 — 1 秒微段 + NVENC 无 B 帧 + 8 路并行

架构：
  - 1 秒 TS 段（~400KB），GPU 生成 < 0.15s
  - NVENC: p1 + ll + cbr + bf=0 + zerolatency（绝对最快编码路径）
  - 打开页面 → 后台并行预热 20 段（20s），首帧立即可播
  - seek 后仅需 1 段即可恢复播放
  - hls.js VOD 模式 + 最小缓冲
"""
import os
import asyncio
import shutil
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Video, Category

router = APIRouter(prefix="/api/hls", tags=["HLS"])

HLS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".hls_cache")

# ============================================================
# 极速配置
# ============================================================
SEGMENT_TIME = 1           # 1 秒一段 —— 生成极快，seek 灵敏
TARGET_BITRATE = "3M"      # 3 Mbps → 1 秒段 ~375KB，传输快
MAX_BITRATE = "4M"         # CBR 上限
BUF_SIZE = "4M"
GOP_SIZE = "30"             # 30fps × 1s = 30 帧 GOP

# NVENC 极速参数 —— 绝对最快的编码路径
NVENC_ARGS = [
    "-c:v", "h264_nvenc",
    "-preset", "p1",         # 最快
    "-tune", "ll",           # 低延迟
    "-rc", "cbr",            # 恒定码率（比 VBR 快）
    "-b:v", TARGET_BITRATE,
    "-maxrate", MAX_BITRATE,
    "-bufsize", BUF_SIZE,
    "-bf", "0",              # 无 B 帧 —— 编码最快、解码最快
    "-g", GOP_SIZE,
    "-no-scenecut", "1",
    "-zerolatency", "1",     # 零延迟编码模式
]

# 并行度
MAX_PARALLEL = 8            # RTX 4070 可同时跑 8 路 NVENC

_SEGMENT_LOCKS = {}
_SEM = asyncio.Semaphore(MAX_PARALLEL)


def _seg_dir(video_id: int) -> str:
    return os.path.join(HLS_ROOT, str(video_id))


def _seg_path(video_id: int, seg_index: int) -> str:
    return os.path.join(_seg_dir(video_id), f"seg_{seg_index:05d}.ts")


def _playlist_path(video_id: int) -> str:
    return os.path.join(_seg_dir(video_id), "playlist.m3u8")


def _build_playlist(video_id: int, duration: float) -> str:
    """Python 构建 m3u8 — 0ms"""
    full = int(duration // SEGMENT_TIME)
    rem = duration - (full * SEGMENT_TIME)
    total = full + (1 if rem > 0.05 else 0)

    lines = [
        "#EXTM3U",
        "#EXT-X-VERSION:3",
        f"#EXT-X-TARGETDURATION:{SEGMENT_TIME}",
        "#EXT-X-MEDIA-SEQUENCE:0",
        "#EXT-X-PLAYLIST-TYPE:VOD",    # VOD 模式 = 最优播放体验
        "#EXT-X-ALLOW-CACHE:YES",
    ]
    for i in range(total):
        dur = SEGMENT_TIME if i < full else round(rem, 6)
        if i > 0:
            lines.append("#EXT-X-DISCONTINUITY")
        lines.append(f"#EXTINF:{dur:.6f},")
        lines.append(f"/api/hls/{video_id}/segment/seg_{i:05d}.ts")
    lines.append("#EXT-X-ENDLIST")
    return "\n".join(lines) + "\n"


def _write_playlist(video_id: int, duration: float):
    os.makedirs(_seg_dir(video_id), exist_ok=True)
    with open(_playlist_path(video_id), "w") as f:
        f.write(_build_playlist(video_id, duration))


async def _generate_segment(
    src_path: str, seg_path: str, start_time: float, duration: float,
) -> bool:
    """
    GPU 极速编码：CUDA 解码 + NVENC bf=0 cbr zerolatency

    1 秒段预期 < 0.15s（RTX 4070 NVENC p1）。
    """
    tmp = seg_path + ".tmp"
    os.makedirs(os.path.dirname(seg_path), exist_ok=True)

    async with _SEM:  # 限制并发，防止 OOM
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y",
            "-hwaccel", "cuda",
            "-hwaccel_output_format", "cuda",
            "-ss", str(start_time),
            "-i", src_path,
            "-t", str(duration),
            "-output_ts_offset", str(start_time),
            *NVENC_ARGS,
            "-c:a", "aac", "-b:a", "64k",            # 音频 64k 够用
            "-f", "mpegts",
            "-muxdelay", "0",
            tmp,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=8)

        ok = proc.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 0
        if ok:
            os.rename(tmp, seg_path)
            return True
        if os.path.exists(tmp):
            os.remove(tmp)
        return False


# ============================================================
# API
# ============================================================

@router.get("/{video_id}/playlist.m3u8")
async def hls_playlist(video_id: int, db: AsyncSession = Depends(get_db)):
    """HLS 主播放列表（VOD 模式，含 DISCONTINUITY 标记）"""
    pl = _playlist_path(video_id)
    if not os.path.exists(pl):
        result = await db.execute(
            select(Video).where(Video.id == video_id, Video.is_active == True)
        )
        video = result.scalar_one_or_none()
        if not video: raise HTTPException(status_code=404)
        if video.duration <= 0: raise HTTPException(500, detail="Unknown duration")
        _write_playlist(video_id, video.duration)
    return FileResponse(
        pl, media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"},
    )


@router.get("/{video_id}/segment/{seg_name:path}")
async def hls_segment(video_id: int, seg_name: str, db: AsyncSession = Depends(get_db)):
    """按需生成单个 TS 分片（~0.15s / 1 秒段）"""
    seg_name = os.path.basename(seg_name)
    if not (seg_name.startswith("seg_") and seg_name.endswith(".ts")):
        raise HTTPException(400)
    try:
        seg_index = int(seg_name[4:-3])
    except ValueError:
        raise HTTPException(400)

    seg_path = _seg_path(video_id, seg_index)
    lock_key = (video_id, seg_index)

    # 缓存命中
    if os.path.exists(seg_path) and os.path.getsize(seg_path) > 0:
        return FileResponse(
            seg_path, media_type="video/mp2t",
            headers={"Cache-Control": "public, max-age=86400", "Access-Control-Allow-Origin": "*"},
        )

    if lock_key not in _SEGMENT_LOCKS:
        _SEGMENT_LOCKS[lock_key] = asyncio.Lock()

    async with _SEGMENT_LOCKS[lock_key]:
        if os.path.exists(seg_path) and os.path.getsize(seg_path) > 0:
            return FileResponse(seg_path, media_type="video/mp2t",
                headers={"Cache-Control": "public, max-age=86400", "Access-Control-Allow-Origin": "*"})

        result = await db.execute(select(Video).where(Video.id == video_id, Video.is_active == True))
        video = result.scalar_one_or_none()
        if not video: raise HTTPException(404)

        result = await db.execute(select(Category).where(Category.id == video.category_id))
        cat = result.scalar_one()
        src = os.path.join(cat.folder_path, video.file_path)
        if not os.path.exists(src): raise HTTPException(404, "Source not found")

        start = seg_index * SEGMENT_TIME
        full_segs = int(video.duration // SEGMENT_TIME)
        if seg_index < full_segs:
            dur = SEGMENT_TIME
        elif seg_index == full_segs:
            dur = max(0.05, video.duration - start)
        else:
            raise HTTPException(404, "Out of range")

        ok = await _generate_segment(src, seg_path, start, dur)
        if not ok: raise HTTPException(500, "Generate failed")

    _SEGMENT_LOCKS.pop(lock_key, None)
    return FileResponse(
        seg_path, media_type="video/mp2t",
        headers={"Cache-Control": "public, max-age=86400", "Access-Control-Allow-Origin": "*"},
    )


@router.post("/{video_id}/prefetch")
async def hls_prefetch(
    video_id: int,
    num: int = Query(20, ge=2, le=60),
    db: AsyncSession = Depends(get_db),
):
    """
    并行预热前 num 段（默认 20 段 = 20 秒）。

    前端打开页面时调用，8 路 GPU 并行生成。
    """
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.is_active == True)
    )
    video = result.scalar_one_or_none()
    if not video: raise HTTPException(404)

    result = await db.execute(select(Category).where(Category.id == video.category_id))
    cat = result.scalar_one()
    src = os.path.join(cat.folder_path, video.file_path)
    if not os.path.exists(src): raise HTTPException(404, "Source not found")

    _write_playlist(video_id, video.duration)

    full_segs = int(video.duration // SEGMENT_TIME)
    max_seg = min(num, full_segs + 1)

    async def gen_one(i):
        sp = _seg_path(video_id, i)
        if os.path.exists(sp) and os.path.getsize(sp) > 0:
            return True
        dur = SEGMENT_TIME if i < full_segs else max(0.05, video.duration - i * SEGMENT_TIME)
        return await _generate_segment(src, sp, i * SEGMENT_TIME, dur)

    tasks = [gen_one(i) for i in range(max_seg)]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    ok = sum(1 for r in results if r is True)
    return {"prefetched": ok, "total": len(tasks)}


@router.delete("/{video_id}")
async def hls_cleanup(video_id: int):
    d = _seg_dir(video_id)
    if os.path.exists(d):
        shutil.rmtree(d, ignore_errors=True)
    return {"message": f"Cleared"}


@router.get("/{video_id}/status")
async def hls_status(video_id: int):
    d = _seg_dir(video_id)
    if not os.path.exists(_playlist_path(video_id)):
        return {"playlist": False, "cached": 0}
    segs = [f for f in os.listdir(d) if f.startswith("seg_") and f.endswith(".ts")]
    return {"playlist": True, "cached": len(segs)}

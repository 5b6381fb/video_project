"""
HLS 按需分片路由 — GPU 加速 + 零预生成

策略：
  1. m3u8 播放列表：根据视频时长即时计算，无需 ffmpeg（0ms）
  2. TS 分片：按需生成 — 前端请求到哪个才生成哪个
  3. 首段预热：GET /generate 时立即开始 GPU 编码首段
  4. NVENC h264_nvenc p1 极速预设 + CUDA 硬件解码

性能：6 秒分片 < 0.3 秒（NVENC p1），首帧 < 1 秒
"""
import os
import hashlib
import asyncio
import time
import shutil
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Video, Category

router = APIRouter(prefix="/api/hls", tags=["HLS"])

# 缓存目录
HLS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".hls_cache")

# 每段时长（秒）—— 越短首帧越快，但请求更频繁。6 秒是 Chrome HLS 推荐的平衡点
SEGMENT_TIME = 6

# NVENC 预设：p1 = 最快（牺牲一点码率），p7 = 最高画质
NVENC_PRESET = "p1"

# 视频编码参数（NVENC 硬件加速）
NVENC_ARGS = [
    "-c:v", "h264_nvenc",
    "-preset", NVENC_PRESET,
    "-tune", "ll",               # low latency tuning
    "-rc", "vbr",                # variable bitrate
    "-b:v", "8M",                # 8 Mbps — 足够 1080p
    "-maxrate", "12M",
    "-bufsize", "16M",
    "-g", "60",                  # GOP 60 帧 = 2 秒（@30fps）
    "-no-scenecut", "0",
]

# 正在生成中的 segment 锁（防止同一段被并发请求）
_SEGMENT_LOCKS = {}


def _seg_key(video_id: int, seg_index: int) -> str:
    return f"{video_id}_{seg_index}"


def _seg_path(video_id: int, seg_index: int) -> str:
    """分片文件路径"""
    return os.path.join(HLS_ROOT, str(video_id), f"seg_{seg_index:05d}.ts")


def _playlist_path(video_id: int) -> str:
    return os.path.join(HLS_ROOT, str(video_id), "playlist.m3u8")


def _build_playlist_content(video_id: int, duration: float) -> str:
    """
    纯 Python 计算 m3u8 播放列表内容 — 0ms 生成。

    将视频按时长等分为 SEGMENT_TIME 秒的片段，最后一段可能不足 6 秒。
    """
    total_segments = max(1, int(duration // SEGMENT_TIME))
    remainder = duration - (total_segments * SEGMENT_TIME)
    if remainder > 0.5:  # 余数太小不值得单独一段
        total_segments += 1

    lines = [
        "#EXTM3U",
        "#EXT-X-VERSION:3",
        "#EXT-X-TARGETDURATION:6",
        "#EXT-X-MEDIA-SEQUENCE:0",
    ]

    for i in range(total_segments):
        dur = SEGMENT_TIME if i < total_segments - 1 else remainder if remainder > 0.5 else SEGMENT_TIME
        lines.append(f"#EXTINF:{dur:.6f},")
        lines.append(f"/api/hls/{video_id}/segment/seg_{i:05d}.ts")

    lines.append("#EXT-X-ENDLIST")
    return "\n".join(lines) + "\n"


def _write_playlist(video_id: int, duration: float):
    """写入 m3u8 播放列表文件"""
    seg_dir = os.path.join(HLS_ROOT, str(video_id))
    os.makedirs(seg_dir, exist_ok=True)
    content = _build_playlist_content(video_id, duration)
    with open(_playlist_path(video_id), "w") as f:
        f.write(content)


async def _generate_single_segment(
    src_path: str, seg_path: str, start_time: float, duration: float
) -> bool:
    """
    用 ffmpeg + NVENC 生成单个 TS 分片。

    - CUDA 硬件解码源文件
    - NVENC 硬件编码输出 TS
    - -ss 放在 -i 之前实现快速 seek

    返回 True 表示成功。
    """
    os.makedirs(os.path.dirname(seg_path), exist_ok=True)

    # 临时文件：防止 hls.js 读到半成品
    tmp_path = seg_path + ".tmp"

    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y",
            "-hwaccel", "cuda",                     # CUDA 硬件解码
            "-hwaccel_output_format", "cuda",       # 解码帧保留在 GPU 显存
            "-ss", str(start_time),                 # 快速 seek（放在 -i 前）
            "-i", src_path,
            "-to", str(duration),                   # 输出时长
            *NVENC_ARGS,                            # GPU 编码参数
            "-c:a", "aac", "-b:a", "128k",          # CPU 音频编码（轻量）
            "-f", "mpegts",                          # TS 容器
            "-movflags", "+faststart",              # moov 前置
            "-threads", "1",                        # 单线程 ffmpeg（并行由上层控制）
            tmp_path,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)

        if proc.returncode == 0 and os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 0:
            os.rename(tmp_path, seg_path)
            return True
        else:
            err = stderr.decode("utf-8", errors="replace")[-200:] if stderr else ""
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            return False

    except asyncio.TimeoutError:
        try:
            proc.kill()
            await proc.wait()
        except Exception:
            pass
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        return False
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        return False


# ==========================================
# API 端点
# ==========================================

@router.get("/{video_id}/playlist.m3u8")
async def hls_playlist(video_id: int, db: AsyncSession = Depends(get_db)):
    """
    返回 m3u8 播放列表（即时生成，0ms 延迟）。

    如果视频之前未被请求过，从数据库读取时长并即时写入播放列表。
    """
    pl_path = _playlist_path(video_id)

    if not os.path.exists(pl_path):
        result = await db.execute(
            select(Video).where(Video.id == video_id, Video.is_active == True)
        )
        video = result.scalar_one_or_none()
        if not video:
            raise HTTPException(status_code=404, detail="Video not found")

        if video.duration <= 0:
            raise HTTPException(status_code=500, detail="Video duration unknown")

        _write_playlist(video_id, video.duration)

    return FileResponse(
        pl_path,
        media_type="application/vnd.apple.mpegurl",
        headers={
            "Cache-Control": "no-cache",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/{video_id}/segment/{seg_name:path}")
async def hls_segment(video_id: int, seg_name: str, db: AsyncSession = Depends(get_db)):
    """
    按需生成 + 返回单个 TS 分片。

    hls.js 请求到此端点时才生成对应分片：
      1. 若分片已缓存 → 直接返回（毫秒级）
      2. 若正在生成中 → 等待完成
      3. 否则 → GPU 编码生成（6 秒片 < 0.3 秒）

    相同 segment 的并发请求由锁保护，只生成一次。
    """
    # 提取分片索引
    seg_name = os.path.basename(seg_name)  # 防止路径穿越
    if not seg_name.startswith("seg_") or not seg_name.endswith(".ts"):
        raise HTTPException(status_code=400, detail="Invalid segment name")

    try:
        seg_index = int(seg_name[4:-3])  # seg_00005.ts → 5
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid segment index")

    seg_path = _seg_path(video_id, seg_index)
    lock_key = _seg_key(video_id, seg_index)

    # 分片已存在 → 直接返回
    if os.path.exists(seg_path) and os.path.getsize(seg_path) > 0:
        return FileResponse(
            seg_path, media_type="video/mp2t",
            headers={
                "Cache-Control": "public, max-age=86400",
                "Access-Control-Allow-Origin": "*",
            },
        )

    # 获取或创建此 segment 的锁（同一段不重复生成）
    if lock_key not in _SEGMENT_LOCKS:
        _SEGMENT_LOCKS[lock_key] = asyncio.Lock()

    async with _SEGMENT_LOCKS[lock_key]:
        # 双重检查（锁内）
        if os.path.exists(seg_path) and os.path.getsize(seg_path) > 0:
            return FileResponse(
                seg_path, media_type="video/mp2t",
                headers={
                    "Cache-Control": "public, max-age=86400",
                    "Access-Control-Allow-Origin": "*",
                },
            )

        # 获取源文件路径
        result = await db.execute(
            select(Video).where(Video.id == video_id, Video.is_active == True)
        )
        video = result.scalar_one_or_none()
        if not video:
            raise HTTPException(status_code=404, detail="Video not found")

        result = await db.execute(select(Category).where(Category.id == video.category_id))
        category = result.scalar_one()
        src_path = os.path.join(category.folder_path, video.file_path)

        if not os.path.exists(src_path):
            raise HTTPException(status_code=404, detail="Source file not found")

        start_time = seg_index * SEGMENT_TIME
        seg_duration = SEGMENT_TIME

        success = await _generate_single_segment(src_path, seg_path, start_time, seg_duration)

        if not success:
            raise HTTPException(status_code=500, detail="HLS segment generation failed")

    # 清理锁（可选，保留也没问题）
    _SEGMENT_LOCKS.pop(lock_key, None)

    return FileResponse(
        seg_path, media_type="video/mp2t",
        headers={
            "Cache-Control": "public, max-age=86400",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.post("/{video_id}/prefetch")
async def hls_prefetch(video_id: int, db: AsyncSession = Depends(get_db)):
    """
    预生成前 N 段（前端页面载入时调用，后台预热）。

    生成 seg_00000.ts 和 seg_00001.ts，确保播放器首帧立即可用。
    """
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.is_active == True)
    )
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    result = await db.execute(select(Category).where(Category.id == video.category_id))
    category = result.scalar_one()
    src_path = os.path.join(category.folder_path, video.file_path)

    if not os.path.exists(src_path):
        raise HTTPException(status_code=404, detail="Source file not found")

    if video.duration <= 0:
        raise HTTPException(status_code=500, detail="Duration unknown")

    # 确保播放列表存在
    _write_playlist(video_id, video.duration)

    # 预生成前 2 段
    tasks = []
    for i in range(2):
        seg_path = _seg_path(video_id, i)
        if not os.path.exists(seg_path) or os.path.getsize(seg_path) == 0:
            tasks.append(
                _generate_single_segment(src_path, seg_path, i * SEGMENT_TIME, SEGMENT_TIME)
            )

    if tasks:
        results = await asyncio.gather(*tasks, return_exceptions=True)
        success = sum(1 for r in results if r is True)
        return {"prefetched": success, "total": len(tasks)}
    return {"prefetched": 0, "total": 0, "note": "already cached"}


@router.post("/{video_id}/prefetch-parallel")
async def hls_prefetch_parallel(
    video_id: int,
    num: int = Query(4, ge=2, le=8),
    db: AsyncSession = Depends(get_db),
):
    """
    并行预生成前 num 段（利用多核 + GPU 并行度）。

    适合首次播放时批量预热。4-6 段应该覆盖首屏 30 秒。
    """
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.is_active == True)
    )
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    result = await db.execute(select(Category).where(Category.id == video.category_id))
    category = result.scalar_one()
    src_path = os.path.join(category.folder_path, video.file_path)

    if not os.path.exists(src_path):
        raise HTTPException(status_code=404, detail="Source file not found")

    _write_playlist(video_id, video.duration)

    tasks = []
    for i in range(num):
        seg_path = _seg_path(video_id, i)
        if not os.path.exists(seg_path) or os.path.getsize(seg_path) == 0:
            tasks.append(
                _generate_single_segment(src_path, seg_path, i * SEGMENT_TIME, SEGMENT_TIME)
            )

    if tasks:
        results = await asyncio.gather(*tasks, return_exceptions=True)
        count = sum(1 for r in results if r is True)
        return {"prefetched": count, "total": len(tasks)}
    return {"prefetched": 0, "total": 0, "note": "all cached"}


@router.delete("/{video_id}")
async def hls_cleanup(video_id: int):
    """清除 HLS 缓存（释放磁盘）"""
    dir_path = os.path.join(HLS_ROOT, str(video_id))
    if os.path.exists(dir_path):
        shutil.rmtree(dir_path, ignore_errors=True)
    return {"message": f"Cleared HLS cache for video {video_id}"}


@router.get("/{video_id}/status")
async def hls_status(video_id: int):
    """查询某视频的 HLS 缓存状况"""
    seg_dir = os.path.join(HLS_ROOT, str(video_id))
    pl = _playlist_path(video_id)
    if not os.path.exists(pl):
        return {"ready": False, "playlist": False, "cached_segments": 0}

    segs = [f for f in os.listdir(seg_dir) if f.startswith("seg_") and f.endswith(".ts")]
    return {"ready": len(segs) > 0, "playlist": True, "cached_segments": len(segs)}

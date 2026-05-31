"""
HLS JIT 实时切片路由 — 按需 GPU 编码，边切边播

策略：
  1. m3u8 播放列表：Python 从数据库时长即时计算（0ms，无 ffmpeg）
  2. TS 分片：按需生成 —— 请求到哪一段才 GPU 编码哪一段
  3. NVENC h264_nvenc p1 + bf=0 + zerolatency → 1 秒段 < 0.2s
  4. DISCONTINUITY 标记：每个段独立 PTS，hls.js 正确跳转
  5. LRU 缓存：最多保留 120 段（2 分钟），超出自动驱逐旧段
"""
import os
import asyncio
import shutil
import time
from collections import OrderedDict
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Video, Category

router = APIRouter(prefix="/api/hls", tags=["HLS"])

HLS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".hls_cache")
SEGMENT_TIME = 1  # 1 秒段，seek 最灵敏

# NVENC 极速参数
NVENC_ARGS = [
    "-c:v", "h264_nvenc",
    "-preset", "p1",
    "-tune", "ll",
    "-rc", "cbr",
    "-b:v", "3M",
    "-maxrate", "4M",
    "-bufsize", "4M",
    "-bf", "0",
    "-g", "30",
    "-no-scenecut", "1",
    "-zerolatency", "1",
]

# 并发控制
MAX_PARALLEL = 12  # RTX 4070 可同时跑 12 路 NVENC
_SEM = asyncio.Semaphore(MAX_PARALLEL)

# 段生成锁：防止同一段被并发生成
_SEGMENT_LOCKS = {}

# LRU 缓存：每段被访问后更新顺序，超出上限驱逐旧段
_LRU = {}  # video_id → OrderedDict(seg_index → timestamp)
_LRU_LOCK = asyncio.Lock()
MAX_SEGMENTS = 6000  # 每个视频最多保留 6000 段（100 分钟）


def _dir(vid: int) -> str:
    return os.path.join(HLS_ROOT, str(vid))


def _seg_path(vid: int, idx: int) -> str:
    return os.path.join(_dir(vid), f"seg_{idx:05d}.ts")


def _pl_path(vid: int) -> str:
    return os.path.join(_dir(vid), "playlist.m3u8")


def _build_playlist(video_id: int, duration: float) -> str:
    """纯 Python 计算 m3u8 — 0ms，无 ffmpeg"""
    full = int(duration // SEGMENT_TIME)
    rem = duration - (full * SEGMENT_TIME)
    total = full + (1 if rem > 0.05 else 0)
    prefix = f"/api/hls/{video_id}/segment/"
    lines = [
        "#EXTM3U",
        "#EXT-X-VERSION:3",
        f"#EXT-X-TARGETDURATION:{SEGMENT_TIME}",
        "#EXT-X-MEDIA-SEQUENCE:0",
        "#EXT-X-PLAYLIST-TYPE:VOD",
    ]
    for i in range(total):
        dur = SEGMENT_TIME if i < full else round(rem, 6)
        # -output_ts_offset 保证 PTS 连续，无需 DISCONTINUITY
        lines.append(f"#EXTINF:{dur:.6f},")
        lines.append(f"{prefix}seg_{i:05d}.ts")
    lines.append("#EXT-X-ENDLIST")
    return "\n".join(lines) + "\n"


async def _touch_lru(video_id: int, seg_index: int):
    """标记段最近被访问。超出限制驱逐旧段。"""
    global _LRU
    n = seg_index  # 用于闭包
    async with _LRU_LOCK:
        if video_id not in _LRU:
            _LRU[video_id] = OrderedDict()
        # 调试：打印当前 LRU 状态
        old_len = len(_LRU[video_id])
        _LRU[video_id][seg_index] = time.time()
        _LRU[video_id].move_to_end(seg_index)
        # 检查是否意外触发驱逐
        if len(_LRU[video_id]) > MAX_SEGMENTS:
            import logging
            logging.warning(f"LRU evict for video {video_id}: {len(_LRU[video_id])} > {MAX_SEGMENTS}")
            while len(_LRU[video_id]) > MAX_SEGMENTS:
                old, _ = _LRU[video_id].popitem(last=False)
                old_path = _seg_path(video_id, old)
                try:
                    if os.path.exists(old_path):
                        os.remove(old_path)
                except OSError:
                    pass


async def _generate_segment(video_id: int, src: str, start_time: float, duration: float, seg_path: str) -> bool:
    """GPU 编码单个 TS 分片（NVENC p1 + CUDA 硬解）

    每个段独立编码，PTS 从 0 开始。m3u8 中 DISCONTINUITY 标记
    告知 hls.js 时间戳不连续。
    """
    os.makedirs(os.path.dirname(seg_path), exist_ok=True)
    tmp = seg_path + ".tmp"

    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y",
        "-hwaccel", "cuda",
        "-hwaccel_output_format", "cuda",
        "-ss", str(start_time),
        "-i", src,
        "-t", str(duration),
        "-output_ts_offset", str(start_time),  # PTS 连续，无需 DISCONTINUITY
        "-muxdelay", "0",
        *NVENC_ARGS,
        "-c:a", "aac", "-b:a", "64k",
        "-f", "mpegts",
        "-muxdelay", "0",
        tmp,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    _stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)

    if proc.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 0:
        os.rename(tmp, seg_path)
        return True
    if os.path.exists(tmp):
        os.remove(tmp)
    return False


async def _get_src(video_id: int, db: AsyncSession) -> str:
    result = await db.execute(select(Video).where(Video.id == video_id, Video.is_active == True))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(404, "Video not found")
    result = await db.execute(select(Category).where(Category.id == video.category_id))
    cat = result.scalar_one()
    path = os.path.join(cat.folder_path, video.file_path)
    if not os.path.exists(path):
        raise HTTPException(404, "Source not found")
    return path


# ============================== API ==============================

@router.get("/{video_id}/playlist.m3u8")
async def hls_playlist(video_id: int, db: AsyncSession = Depends(get_db)):
    """m3u8 播放列表（Python 即时计算，0ms）"""
    result = await db.execute(select(Video).where(Video.id == video_id, Video.is_active == True))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(404, "Video not found")
    if video.duration <= 0:
        raise HTTPException(500, "Unknown duration")

    content = _build_playlist(video_id, video.duration)
    return Response(content, media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"})


@router.get("/{video_id}/segment/{seg_name:path}")
async def hls_segment(video_id: int, seg_name: str, db: AsyncSession = Depends(get_db)):
    """按需生成单个 TS 分片（JIT 实时切片，~0.2s）"""
    seg_name = os.path.basename(seg_name)
    if not (seg_name.startswith("seg_") and seg_name.endswith(".ts")):
        raise HTTPException(400, "Bad segment name")

    try:
        seg_index = int(seg_name[4:-3])
    except ValueError:
        raise HTTPException(400, "Bad segment index")

    seg_path = _seg_path(video_id, seg_index)
    lock_key = (video_id, seg_index)

    # 缓存命中 → 更新 LRU 并直接返回
    if os.path.exists(seg_path) and os.path.getsize(seg_path) > 0:
        return FileResponse(seg_path, media_type="video/mp2t",
            headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"})

    # 未缓存 → 创建段级锁（防止并发重复生成）
    if lock_key not in _SEGMENT_LOCKS:
        _SEGMENT_LOCKS[lock_key] = asyncio.Lock()

    async with _SEGMENT_LOCKS[lock_key]:
        # 双重检查
        if os.path.exists(seg_path) and os.path.getsize(seg_path) > 0:
            return FileResponse(seg_path, media_type="video/mp2t",
                headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"})

        # 查源文件
        src = await _get_src(video_id, db)

        # 计算此段的起止时间
        start = seg_index * SEGMENT_TIME
        result = await db.execute(select(Video).where(Video.id == video_id))
        v = result.scalar_one()
        full_segs = int(v.duration // SEGMENT_TIME)
        if seg_index < full_segs:
            dur = SEGMENT_TIME
        elif seg_index == full_segs:
            dur = max(0.05, v.duration - start)
        else:
            raise HTTPException(416, "Segment out of range")

        # GPU 生成
        ok = await _generate_segment(video_id, src, start, dur, seg_path)
        if not ok:
            raise HTTPException(500, "Segment generation failed")

    _SEGMENT_LOCKS.pop(lock_key, None)
    # await _touch_lru(video_id, seg_index)  # 调试：临时禁用 LRU

    return FileResponse(seg_path, media_type="video/mp2t",
        headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"})


@router.get("/{video_id}/status")
async def hls_status(video_id: int):
    """查询某视频的 HLS 缓存状况"""
    d = _dir(video_id)
    segs = len([f for f in os.listdir(d) if f.startswith("seg_")]) if os.path.exists(d) else 0
    return {"cached_segments": segs}


@router.delete("/{video_id}")
async def hls_cleanup(video_id: int):
    """清除 HLS 缓存"""
    d = _dir(video_id)
    if os.path.exists(d):
        shutil.rmtree(d, ignore_errors=True)
    _LRU.pop(video_id, None)
    return {"message": "cleared"}

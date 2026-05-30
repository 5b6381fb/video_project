"""
HLS 按需分片路由 — GPU 加速 + 2 秒微段

策略：
  1. m3u8 播放列表：Python 即时计算（0ms）
  2. TS 分片：2 秒一段，NVENC GPU 编码，每段 < 0.2s
  3. 前端打开 → 并行预热前 12 段（24s 内容）
  4. hls.js 拉动进度条 → 按需生成目标段，< 0.2s 响应
  5. L1 缓存（最近 48 段）优先驱逐 + 磁盘持久化
"""
import os
import asyncio
import shutil
import threading
from collections import OrderedDict
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Video, Category

router = APIRouter(prefix="/api/hls", tags=["HLS"])

HLS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".hls_cache")

# ============================================================
# 核心配置 — 平衡速度与体积
# ============================================================
SEGMENT_TIME = 2        # 每段 2 秒 —— 段越小，生成越快，响应越灵敏
TARGET_BITRATE = "4M"   # 4 Mbps —— 2 秒段 ~1MB，传输快
MAX_BITRATE = "6M"      # VBR 上限
BUF_SIZE = "8M"          # 编码缓冲区
GOP_SIZE = "60"          # 30fps × 2s = 60 帧一个关键帧组

NVENC_ARGS = [
    "-c:v", "h264_nvenc",
    "-preset", "p1",           # 最快速度
    "-tune", "ll",             # 低延迟调优
    "-rc", "vbr",
    "-b:v", TARGET_BITRATE,
    "-maxrate", MAX_BITRATE,
    "-bufsize", BUF_SIZE,
    "-g", GOP_SIZE,
    "-no-scenecut", "1",       # 仅 GOP 边界切关键帧
]

# 内存级 LRU 缓存：video_id → OrderedDict(seg_index → True)
# 追踪最近访问的段，驱逐旧段释放磁盘
_LRU_CACHE = {}        # video_id → OrderedDict
_LRU_LOCK = threading.Lock()
MAX_CACHED_SEGS = 48   # 每个视频最多缓存 48 段（96 秒）

# 段生成锁：video_id → {seg_index → asyncio.Lock}
_SEGMENT_LOCKS = {}


def _seg_dir(video_id: int) -> str:
    return os.path.join(HLS_ROOT, str(video_id))


def _seg_path(video_id: int, seg_index: int) -> str:
    return os.path.join(_seg_dir(video_id), f"seg_{seg_index:05d}.ts")


def _playlist_path(video_id: int) -> str:
    return os.path.join(_seg_dir(video_id), "playlist.m3u8")


def _touch_lru(video_id: int, seg_index: int):
    """记录访问并驱逐最旧的段（超出 MAX_CACHED_SEGS 时删除文件）"""
    with _LRU_LOCK:
        if video_id not in _LRU_CACHE:
            _LRU_CACHE[video_id] = OrderedDict()
        cache = _LRU_CACHE[video_id]
        cache[seg_index] = True
        cache.move_to_end(seg_index)

        # 驱逐超出限制的旧段
        while len(cache) > MAX_CACHED_SEGS:
            oldest_idx, _ = cache.popitem(last=False)
            oldest_path = _seg_path(video_id, oldest_idx)
            if os.path.exists(oldest_path):
                try:
                    os.remove(oldest_path)
                except OSError:
                    pass


def _build_playlist(video_id: int, duration: float) -> str:
    """
    纯 Python 构建 m3u8 —— 无 ffmpeg，0ms 完成。

    返回完整的 EXT-X-VOD 播放列表内容。
    """
    full_segments = int(duration // SEGMENT_TIME)
    remainder = duration - (full_segments * SEGMENT_TIME)
    total = full_segments + (1 if remainder > 0.1 else 0)

    lines = [
        "#EXTM3U",
        "#EXT-X-VERSION:3",
        f"#EXT-X-TARGETDURATION:{SEGMENT_TIME}",
        "#EXT-X-MEDIA-SEQUENCE:0",
    ]

    for i in range(total):
        dur = SEGMENT_TIME if i < full_segments else round(remainder, 6)
        # 按需生成的分片 PTS 独立，首段除外加 DISCONTINUITY
        if i > 0:
            lines.append("#EXT-X-DISCONTINUITY")
        lines.append(f"#EXTINF:{dur:.6f},")
        lines.append(f"/api/hls/{video_id}/segment/seg_{i:05d}.ts")

    lines.append("#EXT-X-ENDLIST")
    return "\n".join(lines) + "\n"


def _write_playlist(video_id: int, duration: float):
    os.makedirs(_seg_dir(video_id), exist_ok=True)
    content = _build_playlist(video_id, duration)
    with open(_playlist_path(video_id), "w") as f:
        f.write(content)


async def _generate_segment(
    src_path: str, seg_path: str, start_time: float, duration: float,
) -> bool:
    """
    GPU 编码单个 TS 分片。

    - CUDA 硬件解码 → NVENC 硬件编码 → TS 容器
    - -ss 在 -i 前 = 快速 seek 到最近关键帧
    - 输出到 .tmp → 成功才 rename → 防止 hls.js 读到半成品
    """
    tmp = seg_path + ".tmp"
    os.makedirs(os.path.dirname(seg_path), exist_ok=True)

    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y",
            "-hwaccel", "cuda",
            "-hwaccel_output_format", "cuda",
            "-ss", str(start_time),
            "-i", src_path,
            "-t", str(duration),                      # 输出时长（-t 不受 PTS 影响）
            "-output_ts_offset", str(start_time),     # 输出 PTS 偏移到正确时间位置
            *NVENC_ARGS,
            "-c:a", "aac", "-b:a", "96k",
            "-f", "mpegts",
            "-muxdelay", "0",
            tmp,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)

        ok = (
            proc.returncode == 0
            and os.path.exists(tmp)
            and os.path.getsize(tmp) > 0
        )
        if ok:
            os.rename(tmp, seg_path)
            return True
        else:
            if os.path.exists(tmp):
                os.remove(tmp)
            return False

    except asyncio.TimeoutError:
        try:
            proc.kill()
            await proc.wait()
        except Exception:
            pass
        if os.path.exists(tmp):
            os.remove(tmp)
        return False
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        return False


# ============================================================
# API
# ============================================================

@router.get("/{video_id}/playlist.m3u8")
async def hls_playlist(video_id: int, db: AsyncSession = Depends(get_db)):
    """返回 HLS 播放列表。首次访问时从数据库取时长并写入文件。"""
    pl = _playlist_path(video_id)

    if not os.path.exists(pl):
        result = await db.execute(
            select(Video).where(Video.id == video_id, Video.is_active == True)
        )
        video = result.scalar_one_or_none()
        if not video:
            raise HTTPException(status_code=404, detail="Video not found")
        if video.duration <= 0:
            raise HTTPException(status_code=500, detail="Unknown duration")

        _write_playlist(video_id, video.duration)

    return FileResponse(
        pl,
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
      - 已缓存 → 直接返回（~1ms）
      - 未缓存 → GPU 编码（2s 段 ~0.15s）
      - 并发请求 → 锁保护，只生成一次
    """
    seg_name = os.path.basename(seg_name)
    if not (seg_name.startswith("seg_") and seg_name.endswith(".ts")):
        raise HTTPException(status_code=400, detail="Bad segment name")

    try:
        seg_index = int(seg_name[4:-3])
    except ValueError:
        raise HTTPException(status_code=400, detail="Bad segment index")

    seg_path = _seg_path(video_id, seg_index)
    lock_key = (video_id, seg_index)

    # 缓存命中 → 直接返回 + 更新 LRU
    if os.path.exists(seg_path) and os.path.getsize(seg_path) > 0:
        _touch_lru(video_id, seg_index)
        return FileResponse(
            seg_path, media_type="video/mp2t",
            headers={
                "Cache-Control": "public, max-age=86400",
                "Access-Control-Allow-Origin": "*",
            },
        )

    # 创建或获取段级锁
    if lock_key not in _SEGMENT_LOCKS:
        _SEGMENT_LOCKS[lock_key] = asyncio.Lock()

    async with _SEGMENT_LOCKS[lock_key]:
        # 双重检查
        if os.path.exists(seg_path) and os.path.getsize(seg_path) > 0:
            _touch_lru(video_id, seg_index)
            return FileResponse(seg_path, media_type="video/mp2t",
                headers={"Cache-Control": "public, max-age=86400", "Access-Control-Allow-Origin": "*"})

        # 查源文件路径
        result = await db.execute(
            select(Video).where(Video.id == video_id, Video.is_active == True)
        )
        video = result.scalar_one_or_none()
        if not video:
            raise HTTPException(status_code=404, detail="Video not found")

        result = await db.execute(select(Category).where(Category.id == video.category_id))
        cat = result.scalar_one()
        src = os.path.join(cat.folder_path, video.file_path)
        if not os.path.exists(src):
            raise HTTPException(status_code=404, detail="Source not found")

        # 计算此段的起止时间
        start = seg_index * SEGMENT_TIME
        # 最后一段可能不足 SEGMENT_TIME
        full_segs = int(video.duration // SEGMENT_TIME)
        if seg_index < full_segs:
            dur = SEGMENT_TIME
        elif seg_index == full_segs:
            dur = video.duration - start
        else:
            raise HTTPException(status_code=404, detail="Segment out of range")

        ok = await _generate_segment(src, seg_path, start, dur)
        if not ok:
            raise HTTPException(status_code=500, detail="Segment generation failed")

    _SEGMENT_LOCKS.pop(lock_key, None)
    _touch_lru(video_id, seg_index)

    return FileResponse(
        seg_path, media_type="video/mp2t",
        headers={
            "Cache-Control": "public, max-age=86400",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.post("/{video_id}/prefetch")
async def hls_prefetch(
    video_id: int,
    num: int = Query(12, ge=2, le=30),
    db: AsyncSession = Depends(get_db),
):
    """
    并行预热前 num 段（默认 12 段 = 24 秒）。

    前端页面打开时调用，GPU 并行编码确保首屏流畅。
    返回预取结果统计。
    """
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.is_active == True)
    )
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    result = await db.execute(select(Category).where(Category.id == video.category_id))
    cat = result.scalar_one()
    src = os.path.join(cat.folder_path, video.file_path)
    if not os.path.exists(src):
        raise HTTPException(status_code=404, detail="Source not found")

    _write_playlist(video_id, video.duration)

    full_segs = int(video.duration // SEGMENT_TIME)
    max_seg = min(num, full_segs + 1)

    tasks = []
    for i in range(max_seg):
        sp = _seg_path(video_id, i)
        if not os.path.exists(sp) or os.path.getsize(sp) == 0:
            dur = SEGMENT_TIME if i < full_segs else max(0.1, video.duration - i * SEGMENT_TIME)
            tasks.append(_generate_segment(src, sp, i * SEGMENT_TIME, dur))

    if tasks:
        results = await asyncio.gather(*tasks, return_exceptions=True)
        ok = sum(1 for r in results if r is True)
        return {"prefetched": ok, "total": len(tasks)}
    return {"prefetched": 0, "total": 0, "note": "all cached"}


@router.delete("/{video_id}")
async def hls_cleanup(video_id: int):
    """清除指定视频的全部 HLS 缓存"""
    d = _seg_dir(video_id)
    if os.path.exists(d):
        shutil.rmtree(d, ignore_errors=True)
    with _LRU_LOCK:
        _LRU_CACHE.pop(video_id, None)
    return {"message": f"Cleared cache for video {video_id}"}


@router.get("/{video_id}/status")
async def hls_status(video_id: int):
    """查询 HLS 缓存状态"""
    d = _seg_dir(video_id)
    pl = _playlist_path(video_id)
    if not os.path.exists(pl):
        return {"playlist": False, "cached": 0}

    segs = [f for f in os.listdir(d) if f.startswith("seg_") and f.endswith(".ts")]
    return {"playlist": True, "cached": len(segs)}

"""
HLS 流媒体路由 — 异步生成 m3u8 播放列表 + TS 分片

使用 ffmpeg 将视频实时切分为 HLS 流（不重新编码，-c copy 极快）。
生成使用 asyncio 子进程，完全不阻塞事件循环。
"""
import os
import shutil
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Video, Category

router = APIRouter(prefix="/api/hls", tags=["HLS"])

# HLS 分片缓存目录（相对于 backend 文件夹）
HLS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".hls_cache")

# HLS 生成状态追踪（内存字典）
# video_id → {"status": "generating"|"ready"|"error", "dir": str, "error": str|None}
_HLS_STATE = {}
_GEN_LOCK = asyncio.Lock()  # 防止同一视频并发生成


async def _generate_hls_async(video_id: int, file_path: str):
    """
    使用 asyncio 子进程运行 ffmpeg，完全不阻塞事件循环。

    参数：-c copy 复制编码流，-hls_time 6 每段 6 秒，5 分钟超时。
    """
    seg_dir = os.path.join(HLS_ROOT, str(video_id))
    os.makedirs(seg_dir, exist_ok=True)
    playlist_path = os.path.join(seg_dir, "playlist.m3u8")

    # 清除旧分片
    for f in os.listdir(seg_dir):
        os.remove(os.path.join(seg_dir, f))

    try:
        # asyncio 原生子进程：不阻塞事件循环
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y",
            "-i", file_path,
            "-c", "copy",
            "-hls_time", "6",
            "-hls_list_size", "0",
            "-hls_segment_filename", os.path.join(seg_dir, "seg_%05d.ts"),
            "-hls_flags", "independent_segments",
            "-f", "hls",
            playlist_path,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            _stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=300)
            if proc.returncode != 0:
                err_text = stderr.decode("utf-8", errors="replace") if stderr else ""
                raise RuntimeError(f"ffmpeg failed (exit {proc.returncode}): {err_text[-300:]}")
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise RuntimeError("HLS generation timed out (5min)")

        if not os.path.exists(playlist_path) or os.path.getsize(playlist_path) == 0:
            raise RuntimeError("HLS playlist was not generated")

        # 重写 m3u8 中的分片 URL
        _rewrite_playlist_urls(playlist_path, video_id)

        _HLS_STATE[video_id] = {"status": "ready", "dir": seg_dir, "error": None}

    except Exception as e:
        _HLS_STATE[video_id] = {"status": "error", "dir": seg_dir, "error": str(e)}


def _rewrite_playlist_urls(playlist_path: str, video_id: int):
    """
    重写 m3u8 播放列表中的分片 URL。

    ffmpeg 生成相对路径，我们需要改为 API 端点。
    例：seg_00001.ts → /api/hls/{video_id}/segment/seg_00001.ts
    """
    with open(playlist_path, "r") as f:
        lines = f.readlines()

    new_lines = []
    for line in lines:
        if line.endswith(".ts\n"):
            seg_name = line.strip()
            new_lines.append(f"/api/hls/{video_id}/segment/{seg_name}\n")
        else:
            new_lines.append(line)

    with open(playlist_path, "w") as f:
        f.writelines(new_lines)


async def _trigger_hls_generation(video_id: int, file_path: str):
    """
    触发后台 HLS 生成（如已在生成或已就绪则跳过）。

    使用 _GEN_LOCK 防止同一视频被并发触发。
    """
    state = _HLS_STATE.get(video_id)
    if state and state["status"] in ("generating", "ready"):
        return  # 已生成中或已就绪，无需重复触发

    async with _GEN_LOCK:
        # 双重检查（锁内）
        state = _HLS_STATE.get(video_id)
        if state and state["status"] in ("generating", "ready"):
            return

        _HLS_STATE[video_id] = {
            "status": "generating",
            "dir": os.path.join(HLS_ROOT, str(video_id)),
            "error": None,
        }
        # 创建后台任务，不阻塞
        asyncio.create_task(_generate_hls_async(video_id, file_path))


@router.get("/{video_id}/status")
async def hls_status(
    video_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    查询 HLS 生成状态。

    返回：{status: "none"|"generating"|"ready"|"error", error: str|null}
    如果视频有 HLS 缓存但无状态记录，自动标记为 ready。
    """
    state = _HLS_STATE.get(video_id)
    seg_dir = os.path.join(HLS_ROOT, str(video_id))
    playlist_path = os.path.join(seg_dir, "playlist.m3u8")

    # 有缓存文件但没状态 → 标记 ready
    if (not state or state["status"] == "none") and os.path.exists(playlist_path):
        _HLS_STATE[video_id] = {"status": "ready", "dir": seg_dir, "error": None}
        return {"status": "ready", "error": None}

    if state:
        return {"status": state["status"], "error": state.get("error")}
    return {"status": "none", "error": None}


@router.post("/{video_id}/generate")
async def hls_generate(
    video_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    触发后台 HLS 生成（立即返回，不等待 ffmpeg 完成）。

    前端应在打开播放页时调用此接口，后台生成完成后
    可通过 /status 接口轮询状态。
    """
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.is_active == True)
    )
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    result = await db.execute(select(Category).where(Category.id == video.category_id))
    category = result.scalar_one()
    abs_path = os.path.join(category.folder_path, video.file_path)

    if not os.path.exists(abs_path):
        raise HTTPException(status_code=404, detail="Source file not found on disk")

    await _trigger_hls_generation(video_id, abs_path)
    return {"status": "triggered"}


@router.get("/{video_id}/playlist.m3u8")
async def hls_playlist(video_id: int):
    """
    获取 HLS 主播放列表（m3u8）。

    仅当 HLS 已生成完毕时返回播放列表。如尚未生成，返回 404。
    前端应先用 /generate 触发后台生成，再用此接口获取播放列表。
    """
    seg_dir = os.path.join(HLS_ROOT, str(video_id))
    playlist_path = os.path.join(seg_dir, "playlist.m3u8")

    if not os.path.exists(playlist_path):
        raise HTTPException(status_code=404, detail="HLS not yet generated")

    return FileResponse(
        playlist_path,
        media_type="application/vnd.apple.mpegurl",
        headers={
            "Cache-Control": "no-cache",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/{video_id}/segment/{seg_name:path}")
async def hls_segment(video_id: int, seg_name: str):
    """
    提供单个 TS 分片文件。

    包含路径穿越防护，禁止访问缓存目录之外的路径。
    """
    seg_path = os.path.join(HLS_ROOT, str(video_id), seg_name)

    # 安全校验：防止路径穿越攻击
    real = os.path.realpath(seg_path)
    allowed = os.path.realpath(os.path.join(HLS_ROOT, str(video_id)))
    if not real.startswith(allowed):
        raise HTTPException(status_code=403, detail="Access denied")

    if not os.path.exists(real):
        raise HTTPException(status_code=404, detail="Segment not found")

    return FileResponse(
        real,
        media_type="video/mp2t",
        headers={
            "Cache-Control": "public, max-age=3600",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.delete("/{video_id}")
async def hls_cleanup(video_id: int):
    """手动清除指定视频的 HLS 缓存，释放磁盘空间。"""
    dir_path = os.path.join(HLS_ROOT, str(video_id))
    if os.path.exists(dir_path):
        shutil.rmtree(dir_path, ignore_errors=True)
    _HLS_STATE.pop(video_id, None)
    return {"message": f"HLS cache for video {video_id} cleared"}

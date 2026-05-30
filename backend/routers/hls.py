"""
HLS 流媒体路由 —— 动态生成 m3u8 播放列表 + TS 分片

使用 ffmpeg 将视频实时切分为 HLS 流（不重新编码，-c copy 极快）。
支持：
  - 首次播放自动生成分片并缓存
  - force=true 强制重新生成
  - DELETE 清理缓存释放磁盘空间
"""
import os
import subprocess
import shutil
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Video, Category
from auth import get_current_user

router = APIRouter(prefix="/api/hls", tags=["HLS"])

# HLS 分片缓存目录（相对于 backend 文件夹）
HLS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".hls_cache")

# HLS 生成状态追踪（内存字典）：video_id → {status, dir}
_HLS_STATE = {}


def _cleanup_hls(video_id: int):
    """删除指定视频的 HLS 缓存，释放磁盘空间"""
    dir_path = os.path.join(HLS_ROOT, str(video_id))
    if os.path.exists(dir_path):
        shutil.rmtree(dir_path, ignore_errors=True)
    _HLS_STATE.pop(video_id, None)


def _generate_hls_sync(video_id: int, file_path: str) -> str:
    """
    调用 ffmpeg 同步生成 HLS 播放列表和 TS 分片

    使用 -c copy 不重新编码，仅重新封装容器，速度极快。
    每个分片约 6 秒，生成 5 分钟超时。
    """
    seg_dir = os.path.join(HLS_ROOT, str(video_id))
    os.makedirs(seg_dir, exist_ok=True)

    playlist_path = os.path.join(seg_dir, "playlist.m3u8")

    # 清除旧分片
    for f in os.listdir(seg_dir):
        os.remove(os.path.join(seg_dir, f))

    # ffmpeg 命令参数说明：
    #   -c copy      → 复制编码流，不重新编码（极快）
    #   -hls_time 6  → 每段 6 秒
    #   -hls_list_size 0  → 播放列表包含所有分片
    #   -hls_flags independent_segments → 每个分片以关键帧开始，支持独立解码
    cmd = [
        "ffmpeg", "-y",
        "-i", file_path,
        "-c", "copy",
        "-hls_time", "6",
        "-hls_list_size", "0",
        "-hls_segment_filename", os.path.join(seg_dir, "seg_%05d.ts"),
        "-hls_flags", "independent_segments",
        "-f", "hls",
        playlist_path,
    ]

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        stdout, stderr = proc.communicate(timeout=300)  # 最长等待 5 分钟
        if proc.returncode != 0:
            raise RuntimeError(
                f"ffmpeg failed (exit {proc.returncode}): {stderr[-300:]}"
            )
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        raise RuntimeError("HLS generation timed out (5min)")

    if not os.path.exists(playlist_path) or os.path.getsize(playlist_path) == 0:
        raise RuntimeError("HLS playlist was not generated")

    return playlist_path


def _rewrite_playlist_urls(playlist_path: str, video_id: int):
    """
    重写 m3u8 播放列表中的分片 URL

    ffmpeg 生成的路径是相对文件名，需要改为指向我们的 API 端点。
    例：seg_00001.ts → /api/hls/1/segment/seg_00001.ts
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


@router.get("/{video_id}/playlist.m3u8")
async def hls_playlist(
    video_id: int,
    force: bool = Query(False),
    db: AsyncSession = Depends(get_db),
):
    """
    获取 HLS 主播放列表（m3u8）

    首次请求自动触发 ffmpeg 切分并缓存到 .hls_cache/。
    后续请求直接返回缓存播放列表。
    传 force=true 可强制重新生成（清除旧缓存）。
    """
    # 查找视频
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.is_active == True)
    )
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    # 拼接源文件路径
    result = await db.execute(
        select(Category).where(Category.id == video.category_id)
    )
    category = result.scalar_one()
    abs_path = os.path.join(category.folder_path, video.file_path)

    if not os.path.exists(abs_path):
        raise HTTPException(status_code=404, detail="Source file not found on disk")

    seg_dir = os.path.join(HLS_ROOT, str(video_id))

    # force 模式：清除旧缓存
    if force:
        _cleanup_hls(video_id)

    # 正在生成中 → 503 提示前端稍后重试
    state = _HLS_STATE.get(video_id)
    if state and state["status"] == "generating":
        raise HTTPException(
            status_code=503,
            detail="HLS generation in progress, please retry"
        )

    playlist_path = os.path.join(seg_dir, "playlist.m3u8")

    # 播放列表不存在或强制重建 → 调用 ffmpeg 生成
    if not os.path.exists(playlist_path) or force:
        _HLS_STATE[video_id] = {"status": "generating", "dir": seg_dir}
        try:
            _generate_hls_sync(video_id, abs_path)
            _rewrite_playlist_urls(playlist_path, video_id)  # 修正 URL
            _HLS_STATE[video_id] = {"status": "ready", "dir": seg_dir}
        except Exception as e:
            _HLS_STATE[video_id] = {
                "status": "error", "dir": seg_dir, "error": str(e)
            }
            raise HTTPException(
                status_code=500,
                detail=f"HLS generation failed: {str(e)}"
            )

    if not os.path.exists(playlist_path):
        raise HTTPException(
            status_code=500,
            detail="Playlist not found after generation"
        )

    return FileResponse(
        playlist_path,
        media_type="application/vnd.apple.mpegurl",  # HLS 标准 MIME 类型
        headers={
            "Cache-Control": "no-cache",               # 播放列表不缓存
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/{video_id}/segment/{seg_name:path}")
async def hls_segment(video_id: int, seg_name: str):
    """
    提供单个 TS 分片文件

    seg_name 路径参数使用 :path 匹配器允许包含路径分隔符。
    包含路径穿越防护，禁止访问缓存目录之外的路径。
    """
    seg_path = os.path.join(HLS_ROOT, str(video_id), seg_name)

    # 安全校验：防止路径穿越攻击（如 ../../../etc/passwd）
    real = os.path.realpath(seg_path)
    allowed = os.path.realpath(os.path.join(HLS_ROOT, str(video_id)))
    if not real.startswith(allowed):
        raise HTTPException(status_code=403, detail="Access denied")

    if not os.path.exists(real):
        raise HTTPException(status_code=404, detail="Segment not found")

    return FileResponse(
        real,
        media_type="video/mp2t",  # TS 容器的 MIME 类型
        headers={
            "Cache-Control": "public, max-age=3600",   # 分片可缓存 1 小时
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.delete("/{video_id}")
async def hls_cleanup(video_id: int):
    """手动清除指定视频的 HLS 缓存（释放磁盘空间）"""
    _cleanup_hls(video_id)
    return {"message": f"HLS cache for video {video_id} cleared"}

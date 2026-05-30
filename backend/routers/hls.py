import os
import subprocess
import shutil
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models import Video, Category
from auth import get_current_user

router = APIRouter(prefix="/api/hls", tags=["HLS"])

# Temporary cache directory for HLS segments
HLS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".hls_cache")

# Track generation status: video_id -> {"status": "generating"|"ready"|"error", "dir": str}
_HLS_STATE = {}


def _cleanup_hls(video_id: int):
    """Remove HLS cache for a video."""
    dir_path = os.path.join(HLS_ROOT, str(video_id))
    if os.path.exists(dir_path):
        shutil.rmtree(dir_path, ignore_errors=True)
    _HLS_STATE.pop(video_id, None)


def _generate_hls_sync(video_id: int, file_path: str) -> str:
    """
    Generate HLS playlist + segments using ffmpeg with codec copy (fast).
    Returns playlist path. Blocks until generation completes.
    """
    seg_dir = os.path.join(HLS_ROOT, str(video_id))
    os.makedirs(seg_dir, exist_ok=True)

    playlist_path = os.path.join(seg_dir, "playlist.m3u8")

    # Remove any stale segments
    for f in os.listdir(seg_dir):
        os.remove(os.path.join(seg_dir, f))

    # ffmpeg: -c copy avoids re-encoding (very fast), -hls_time 6s per segment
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

    # Wait with timeout (max 5 minutes for huge files)
    try:
        stdout, stderr = proc.communicate(timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed (exit {proc.returncode}): {stderr[-300:]}")
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        raise RuntimeError("HLS generation timed out (5min)")

    if not os.path.exists(playlist_path) or os.path.getsize(playlist_path) == 0:
        raise RuntimeError("HLS playlist was not generated")

    return playlist_path


def _rewrite_playlist_urls(playlist_path: str, video_id: int):
    """Rewrite segment URLs in m3u8 to point to our API."""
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
    """Generate (if needed) and return the HLS master playlist."""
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

    seg_dir = os.path.join(HLS_ROOT, str(video_id))

    if force:
        _cleanup_hls(video_id)

    state = _HLS_STATE.get(video_id)

    if state and state["status"] == "generating":
        raise HTTPException(status_code=503, detail="HLS generation in progress, please retry")

    playlist_path = os.path.join(seg_dir, "playlist.m3u8")

    if not os.path.exists(playlist_path) or force:
        _HLS_STATE[video_id] = {"status": "generating", "dir": seg_dir}
        try:
            _generate_hls_sync(video_id, abs_path)
            _rewrite_playlist_urls(playlist_path, video_id)
            _HLS_STATE[video_id] = {"status": "ready", "dir": seg_dir}
        except Exception as e:
            _HLS_STATE[video_id] = {"status": "error", "dir": seg_dir, "error": str(e)}
            raise HTTPException(status_code=500, detail=f"HLS generation failed: {str(e)}")

    if not os.path.exists(playlist_path):
        raise HTTPException(status_code=500, detail="Playlist not found after generation")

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
    """Serve a single .ts segment."""
    seg_path = os.path.join(HLS_ROOT, str(video_id), seg_name)

    # Security: prevent path traversal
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
    """Remove HLS cache for a video (to free disk space)."""
    _cleanup_hls(video_id)
    return {"message": f"HLS cache for video {video_id} cleared"}

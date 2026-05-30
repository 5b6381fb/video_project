import os
import subprocess
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models import Category, Video
from config import VIDEO_EXTENSIONS


def get_video_duration(file_path: str) -> float:
    """Extract video duration in seconds using ffprobe. Returns 0 on failure."""
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", file_path],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            info = json.loads(result.stdout)
            return float(info.get("format", {}).get("duration", 0))
    except (subprocess.TimeoutExpired, json.JSONDecodeError, ValueError, FileNotFoundError):
        pass
    return 0


async def scan_category(db: AsyncSession, category: Category):
    folder = category.folder_path
    if not os.path.isdir(folder):
        raise ValueError(f"Folder not found: {folder}")

    scanned_files = set()
    for root, dirs, files in os.walk(folder):
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext not in VIDEO_EXTENSIONS:
                continue
            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(full_path, folder)
            file_size = os.path.getsize(full_path)
            scanned_files.add(f)

            # Try to match existing video by original filename
            result = await db.execute(
                select(Video).where(
                    Video.category_id == category.id,
                    Video.original_filename == f,
                )
            )
            existing = result.scalar_one_or_none()

            if existing:
                existing.file_path = rel_path
                existing.file_size = file_size
                existing.duration = get_video_duration(full_path)
                from datetime import datetime
                existing.last_scanned_at = datetime.utcnow()
            else:
                title = os.path.splitext(f)[0]
                duration = get_video_duration(full_path)
                video = Video(
                    category_id=category.id,
                    title=title,
                    original_filename=f,
                    file_path=rel_path,
                    file_size=file_size,
                    duration=duration,
                )
                db.add(video)

    # Mark missing files as inactive
    result = await db.execute(
        select(Video).where(Video.category_id == category.id, Video.is_active == True)
    )
    all_videos = result.scalars().all()
    for v in all_videos:
        full_path = os.path.join(folder, v.file_path)
        if not os.path.exists(full_path):
            v.is_active = False

    await db.commit()
    return len(scanned_files)


async def scan_all(db: AsyncSession):
    result = await db.execute(select(Category))
    categories = result.scalars().all()
    total = 0
    for cat in categories:
        total += await scan_category(db, cat)
    return {"scanned_categories": len(categories), "total_files": total}

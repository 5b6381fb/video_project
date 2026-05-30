import os
import mimetypes
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Video, Category
from auth import get_current_user

router = APIRouter(tags=["Stream"])


def get_range_header(range_header: str, file_size: int):
    try:
        unit, ranges = range_header.split("=")
        if unit != "bytes":
            return None
        start_str, end_str = ranges.split("-")
        start = int(start_str) if start_str else 0
        end = int(end_str) if end_str else file_size - 1
        if start >= file_size:
            return None
        end = min(end, file_size - 1)
        return start, end
    except Exception:
        return None


@router.get("/api/stream/{video_id}")
async def stream_video(video_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    # Stream endpoint optionally authenticated via query param for direct video src
    result = await db.execute(select(Video).where(Video.id == video_id, Video.is_active == True))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    result = await db.execute(select(Category).where(Category.id == video.category_id))
    category = result.scalar_one()
    file_path = os.path.join(category.folder_path, video.file_path)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Video file not found on disk")

    file_size = os.path.getsize(file_path)
    range_header = request.headers.get("range")

    if range_header:
        rng = get_range_header(range_header, file_size)
        if rng is None:
            raise HTTPException(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE)
        start, end = rng
        chunk_size = end - start + 1

        async def range_stream():
            with open(file_path, "rb") as f:
                f.seek(start)
                remaining = chunk_size
                while remaining > 0:
                    buf = f.read(min(8192, remaining))
                    if not buf:
                        break
                    remaining -= len(buf)
                    yield buf

        content_type, _ = mimetypes.guess_type(file_path)
        return StreamingResponse(
            range_stream(),
            status_code=206,
            media_type=content_type or "video/mp4",
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_size),
            },
        )

    content_type, _ = mimetypes.guess_type(file_path)
    return FileResponse(
        file_path,
        media_type=content_type or "video/mp4",
        headers={"Accept-Ranges": "bytes"},
    )


@router.get("/api/cover/{video_id}")
async def get_video_cover(video_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video or not video.cover_image:
        raise HTTPException(status_code=404, detail="Cover not found")
    cover_path = video.cover_image
    if not os.path.isabs(cover_path):
        result = await db.execute(select(Category).where(Category.id == video.category_id))
        category = result.scalar_one()
        cover_path = os.path.join(category.folder_path, cover_path)
    if not os.path.exists(cover_path):
        raise HTTPException(status_code=404, detail="Cover file not found")
    return FileResponse(cover_path)


@router.get("/api/cover/category/{category_id}")
async def get_category_cover(category_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Category).where(Category.id == category_id))
    cat = result.scalar_one_or_none()
    if not cat or not cat.cover_image:
        raise HTTPException(status_code=404, detail="Cover not found")
    cover_path = cat.cover_image
    if not os.path.isabs(cover_path):
        cover_path = os.path.join(cat.folder_path, cover_path)
    if not os.path.exists(cover_path):
        raise HTTPException(status_code=404, detail="Cover file not found")
    return FileResponse(cover_path)

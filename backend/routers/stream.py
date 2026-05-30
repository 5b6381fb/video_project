"""
流媒体路由 —— 视频流传输 + 封面图服务

核心功能：
  - HTTP Range 流式传输（支持拖动进度条）
  - 视频/分类封面图静态文件服务
"""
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
    """
    解析 HTTP Range 请求头

    格式: "bytes=start-end"
    返回 (start, end) 元组，解析失败返回 None。
    """
    try:
        unit, ranges = range_header.split("=")
        if unit != "bytes":
            return None
        start_str, end_str = ranges.split("-")
        start = int(start_str) if start_str else 0
        end = int(end_str) if end_str else file_size - 1

        # 起始位置不能超过文件大小
        if start >= file_size:
            return None
        end = min(end, file_size - 1)
        return start, end
    except Exception:
        return None


@router.get("/api/stream/{video_id}")
async def stream_video(
    video_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    视频流端点 —— 支持 HTTP Range（206 部分内容）

    前端播放器通过此接口播放视频，可拖动进度条。
    注意：此端点不需要认证（前端 video 标签无法自定义请求头）。
    """
    # 查找视频记录（只查活跃的）
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.is_active == True)
    )
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    # 拼接完整的文件系统路径
    result = await db.execute(select(Category).where(Category.id == video.category_id))
    category = result.scalar_one()
    file_path = os.path.join(category.folder_path, video.file_path)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Video file not found on disk")

    file_size = os.path.getsize(file_path)
    range_header = request.headers.get("range")

    # 如果请求带了 Range 头，返回 206 部分内容
    if range_header:
        rng = get_range_header(range_header, file_size)
        if rng is None:
            raise HTTPException(
                status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE
            )
        start, end = rng
        chunk_size = end - start + 1

        async def range_stream():
            """异步生成器：逐块读取文件并发送"""
            with open(file_path, "rb") as f:
                f.seek(start)
                remaining = chunk_size
                while remaining > 0:
                    buf = f.read(min(8192, remaining))  # 每次读 8KB
                    if not buf:
                        break
                    remaining -= len(buf)
                    yield buf

        content_type, _ = mimetypes.guess_type(file_path)
        return StreamingResponse(
            range_stream(),
            status_code=206,  # Partial Content
            media_type=content_type or "video/mp4",
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_size),
            },
        )

    # 无 Range 头 → 返回完整文件
    content_type, _ = mimetypes.guess_type(file_path)
    return FileResponse(
        file_path,
        media_type=content_type or "video/mp4",
        headers={"Accept-Ranges": "bytes"},  # 告诉浏览器此服务器支持 Range
    )


@router.get("/api/cover/{video_id}")
async def get_video_cover(video_id: int, db: AsyncSession = Depends(get_db)):
    """
    获取视频封面图

    封面图路径可以是绝对路径，也可以是相对于分类文件夹的相对路径。
    """
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video or not video.cover_image:
        raise HTTPException(status_code=404, detail="Cover not found")

    cover_path = video.cover_image
    # 相对路径 → 拼接分类文件夹路径
    if not os.path.isabs(cover_path):
        result = await db.execute(
            select(Category).where(Category.id == video.category_id)
        )
        category = result.scalar_one()
        cover_path = os.path.join(category.folder_path, cover_path)

    if not os.path.exists(cover_path):
        raise HTTPException(status_code=404, detail="Cover file not found")
    return FileResponse(cover_path)


@router.get("/api/cover/category/{category_id}")
async def get_category_cover(category_id: int, db: AsyncSession = Depends(get_db)):
    """获取分类封面图"""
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

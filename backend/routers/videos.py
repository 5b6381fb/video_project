from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models import Video, Category, User
from schemas import VideoUpdate, VideoResponse, VideoListResponse
from auth import get_current_user

router = APIRouter(prefix="/api/videos", tags=["Videos"])


@router.get("", response_model=VideoListResponse)
async def list_videos(
    category_id: int = Query(None),
    search: str = Query(None),
    tags: str = Query(None),
    sort_by: str = Query("created_at"),
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Video).where(Video.is_active == True)
    count_query = select(func.count(Video.id)).where(Video.is_active == True)

    if category_id:
        query = query.where(Video.category_id == category_id)
        count_query = count_query.where(Video.category_id == category_id)
    if search:
        query = query.where(Video.title.ilike(f"%{search}%"))
        count_query = count_query.where(Video.title.ilike(f"%{search}%"))
    if tags:
        query = query.where(Video.tags.contains(tags))
        count_query = count_query.where(Video.tags.contains(tags))

    # Sort
    sort_map = {
        "created_at": Video.created_at.desc(),
        "title": Video.title.asc(),
        "duration": Video.duration.desc(),
        "play_count": Video.play_count.desc(),
        "file_size": Video.file_size.desc(),
    }
    query = query.order_by(sort_map.get(sort_by, Video.created_at.desc()))

    total = (await db.execute(count_query)).scalar()
    offset = (page - 1) * page_size
    result = await db.execute(query.offset(offset).limit(page_size))
    videos = result.scalars().all()

    return VideoListResponse(
        items=[VideoResponse.model_validate(v) for v in videos],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{video_id}", response_model=VideoResponse)
async def get_video(video_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return VideoResponse.model_validate(video)


@router.put("/{video_id}", response_model=VideoResponse)
async def update_video(video_id: int, body: VideoUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    for key, val in body.model_dump(exclude_unset=True).items():
        setattr(video, key, val)
    await db.commit()
    await db.refresh(video)
    return VideoResponse.model_validate(video)


@router.delete("/{video_id}")
async def delete_video(video_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    video.is_active = False
    await db.commit()
    return {"message": "Video hidden (soft deleted)"}

"""
视频路由 —— 视频列表查询、详情、元数据编辑、软删除

支持按分类、关键词、标签筛选，多种排序方式，分页返回。
"""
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
    subfolder: str = Query(None),
    sort_by: str = Query("created_at"),
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    查询视频列表（支持筛选、排序、分页）

    参数说明：
      - category_id: 按分类筛选
      - search: 按标题模糊搜索（ILIKE）
      - tags: 按标签模糊匹配
      - subfolder: 按子文件夹精确匹配（传空字符串查根目录文件，不传则不限）
      - sort_by: 排序字段（created_at / title / duration / play_count / file_size / subfolder）
      - page / page_size: 分页
    """
    # 基础查询：只看活跃视频
    query = select(Video).where(Video.is_active == True)
    count_query = select(func.count(Video.id)).where(Video.is_active == True)

    # 可选筛选条件
    if category_id:
        query = query.where(Video.category_id == category_id)
        count_query = count_query.where(Video.category_id == category_id)
    if search:
        query = query.where(Video.title.ilike(f"%{search}%"))
        count_query = count_query.where(Video.title.ilike(f"%{search}%"))
    if tags:
        query = query.where(Video.tags.contains(tags))
        count_query = count_query.where(Video.tags.contains(tags))
    if subfolder is not None:
        # 空字符串 → 查找根目录文件（subfolder IS NULL），否则精确匹配子文件夹
        if subfolder == "":
            query = query.where(Video.subfolder.is_(None))
            count_query = count_query.where(Video.subfolder.is_(None))
        else:
            query = query.where(Video.subfolder == subfolder)
            count_query = count_query.where(Video.subfolder == subfolder)

    # 排序映射表
    sort_map = {
        "created_at": Video.created_at.desc(),    # 默认：最新在前
        "title": Video.title.asc(),               # 按标题字母序
        "duration": Video.duration.desc(),        # 按时长降序
        "play_count": Video.play_count.desc(),    # 按播放次数
        "file_size": Video.file_size.desc(),      # 按文件大小
        "subfolder": [Video.subfolder.asc().nullsfirst(), Video.title.asc()],  # 按子文件夹分组 + 标题排序
    }
    order_cols = sort_map.get(sort_by, Video.created_at.desc())
    if isinstance(order_cols, list):
        query = query.order_by(*order_cols)       # 列表参数需要解包
    else:
        query = query.order_by(order_cols)

    # 先查总数，再分页取数据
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
async def get_video(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取单个视频的详细信息"""
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return VideoResponse.model_validate(video)


@router.put("/{video_id}", response_model=VideoResponse)
async def update_video(
    video_id: int,
    body: VideoUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新视频元数据（标题、描述、标签）"""
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    # 只更新传入的字段
    for key, val in body.model_dump(exclude_unset=True).items():
        setattr(video, key, val)
    await db.commit()
    await db.refresh(video)
    return VideoResponse.model_validate(video)


@router.post("/{video_id}/play")
async def play_video(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """记录播放次数 +1"""
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    video.play_count += 1
    await db.commit()
    return {"play_count": video.play_count}


@router.delete("/{video_id}")
async def delete_video(
    video_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    软删除视频

    将 is_active 设为 False，视频从列表中隐藏，但数据库记录和硬盘文件均保留。
    """
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    video.is_active = False  # 软删除标记
    await db.commit()
    return {"message": "Video hidden (soft deleted)"}

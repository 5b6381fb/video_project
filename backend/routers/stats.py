"""
统计路由 —— 首页仪表盘概览数据

提供视频总数、总时长、总大小、分类分布等汇总信息。
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models import Video, Category, User
from schemas import StatsResponse
from auth import get_current_user

router = APIRouter(prefix="/api/stats", tags=["Stats"])


@router.get("", response_model=StatsResponse)
async def get_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取全局统计数据"""
    # 活跃视频总数
    count_result = await db.execute(
        select(func.count(Video.id)).where(Video.is_active == True)
    )
    total_videos = count_result.scalar()

    # 总时长（秒），null 按 0 处理
    dur_result = await db.execute(
        select(func.coalesce(func.sum(Video.duration), 0)).where(Video.is_active == True)
    )
    total_duration = dur_result.scalar()

    # 总文件大小（字节），null 按 0 处理
    size_result = await db.execute(
        select(func.coalesce(func.sum(Video.file_size), 0)).where(Video.is_active == True)
    )
    total_size = size_result.scalar()

    # 各分类视频数量分布
    cat_result = await db.execute(select(Category).order_by(Category.sort_order))
    categories = cat_result.scalars().all()

    cat_stats = []
    for cat in categories:
        cnt = (await db.execute(
            select(func.count(Video.id)).where(
                Video.category_id == cat.id,
                Video.is_active == True
            )
        )).scalar()
        cat_stats.append({"id": cat.id, "name": cat.name, "video_count": cnt})

    return StatsResponse(
        total_videos=total_videos,
        total_duration=total_duration,
        total_size=total_size,
        category_count=len(categories),
        categories=cat_stats,
    )

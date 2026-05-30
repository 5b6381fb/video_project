"""
分类路由 —— 分类 CRUD + 手动触发扫描

每个分类绑定一个本地文件夹，通过扫描服务将文件夹中的视频文件入库。
"""
import os
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models import Category, Video, User
from schemas import CategoryCreate, CategoryUpdate, CategoryResponse
from auth import get_current_user
from services.scanner import scan_all, scan_category

router = APIRouter(prefix="/api/categories", tags=["Categories"])


@router.get("", response_model=list[CategoryResponse])
async def list_categories(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    获取全部分类列表

    按 sort_order + name 排序，返回每个分类下的活跃视频数量。
    """
    # 按排序权重和名称排序
    result = await db.execute(
        select(Category).order_by(Category.sort_order, Category.name)
    )
    categories = result.scalars().all()

    # 组装响应：附加每个分类的视频计数
    out = []
    for cat in categories:
        count_result = await db.execute(
            select(func.count(Video.id)).where(
                Video.category_id == cat.id,
                Video.is_active == True  # 只统计活跃视频
            )
        )
        count = count_result.scalar()
        out.append(CategoryResponse(
            id=cat.id,
            name=cat.name,
            folder_path=cat.folder_path,
            cover_image=cat.cover_image,
            sort_order=cat.sort_order,
            video_count=count,
            created_at=cat.created_at,
        ))
    return out


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    body: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    创建新分类

    验证文件夹路径存在且可访问，防止绑定无效路径。
    """
    # 校验文件夹是否真实存在
    if not os.path.isdir(body.folder_path):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Folder does not exist: {body.folder_path}"
        )

    # 创建分类记录
    cat = Category(**body.model_dump())
    db.add(cat)
    await db.commit()
    await db.refresh(cat)

    return CategoryResponse(
        id=cat.id, name=cat.name, folder_path=cat.folder_path,
        cover_image=cat.cover_image, sort_order=cat.sort_order,
        video_count=0, created_at=cat.created_at,
    )


@router.put("/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: int,
    body: CategoryUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    修改分类信息

    只更新请求中提供的字段（部分更新）。
    """
    result = await db.execute(select(Category).where(Category.id == category_id))
    cat = result.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")

    # 只更新非空字段（exclude_unset 忽略未传的字段）
    for key, val in body.model_dump(exclude_unset=True).items():
        setattr(cat, key, val)
    await db.commit()
    await db.refresh(cat)

    # 返回更新后的数据 + 视频计数
    count_result = await db.execute(
        select(func.count(Video.id)).where(
            Video.category_id == cat.id, Video.is_active == True
        )
    )
    return CategoryResponse(
        id=cat.id, name=cat.name, folder_path=cat.folder_path,
        cover_image=cat.cover_image, sort_order=cat.sort_order,
        video_count=count_result.scalar(),
        created_at=cat.created_at,
    )


@router.delete("/{category_id}")
async def delete_category(
    category_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    删除分类

    注意：仅删除数据库中的分类和视频记录，不删除硬盘上的实际文件。
    """
    result = await db.execute(select(Category).where(Category.id == category_id))
    cat = result.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    await db.delete(cat)
    await db.commit()
    return {"message": "Category deleted"}


@router.post("/scan")
async def scan_all_categories(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """手动触发全库扫描 —— 遍历所有分类绑定的文件夹，将发现的视频文件入库"""
    return await scan_all(db)


@router.post("/{category_id}/scan")
async def scan_single_category(
    category_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """手动触发单个分类扫描 —— 仅扫描指定分类的文件夹"""
    result = await db.execute(select(Category).where(Category.id == category_id))
    cat = result.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    count = await scan_category(db, cat)
    return {"scanned_files": count}

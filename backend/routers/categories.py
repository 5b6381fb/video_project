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
async def list_categories(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    result = await db.execute(
        select(Category).order_by(Category.sort_order, Category.name)
    )
    categories = result.scalars().all()
    out = []
    for cat in categories:
        count_result = await db.execute(
            select(func.count(Video.id)).where(Video.category_id == cat.id, Video.is_active == True)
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
async def create_category(body: CategoryCreate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not os.path.isdir(body.folder_path):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Folder does not exist: {body.folder_path}")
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
async def update_category(category_id: int, body: CategoryUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    result = await db.execute(select(Category).where(Category.id == category_id))
    cat = result.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    for key, val in body.model_dump(exclude_unset=True).items():
        setattr(cat, key, val)
    await db.commit()
    await db.refresh(cat)
    count_result = await db.execute(select(func.count(Video.id)).where(Video.category_id == cat.id, Video.is_active == True))
    return CategoryResponse(
        id=cat.id, name=cat.name, folder_path=cat.folder_path,
        cover_image=cat.cover_image, sort_order=cat.sort_order,
        video_count=count_result.scalar(),
        created_at=cat.created_at,
    )


@router.delete("/{category_id}")
async def delete_category(category_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    result = await db.execute(select(Category).where(Category.id == category_id))
    cat = result.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    await db.delete(cat)
    await db.commit()
    return {"message": "Category deleted"}


@router.post("/scan")
async def scan_all_categories(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await scan_all(db)


@router.post("/{category_id}/scan")
async def scan_single_category(category_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    result = await db.execute(select(Category).where(Category.id == category_id))
    cat = result.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    count = await scan_category(db, cat)
    return {"scanned_files": count}

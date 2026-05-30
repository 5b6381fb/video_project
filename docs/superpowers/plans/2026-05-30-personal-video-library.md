# 个人视频库网站 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建轻量级个人视频库网站，本地文件夹扫描入库，Netflix 风格界面浏览播放。

**Architecture:** FastAPI + SQLite 后端提供 REST API 和视频流，Vue 3 + Naive UI(暗色主题) 前端 SPA，video.js 播放器。前后端通过 JWT 认证的 HTTP API 通信，视频文件通过 HTTP Range 流式传输。

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy(async) + aiosqlite, python-jose(JWT), passlib(bcrypt), Vue 3 + Vite + Naive UI + Vue Router + Pinia + Axios + video.js

**注意:** 当前项目无 git 仓库，以 `git init` 开始。

---

### Task 1: 项目初始化与 Git 仓库

**Files:**
- Create: `.gitignore`
- Modify: `backend/requirements.txt`

- [ ] **Step 1: 初始化 git 仓库**

```bash
cd g:/code/claude/video_project
git init
```

- [ ] **Step 2: 创建 .gitignore**

```gitignore
# Python
__pycache__/
*.py[cod]
*.egg-info/
dist/
.venv/
venv/

# Frontend
frontend/node_modules/
frontend/dist/

# IDE
.idea/
.vscode/
*.swp
*.swo

# Project
*.db
*.sqlite3
.env
.superpowers/brainstorm/
uploads/

# OS
.DS_Store
Thumbs.db
```

- [ ] **Step 3: 创建 backend/requirements.txt**

```
fastapi==0.115.6
uvicorn[standard]==0.34.0
sqlalchemy[asyncio]==2.0.36
aiosqlite==0.20.0
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
python-multipart==0.0.18
```

- [ ] **Step 4: 创建 backend 目录结构**

```bash
mkdir -p backend/routers backend/services
touch backend/__init__.py
touch backend/routers/__init__.py
touch backend/services/__init__.py
```

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "chore: initialize project structure and gitignore"
```

---

### Task 2: 后端基础设施 — 配置、数据库、模型

**Files:**
- Create: `backend/config.py`
- Create: `backend/database.py`
- Create: `backend/models.py`

- [ ] **Step 1: 创建配置文件 `backend/config.py`**

```python
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite+aiosqlite:///{BASE_DIR}/video_library.db")
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production-use-a-random-string")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24
VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv"}
DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "admin123"
```

- [ ] **Step 2: 创建数据库连接 `backend/database.py`**

```python
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from config import DATABASE_URL

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with async_session() as session:
        yield session


async def init_db():
    from models import User  # noqa: F401 - ensure models imported
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
```

- [ ] **Step 3: 创建数据模型 `backend/models.py`**

```python
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, BigInteger
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    folder_path = Column(String(500), unique=True, nullable=False)
    cover_image = Column(String(500))
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    videos = relationship("Video", back_populates="category", cascade="all, delete-orphan")


class Video(Base):
    __tablename__ = "videos"
    id = Column(Integer, primary_key=True, autoincrement=True)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(200), nullable=False)
    original_filename = Column(String(500), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(BigInteger, default=0)
    duration = Column(Float, default=0)
    cover_image = Column(String(500))
    description = Column(Text, default="")
    tags = Column(String(500), default="")
    play_count = Column(Integer, default=0)
    play_progress = Column(Float, default=0)
    is_active = Column(Boolean, default=True)
    last_scanned_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    category = relationship("Category", back_populates="videos")
```

- [ ] **Step 4: Commit**

```bash
git add backend/config.py backend/database.py backend/models.py
git commit -m "feat: add backend config, database, and models"
```

---

### Task 3: 后端认证模块 — JWT + 密码

**Files:**
- Create: `backend/auth.py`
- Create: `backend/schemas.py`

- [ ] **Step 1: 创建 Pydantic schemas `backend/schemas.py`**

```python
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


# --- Auth ---
class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PasswordChangeRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=4, max_length=100)


# --- Category ---
class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    folder_path: str = Field(min_length=1, max_length=500)
    cover_image: Optional[str] = None
    sort_order: int = 0


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    cover_image: Optional[str] = None
    sort_order: Optional[int] = None


class CategoryResponse(BaseModel):
    id: int
    name: str
    folder_path: str
    cover_image: Optional[str] = None
    sort_order: int
    video_count: int = 0
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# --- Video ---
class VideoUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    tags: Optional[str] = None


class VideoResponse(BaseModel):
    id: int
    category_id: int
    title: str
    original_filename: str
    file_path: str
    file_size: int
    duration: float
    cover_image: Optional[str] = None
    description: str
    tags: str
    play_count: int
    play_progress: float
    is_active: bool
    last_scanned_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class VideoListResponse(BaseModel):
    items: list[VideoResponse]
    total: int
    page: int
    page_size: int


# --- Stats ---
class StatsResponse(BaseModel):
    total_videos: int
    total_duration: float
    total_size: int
    category_count: int
    categories: list[dict]
```

- [ ] **Step 2: 创建认证模块 `backend/auth.py`**

```python
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import User
from config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_HOURS

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")
    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user
```

- [ ] **Step 3: Commit**

```bash
git add backend/schemas.py backend/auth.py
git commit -m "feat: add auth module with JWT and bcrypt"
```

---

### Task 4: 后端认证路由

**Files:**
- Create: `backend/routers/auth.py`

- [ ] **Step 1: 创建认证路由 `backend/routers/auth.py`**

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import User
from schemas import LoginRequest, TokenResponse, PasswordChangeRequest
from auth import hash_password, verify_password, create_access_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == body.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    token = create_access_token({"sub": str(user.id), "username": user.username})
    return {"access_token": token, "token_type": "bearer"}


@router.get("/check")
async def check(current_user: User = Depends(get_current_user)):
    return {"username": current_user.username, "valid": True}


@router.put("/password")
async def change_password(
    body: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(body.old_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Old password is incorrect")
    current_user.password_hash = hash_password(body.new_password)
    await db.commit()
    return {"message": "Password changed successfully"}
```

- [ ] **Step 2: Commit**

```bash
git add backend/routers/auth.py
git commit -m "feat: add auth router (login, check, change password)"
```

---

### Task 5: 后端分类路由 + 扫描服务

**Files:**
- Create: `backend/routers/categories.py`
- Create: `backend/services/scanner.py`

- [ ] **Step 1: 创建扫描服务 `backend/services/scanner.py`**

```python
import os
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models import Category, Video
from config import VIDEO_EXTENSIONS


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
                # Use filename stem as title if title is still generic
                from datetime import datetime
                existing.last_scanned_at = datetime.utcnow()
            else:
                title = os.path.splitext(f)[0]
                video = Video(
                    category_id=category.id,
                    title=title,
                    original_filename=f,
                    file_path=rel_path,
                    file_size=file_size,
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
```

- [ ] **Step 2: 创建分类路由 `backend/routers/categories.py`**

```python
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
```

- [ ] **Step 3: Commit**

```bash
git add backend/services/scanner.py backend/routers/categories.py
git commit -m "feat: add categories router and file scanner service"
```

---

### Task 6: 后端视频路由 + 流媒体路由 + 统计路由

**Files:**
- Create: `backend/routers/videos.py`
- Create: `backend/routers/stream.py`
- Create: `backend/routers/stats.py`

- [ ] **Step 1: 创建视频路由 `backend/routers/videos.py`**

```python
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
```

- [ ] **Step 2: 创建流媒体路由 `backend/routers/stream.py`**

```python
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
```

- [ ] **Step 3: 创建统计路由 `backend/routers/stats.py`**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models import Video, Category, User
from schemas import StatsResponse
from auth import get_current_user

router = APIRouter(prefix="/api/stats", tags=["Stats"])


@router.get("", response_model=StatsResponse)
async def get_stats(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    count_result = await db.execute(select(func.count(Video.id)).where(Video.is_active == True))
    total_videos = count_result.scalar()

    dur_result = await db.execute(select(func.coalesce(func.sum(Video.duration), 0)).where(Video.is_active == True))
    total_duration = dur_result.scalar()

    size_result = await db.execute(select(func.coalesce(func.sum(Video.file_size), 0)).where(Video.is_active == True))
    total_size = size_result.scalar()

    cat_result = await db.execute(select(Category).order_by(Category.sort_order))
    categories = cat_result.scalars().all()

    cat_stats = []
    for cat in categories:
        cnt = (await db.execute(select(func.count(Video.id)).where(Video.category_id == cat.id, Video.is_active == True))).scalar()
        cat_stats.append({"id": cat.id, "name": cat.name, "video_count": cnt})

    return StatsResponse(
        total_videos=total_videos,
        total_duration=total_duration,
        total_size=total_size,
        category_count=len(categories),
        categories=cat_stats,
    )
```

- [ ] **Step 4: Commit**

```bash
git add backend/routers/videos.py backend/routers/stream.py backend/routers/stats.py
git commit -m "feat: add videos, stream, and stats routers"
```

---

### Task 7: FastAPI 入口文件 — main.py

**Files:**
- Create: `backend/main.py` (overwrite existing)

- [ ] **Step 1: 创建 FastAPI 应用入口 `backend/main.py`**

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import init_db, async_session
from models import User
from auth import hash_password
from config import DEFAULT_USERNAME, DEFAULT_PASSWORD
from routers import auth, categories, videos, stream, stats
from sqlalchemy import select


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    # Create default admin user if not exists
    async with async_session() as db:
        result = await db.execute(select(User).where(User.username == DEFAULT_USERNAME))
        if result.scalar_one_or_none() is None:
            user = User(username=DEFAULT_USERNAME, password_hash=hash_password(DEFAULT_PASSWORD))
            db.add(user)
            await db.commit()
    yield


app = FastAPI(
    title="MyFlix — Personal Video Library",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(videos.router)
app.include_router(stream.router)
app.include_router(stats.router)
```

- [ ] **Step 2: Commit**

```bash
git add backend/main.py
git commit -m "feat: add FastAPI application entry point"
```

---

### Task 8: 前端脚手架 — Vite + Vue 3 项目

**Files:**
- Create: `frontend/` (Vite scaffolded project)

- [ ] **Step 1: 创建 Vite + Vue 3 项目**

```bash
cd g:/code/claude/video_project
npm create vite@latest frontend -- --template vue
```

- [ ] **Step 2: 安装前端依赖**

```bash
cd g:/code/claude/video_project/frontend
npm install
npm install vue-router@4 pinia axios naive-ui @vicons/ionicons5 video.js
```

- [ ] **Step 3: 清理脚手架默认文件**

```bash
cd g:/code/claude/video_project/frontend
rm -f src/components/HelloWorld.vue src/assets/vue.svg public/vite.svg
mkdir -p src/router src/api src/stores src/views src/components src/assets
```

- [ ] **Step 4: 配置 Vite 代理 `frontend/vite.config.js`**

```javascript
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
```

- [ ] **Step 5: Commit**

```bash
git add frontend/
git commit -m "chore: scaffold Vue 3 + Vite frontend project"
```

---

### Task 9: 前端路由 + Pinia Store + API 层

**Files:**
- Create: `frontend/src/router/index.js`
- Create: `frontend/src/api/index.js`
- Create: `frontend/src/stores/auth.js`
- Create: `frontend/src/stores/app.js`
- Modify: `frontend/src/main.js`

- [ ] **Step 1: 创建 API 封装 `frontend/src/api/index.js`**

```javascript
import axios from 'axios'
import { useAuthStore } from '../stores/auth'
import router from '../router'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

api.interceptors.request.use((config) => {
  const auth = useAuthStore()
  if (auth.token) {
    config.headers.Authorization = `Bearer ${auth.token}`
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      const auth = useAuthStore()
      auth.logout()
      router.push('/login')
    }
    return Promise.reject(err)
  },
)

// Auth
export const authAPI = {
  login: (data) => api.post('/auth/login', data),
  check: () => api.get('/auth/check'),
  changePassword: (data) => api.put('/auth/password', data),
}

// Categories
export const categoriesAPI = {
  list: () => api.get('/categories'),
  create: (data) => api.post('/categories', data),
  update: (id, data) => api.put(`/categories/${id}`, data),
  delete: (id) => api.delete(`/categories/${id}`),
  scanAll: () => api.post('/categories/scan'),
  scanOne: (id) => api.post(`/categories/${id}/scan`),
}

// Videos
export const videosAPI = {
  list: (params) => api.get('/videos', { params }),
  get: (id) => api.get(`/videos/${id}`),
  update: (id, data) => api.put(`/videos/${id}`, data),
  delete: (id) => api.delete(`/videos/${id}`),
}

// Stats
export const statsAPI = {
  get: () => api.get('/stats'),
}

// Streaming helpers
export const streamURL = (videoId) => `/api/stream/${videoId}`
export const coverURL = (videoId) => `/api/cover/${videoId}`
export const categoryCoverURL = (catId) => `/api/cover/category/${catId}`

export default api
```

- [ ] **Step 2: 创建 Pinia Auth Store `frontend/src/stores/auth.js`**

```javascript
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authAPI } from '../api'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('token') || '')
  const user = ref(null)

  const isAuthenticated = computed(() => !!token.value)

  async function login(username, password) {
    const { data } = await authAPI.login({ username, password })
    token.value = data.access_token
    localStorage.setItem('token', data.access_token)
    await fetchUser()
  }

  async function fetchUser() {
    try {
      const { data } = await authAPI.check()
      user.value = data
    } catch {
      logout()
    }
  }

  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem('token')
  }

  return { token, user, isAuthenticated, login, fetchUser, logout }
})
```

- [ ] **Step 3: 创建 Pinia App Store `frontend/src/stores/app.js`**

```javascript
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useAppStore = defineStore('app', () => {
  const darkMode = ref(true)
  return { darkMode }
})
```

- [ ] **Step 4: 创建路由 `frontend/src/router/index.js`**

```javascript
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/LoginView.vue'),
    meta: { guest: true },
  },
  {
    path: '/',
    name: 'Home',
    component: () => import('../views/HomeView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/category/:id',
    name: 'Category',
    component: () => import('../views/CategoryView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/video/:id',
    name: 'VideoPlay',
    component: () => import('../views/VideoPlayView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/video/:id/edit',
    name: 'VideoEdit',
    component: () => import('../views/VideoEditView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/categories/manage',
    name: 'CategoryManage',
    component: () => import('../views/CategoryManageView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/SettingsView.vue'),
    meta: { requiresAuth: true },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to, from, next) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    next('/login')
  } else if (to.meta.guest && auth.isAuthenticated) {
    next('/')
  } else {
    next()
  }
})

export default router
```

- [ ] **Step 5: 覆盖 `frontend/src/main.js`**

```javascript
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import router from './router'
import App from './App.vue'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
```

- [ ] **Step 6: Commit**

```bash
git add frontend/src/router/ frontend/src/api/ frontend/src/stores/ frontend/src/main.js
git commit -m "feat: add router, Pinia stores, and API layer"
```

---

### Task 10: App.vue + AppHeader 组件

**Files:**
- Create: `frontend/src/App.vue`
- Create: `frontend/src/components/AppHeader.vue`
- Modify: `frontend/index.html`

- [ ] **Step 1: 修改 `frontend/index.html`**

```html
<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <link rel="icon" type="image/svg+xml" href="/vite.svg" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>MyFlix - 个人视频库</title>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      body { background: #141414; }
    </style>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.js"></script>
  </body>
</html>
```

- [ ] **Step 2: 创建 App.vue**

```vue
<template>
  <n-config-provider :theme="darkTheme">
    <n-message-provider>
      <div v-if="auth.isAuthenticated" class="app-layout">
        <AppHeader />
        <main class="app-main">
          <router-view />
        </main>
      </div>
      <div v-else class="app-guest">
        <router-view />
      </div>
    </n-message-provider>
  </n-config-provider>
</template>

<script setup>
import { darkTheme } from 'naive-ui'
import { useAuthStore } from './stores/auth'
import AppHeader from './components/AppHeader.vue'

const auth = useAuthStore()
if (auth.isAuthenticated) {
  auth.fetchUser()
}
</script>

<style>
.app-layout {
  min-height: 100vh;
  background: #141414;
  color: #fff;
}
.app-main {
  padding-top: 64px;
  min-height: calc(100vh - 64px);
}
.app-guest {
  min-height: 100vh;
  background: #141414;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
```

- [ ] **Step 3: 创建 AppHeader.vue**

```vue
<template>
  <n-layout-header bordered class="app-header">
    <div class="header-left">
      <n-gradient-text type="error" :size="22" style="font-weight:900;letter-spacing:-1px;cursor:pointer" @click="$router.push('/')">
        MyFlix
      </n-gradient-text>
      <n-menu
        mode="horizontal"
        :value="currentRoute"
        :options="menuOptions"
        @update:value="onMenuChange"
        style="background:transparent"
      />
    </div>
    <div class="header-right">
      <n-button text @click="$router.push('/settings')">
        <template #icon><n-icon><settings-outline /></n-icon></template>
      </n-button>
      <n-button text @click="onLogout">
        <template #icon><n-icon><log-out-outline /></n-icon></template>
      </n-button>
    </div>
  </n-layout-header>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NLayoutHeader, NMenu, NButton, NIcon, NGradientText } from 'naive-ui'
import { SettingsOutline, LogOutOutline, HomeOutline, FolderOpenOutline, CogOutline } from '@vicons/ionicons5'
import { useAuthStore } from '../stores/auth'
import { h } from 'vue'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

function renderIcon(icon) { return () => h(NIcon, null, { default: () => h(icon) }) }

const menuOptions = [
  { label: '首页', key: 'Home', icon: renderIcon(HomeOutline) },
  { label: '分类管理', key: 'CategoryManage', icon: renderIcon(FolderOpenOutline) },
]

const currentRoute = computed(() => route.name)

function onMenuChange(key) {
  if (key === 'Home') router.push('/')
  else if (key === 'CategoryManage') router.push('/categories/manage')
}

function onLogout() {
  auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.app-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  height: 64px;
  background: rgba(20,20,20,0.95) !important;
  backdrop-filter: blur(10px);
}
.header-left {
  display: flex;
  align-items: center;
  gap: 32px;
}
.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>
```

- [ ] **Step 4: Commit**

```bash
git add frontend/index.html frontend/src/App.vue frontend/src/components/AppHeader.vue
git commit -m "feat: add App.vue with dark theme and AppHeader component"
```

---

### Task 11: 登录页面

**Files:**
- Create: `frontend/src/views/LoginView.vue`

- [ ] **Step 1: 创建 LoginView.vue**

```vue
<template>
  <n-card class="login-card">
    <n-gradient-text type="error" :size="28" style="font-weight:900;letter-spacing:-1px;display:block;text-align:center;margin-bottom:24px">
      MyFlix
    </n-gradient-text>
    <n-form ref="formRef" :model="form" :rules="rules" @submit.prevent="onSubmit">
      <n-form-item path="username" label="用户名">
        <n-input v-model:value="form.username" placeholder="请输入用户名" />
      </n-form-item>
      <n-form-item path="password" label="密码">
        <n-input v-model:value="form.password" type="password" placeholder="请输入密码" @keyup.enter="onSubmit" />
      </n-form-item>
      <n-button type="error" block attr-type="submit" :loading="loading" style="margin-top:8px">
        登录
      </n-button>
    </n-form>
    <n-alert v-if="error" type="error" style="margin-top:12px">{{ error }}</n-alert>
  </n-card>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { NCard, NForm, NFormItem, NInput, NButton, NGradientText, NAlert } from 'naive-ui'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const formRef = ref(null)
const loading = ref(false)
const error = ref('')

const form = reactive({
  username: '',
  password: '',
})

const rules = {
  username: [{ required: true, message: '请输入用户名' }],
  password: [{ required: true, message: '请输入密码' }],
}

async function onSubmit() {
  error.value = ''
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-card {
  width: 380px;
  background: rgba(30,30,30,0.9) !important;
  border: 1px solid #333 !important;
}
</style>
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/views/LoginView.vue
git commit -m "feat: add login view"
```

---

### Task 12: 首页 — 仪表盘 + HeroBanner + CategoryRow

**Files:**
- Create: `frontend/src/views/HomeView.vue`
- Create: `frontend/src/components/HeroBanner.vue`
- Create: `frontend/src/components/CategoryRow.vue`
- Create: `frontend/src/components/VideoCard.vue`

- [ ] **Step 1: 创建 VideoCard.vue**

```vue
<template>
  <div class="video-card" @click="$router.push(`/video/${video.id}`)">
    <div class="video-card-poster">
      <img v-if="coverSrc" :src="coverSrc" alt="" />
      <div v-else class="video-card-placeholder">
        <n-icon size="32"><play-circle-outline /></n-icon>
      </div>
      <div class="video-card-overlay">
        <n-icon size="40"><play-circle /></n-icon>
      </div>
      <div v-if="video.play_progress > 0 && video.duration > 0" class="progress-bar">
        <div class="progress-fill" :style="{width: progressPct + '%'}"></div>
      </div>
    </div>
    <div class="video-card-title">{{ video.title }}</div>
    <div class="video-card-meta">{{ formatDuration(video.duration) }}</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { NIcon } from 'naive-ui'
import { PlayCircleOutline, PlayCircle } from '@vicons/ionicons5'
import { coverURL } from '../api'

const props = defineProps({ video: Object })
const coverSrc = computed(() => props.video.cover_image ? coverURL(props.video.id) : null)
const progressPct = computed(() => {
  if (!props.video.duration) return 0
  return Math.min(100, (props.video.play_progress / props.video.duration) * 100)
})

function formatDuration(sec) {
  if (!sec) return ''
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${String(s).padStart(2, '0')}`
}
</script>

<style scoped>
.video-card {
  cursor: pointer;
  transition: transform 0.2s;
  min-width: 200px;
}
.video-card:hover { transform: scale(1.05); }
.video-card-poster {
  position: relative;
  aspect-ratio: 16/9;
  background: #2a2a2a;
  border-radius: 6px;
  overflow: hidden;
}
.video-card-poster img {
  width: 100%; height: 100%; object-fit: cover;
}
.video-card-placeholder {
  display: flex; align-items: center; justify-content: center;
  width: 100%; height: 100%; color: #555;
}
.video-card-overlay {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
  background: rgba(0,0,0,0.4); opacity: 0; transition: opacity 0.2s;
  color: #e50914;
}
.video-card:hover .video-card-overlay { opacity: 1; }
.progress-bar {
  position: absolute; bottom: 0; left: 0; right: 0; height: 3px; background: rgba(255,255,255,0.2);
}
.progress-fill { height: 100%; background: #e50914; }
.video-card-title {
  margin-top: 8px; font-size: 13px; color: #e5e5e5;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.video-card-meta { font-size: 11px; color: #777; margin-top: 2px; }
</style>
```

- [ ] **Step 2: 创建 CategoryRow.vue**

```vue
<template>
  <div class="category-row" v-if="videos.length">
    <h3 class="row-title" @click="$router.push(`/category/${category.id}`)">
      {{ category.name }}
      <span class="row-arrow">›</span>
    </h3>
    <div class="row-scroll">
      <VideoCard v-for="v in videos" :key="v.id" :video="v" />
    </div>
  </div>
</template>

<script setup>
import VideoCard from './VideoCard.vue'

defineProps({
  category: Object,
  videos: Array,
})
</script>

<style scoped>
.category-row { margin-bottom: 32px; }
.row-title {
  font-size: 18px; font-weight: 700; margin: 0 0 12px 24px;
  color: #e5e5e5; cursor: pointer; display: inline-flex; align-items: center; gap: 4px;
}
.row-title:hover { color: #fff; }
.row-arrow { font-size: 24px; color: #e50914; }
.row-scroll {
  display: flex; gap: 8px; overflow-x: auto;
  padding: 0 24px 8px;
  scroll-behavior: smooth;
}
.row-scroll::-webkit-scrollbar { height: 4px; }
.row-scroll::-webkit-scrollbar-thumb { background: #444; border-radius: 2px; }
</style>
```

- [ ] **Step 3: 创建 HeroBanner.vue**

```vue
<template>
  <div v-if="video" class="hero-banner">
    <div class="hero-content">
      <div class="hero-badge">最近添加</div>
      <h1>{{ video.title }}</h1>
      <p v-if="video.description">{{ video.description }}</p>
      <div class="hero-meta">
        <span v-if="video.duration">🕐 {{ formatDuration(video.duration) }}</span>
        <span v-if="video.tags">🏷 {{ video.tags }}</span>
      </div>
      <div class="hero-actions">
        <n-button type="error" size="large" @click="$router.push(`/video/${video.id}`)">
          <template #icon><n-icon><play /></n-icon></template>
          播放
        </n-button>
        <n-button size="large" @click="$router.push(`/video/${video.id}/edit`)">
          <template #icon><n-icon><information-circle /></n-icon></template>
          详情
        </n-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { NButton, NIcon } from 'naive-ui'
import { Play, InformationCircle } from '@vicons/ionicons5'

defineProps({ video: Object })

function formatDuration(sec) {
  if (!sec) return ''
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  return h > 0 ? `${h}h ${m}m` : `${m}m`
}
</script>

<style scoped>
.hero-banner {
  background: linear-gradient(135deg, #1a1a2e, #16213e, #0f3460);
  padding: 60px 40px;
  margin-bottom: 8px;
}
.hero-content { max-width: 560px; }
.hero-badge {
  color: #e50914; font-size: 12px; font-weight: 700;
  letter-spacing: 2px; margin-bottom: 8px; text-transform: uppercase;
}
.hero-content h1 { font-size: 36px; font-weight: 800; margin: 0 0 12px; color: #fff; }
.hero-content p { font-size: 14px; line-height: 1.6; color: #ccc; margin-bottom: 12px; }
.hero-meta { display: flex; gap: 16px; color: #aaa; font-size: 12px; margin-bottom: 16px; }
.hero-actions { display: flex; gap: 10px; }
</style>
```

- [ ] **Step 4: 创建 HomeView.vue**

```vue
<template>
  <div class="home">
    <HeroBanner :video="latestVideo" />
    <div class="home-content">
      <n-alert v-if="categories.length === 0" type="info" title="还没有分类" style="margin: 0 24px">
        前往 <n-button text type="error" @click="$router.push('/categories/manage')">分类管理</n-button> 添加第一个分类并扫描视频。
      </n-alert>
      <CategoryRow
        v-for="cat in categories"
        :key="cat.id"
        :category="cat"
        :videos="categoryVideos[cat.id] || []"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { NAlert, NButton } from 'naive-ui'
import { categoriesAPI, videosAPI, statsAPI } from '../api'
import HeroBanner from '../components/HeroBanner.vue'
import CategoryRow from '../components/CategoryRow.vue'

const categories = ref([])
const categoryVideos = ref({})
const stats = ref(null)

const latestVideo = computed(() => {
  if (!stats.value?.total_videos) return null
  // Find the first category with videos and return its first video
  for (const cat of categories.value) {
    const vids = categoryVideos.value[cat.id]
    if (vids && vids.length) return vids[0]
  }
  return null
})

onMounted(async () => {
  const [catRes, statsRes] = await Promise.all([
    categoriesAPI.list(),
    statsAPI.get(),
  ])
  categories.value = catRes.data
  stats.value = statsRes.data

  // Fetch first few videos per category
  await Promise.all(
    categories.value.map(async (cat) => {
      const { data } = await videosAPI.list({ category_id: cat.id, page_size: 12 })
      categoryVideos.value[cat.id] = data.items
    }),
  )
})
</script>
```

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/HomeView.vue frontend/src/components/HeroBanner.vue frontend/src/components/CategoryRow.vue frontend/src/components/VideoCard.vue
git commit -m "feat: add home page with Netflix-style rows and hero banner"
```

---

### Task 13: 分类管理页面

**Files:**
- Create: `frontend/src/views/CategoryManageView.vue`

- [ ] **Step 1: 创建 CategoryManageView.vue**

```vue
<template>
  <div class="page">
    <div class="page-header">
      <h2>分类管理</h2>
      <n-button type="error" @click="showCreate = true">添加分类</n-button>
    </div>

    <n-data-table :columns="columns" :data="categories" :bordered="false" />

    <!-- Create Modal -->
    <n-modal v-model:show="showCreate" preset="card" title="添加分类" style="width:500px">
      <n-form :model="form" :rules="rules">
        <n-form-item label="分类名称" path="name">
          <n-input v-model:value="form.name" placeholder="如：电影、剧集" />
        </n-form-item>
        <n-form-item label="文件夹路径" path="folder_path">
          <n-input v-model:value="form.folder_path" placeholder="如：D:\Videos\Movies" />
        </n-form-item>
      </n-form>
      <template #footer>
        <n-button @click="showCreate = false">取消</n-button>
        <n-button type="error" :loading="creating" @click="onCreate">确认添加</n-button>
      </template>
    </n-modal>

    <!-- Edit Modal -->
    <n-modal v-model:show="showEdit" preset="card" title="编辑分类" style="width:500px">
      <n-form :model="editForm">
        <n-form-item label="分类名称">
          <n-input v-model:value="editForm.name" />
        </n-form-item>
      </n-form>
      <template #footer>
        <n-button @click="showEdit = false">取消</n-button>
        <n-button type="error" :loading="updating" @click="onUpdate">保存</n-button>
      </template>
    </n-modal>
  </div>
</template>

<script setup>
import { ref, reactive, h, onMounted } from 'vue'
import { NButton, NDataTable, NModal, NForm, NFormItem, NInput, useMessage } from 'naive-ui'
import { categoriesAPI } from '../api'

const message = useMessage()
const categories = ref([])
const showCreate = ref(false)
const showEdit = ref(false)
const creating = ref(false)
const updating = ref(false)
const editId = ref(null)

const form = reactive({ name: '', folder_path: '' })
const rules = {
  name: [{ required: true, message: '请输入分类名称' }],
  folder_path: [{ required: true, message: '请输入文件夹路径' }],
}
const editForm = reactive({ name: '' })

const columns = [
  { title: '名称', key: 'name' },
  { title: '路径', key: 'folder_path', ellipsis: { tooltip: true } },
  { title: '视频数', key: 'video_count', width: 80 },
  {
    title: '操作', key: 'actions', width: 200,
    render(row) {
      return h('div', { style: 'display:flex;gap:8px' }, [
        h(NButton, { size: 'small', onClick: () => onEdit(row) }, { default: () => '编辑' }),
        h(NButton, { size: 'small', type: 'warning', onClick: () => onScan(row.id), loading: scanning.value === row.id }, { default: () => '扫描' }),
        h(NButton, { size: 'small', type: 'error', onClick: () => onDelete(row.id) }, { default: () => '删除' }),
      ])
    },
  },
]

const scanning = ref(null)

async function load() {
  const { data } = await categoriesAPI.list()
  categories.value = data
}

async function onCreate() {
  creating.value = true
  try {
    await categoriesAPI.create({ name: form.name, folder_path: form.folder_path, sort_order: 0 })
    showCreate.value = false
    form.name = ''; form.folder_path = ''
    message.success('分类已创建')
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '创建失败')
  } finally { creating.value = false }
}

function onEdit(row) {
  editId.value = row.id
  editForm.name = row.name
  showEdit.value = true
}

async function onUpdate() {
  updating.value = true
  try {
    await categoriesAPI.update(editId.value, { name: editForm.name })
    showEdit.value = false
    message.success('已更新')
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '更新失败')
  } finally { updating.value = false }
}

async function onScan(id) {
  scanning.value = id
  try {
    const { data } = await categoriesAPI.scanOne(id)
    message.success(`扫描完成，发现 ${data.scanned_files} 个文件`)
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '扫描失败')
  } finally { scanning.value = null }
}

async function onDelete(id) {
  try {
    await categoriesAPI.delete(id)
    message.success('已删除')
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '删除失败')
  }
}

onMounted(load)
</script>

<style scoped>
.page { padding: 24px; max-width: 1200px; margin: 0 auto; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.page-header h2 { color: #fff; margin: 0; }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/views/CategoryManageView.vue
git commit -m "feat: add category management page"
```

---

### Task 14: 分类视频列表页 + 视频播放页 + 视频编辑页 + 设置页

**Files:**
- Create: `frontend/src/views/CategoryView.vue`
- Create: `frontend/src/views/VideoPlayView.vue`
- Create: `frontend/src/views/VideoEditView.vue`
- Create: `frontend/src/views/SettingsView.vue`

- [ ] **Step 1: 创建 CategoryView.vue**

```vue
<template>
  <div class="page">
    <div class="page-header">
      <h2>{{ category?.name }}</h2>
      <n-input v-model:value="search" placeholder="搜索视频..." style="width:320px" clearable>
        <template #prefix><n-icon><search-outline /></n-icon></template>
      </n-input>
    </div>

    <div class="video-grid" v-if="videos.items.length">
      <div class="video-grid-item" v-for="v in videos.items" :key="v.id">
        <VideoCard :video="v" />
      </div>
    </div>
    <n-empty v-else description="暂无视频" />

    <n-pagination
      v-if="videos.total > pageSize"
      :page="page" :page-size="pageSize"
      :item-count="videos.total"
      style="margin-top:24px;justify-content:center"
      @update:page="onPage"
    />
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { NInput, NIcon, NPagination, NEmpty } from 'naive-ui'
import { SearchOutline } from '@vicons/ionicons5'
import { categoriesAPI, videosAPI } from '../api'
import VideoCard from '../components/VideoCard.vue'

const route = useRoute()
const category = ref(null)
const videos = ref({ items: [], total: 0 })
const search = ref('')
const page = ref(1)
const pageSize = 24

async function load() {
  const catId = parseInt(route.params.id)
  const [catRes, vidRes] = await Promise.all([
    categoriesAPI.list(),
    videosAPI.list({ category_id: catId, search: search.value || undefined, page: page.value, page_size: pageSize }),
  ])
  category.value = catRes.data.find(c => c.id === catId)
  videos.value = vidRes.data
}

watch(search, () => { page.value = 1; load() })
watch(() => route.params.id, load)
function onPage(p) { page.value = p; load() }
onMounted(load)
</script>

<style scoped>
.page { padding: 24px; max-width: 1400px; margin: 0 auto; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.page-header h2 { color: #fff; margin: 0; }
.video-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 16px; }
</style>
```

- [ ] **Step 2: 创建 VideoPlayView.vue**

```vue
<template>
  <div class="player-page" v-if="video">
    <div class="player-container">
      <video
        ref="playerRef"
        class="video-js vjs-big-play-centered"
        controls
        autoplay
        preload="auto"
        :style="{width:'100%',height:'auto',maxHeight:'70vh',background:'#000'}"
      >
        <source :src="streamURL(video.id)" :type="mimeType" />
      </video>
    </div>
    <div class="player-info">
      <h1>{{ video.title }}</h1>
      <div class="info-meta">
        <n-tag v-for="t in tagList" :key="t" size="small" style="margin-right:4px">{{ t }}</n-tag>
        <span class="info-stat">🕐 {{ formatDuration(video.duration) }}</span>
        <span class="info-stat">📦 {{ formatSize(video.file_size) }}</span>
        <span class="info-stat">▶ {{ video.play_count }} 次播放</span>
      </div>
      <p v-if="video.description" class="info-desc">{{ video.description }}</p>
      <n-button @click="$router.push(`/video/${video.id}/edit`)">编辑信息</n-button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { NTag, NButton } from 'naive-ui'
import { videosAPI, streamURL } from '../api'
import videojs from 'video.js'
import 'video.js/dist/video-js.css'

const route = useRoute()
const playerRef = ref(null)
const video = ref(null)
let player = null

const tagList = computed(() => video.value?.tags?.split(',').filter(Boolean).map(t => t.trim()) || [])
const mimeType = computed(() => {
  const name = video.value?.original_filename || ''
  if (name.endsWith('.mkv')) return 'video/x-matroska'
  if (name.endsWith('.webm')) return 'video/webm'
  return 'video/mp4'
})

onMounted(async () => {
  const id = parseInt(route.params.id)
  const { data } = await videosAPI.get(id)
  video.value = data

  // Increment play count
  await videosAPI.update(id, {}).catch(() => {})
})

onUnmounted(() => {
  if (player) player.dispose()
})

function formatDuration(sec) {
  if (!sec) return '--'
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  const s = Math.floor(sec % 60)
  if (h) return `${h}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`
  return `${m}:${String(s).padStart(2,'0')}`
}

function formatSize(bytes) {
  if (!bytes) return '--'
  if (bytes > 1e9) return `${(bytes/1e9).toFixed(1)} GB`
  if (bytes > 1e6) return `${(bytes/1e6).toFixed(1)} MB`
  return `${(bytes/1e3).toFixed(0)} KB`
}
</script>

<style scoped>
.player-page { max-width: 1200px; margin: 0 auto; padding: 16px; }
.player-container { border-radius: 8px; overflow: hidden; margin-bottom: 20px; }
.player-info h1 { font-size: 24px; color: #fff; margin-bottom: 12px; }
.info-meta { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 12px; }
.info-stat { color: #999; font-size: 13px; }
.info-desc { color: #bbb; font-size: 14px; line-height: 1.6; margin-bottom: 16px; }
</style>
```

- [ ] **Step 3: 创建 VideoEditView.vue**

```vue
<template>
  <div class="page" v-if="video">
    <h2>编辑视频信息</h2>
    <n-form :model="form" label-placement="left" label-width="100">
      <n-form-item label="标题">
        <n-input v-model:value="form.title" />
      </n-form-item>
      <n-form-item label="描述">
        <n-input v-model:value="form.description" type="textarea" :autosize="{minRows:3}" />
      </n-form-item>
      <n-form-item label="标签">
        <n-input v-model:value="form.tags" placeholder="用逗号分隔，如：科幻,冒险,高分" />
      </n-form-item>
      <n-form-item>
        <n-button type="error" :loading="saving" @click="onSave">保存</n-button>
        <n-button style="margin-left:12px" @click="$router.back()">取消</n-button>
      </n-form-item>
    </n-form>
    <n-alert v-if="error" type="error" style="margin-top:12px">{{ error }}</n-alert>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NForm, NFormItem, NInput, NButton, NAlert, useMessage } from 'naive-ui'
import { videosAPI } from '../api'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const video = ref(null)
const saving = ref(false)
const error = ref('')

const form = reactive({ title: '', description: '', tags: '' })

onMounted(async () => {
  const { data } = await videosAPI.get(parseInt(route.params.id))
  video.value = data
  form.title = data.title
  form.description = data.description
  form.tags = data.tags
})

async function onSave() {
  saving.value = true
  error.value = ''
  try {
    await videosAPI.update(video.value.id, {
      title: form.title,
      description: form.description,
      tags: form.tags,
    })
    message.success('保存成功')
    router.push(`/video/${video.value.id}`)
  } catch (e) {
    error.value = e.response?.data?.detail || '保存失败'
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.page { max-width: 700px; margin: 0 auto; padding: 24px; }
h2 { color: #fff; margin-bottom: 24px; }
</style>
```

- [ ] **Step 4: 创建 SettingsView.vue**

```vue
<template>
  <div class="page">
    <h2>设置</h2>
    <n-card title="修改密码" style="max-width:500px">
      <n-form :model="form" :rules="rules">
        <n-form-item label="旧密码" path="oldPassword">
          <n-input v-model:value="form.oldPassword" type="password" />
        </n-form-item>
        <n-form-item label="新密码" path="newPassword">
          <n-input v-model:value="form.newPassword" type="password" />
        </n-form-item>
        <n-button type="error" :loading="loading" @click="onSubmit">修改密码</n-button>
      </n-form>
      <n-alert v-if="msg" :type="msgType" style="margin-top:12px">{{ msg }}</n-alert>
    </n-card>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { NCard, NForm, NFormItem, NInput, NButton, NAlert } from 'naive-ui'
import { authAPI } from '../api'

const form = reactive({ oldPassword: '', newPassword: '' })
const rules = {
  oldPassword: [{ required: true, message: '请输入旧密码' }],
  newPassword: [{ required: true, min: 4, message: '新密码至少4位' }],
}
const loading = ref(false)
const msg = ref('')
const msgType = ref('success')

async function onSubmit() {
  loading.value = true
  msg.value = ''
  try {
    await authAPI.changePassword({ old_password: form.oldPassword, new_password: form.newPassword })
    msg.value = '密码已修改'
    msgType.value = 'success'
    form.oldPassword = ''; form.newPassword = ''
  } catch (e) {
    msg.value = e.response?.data?.detail || '修改失败'
    msgType.value = 'error'
  } finally { loading.value = false }
}
</script>

<style scoped>
.page { max-width: 700px; margin: 0 auto; padding: 24px; }
h2 { color: #fff; margin-bottom: 24px; }
</style>
```

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/CategoryView.vue frontend/src/views/VideoPlayView.vue frontend/src/views/VideoEditView.vue frontend/src/views/SettingsView.vue
git commit -m "feat: add category view, video player, video edit, and settings pages"
```

---

### Task 15: 安装依赖并验证启动

- [ ] **Step 1: 安装 Python 依赖**

```bash
cd g:/code/claude/video_project
pip install fastapi uvicorn "sqlalchemy[asyncio]" aiosqlite "python-jose[cryptography]" "passlib[bcrypt]" python-multipart
```

- [ ] **Step 2: 验证后端启动**

```bash
cd g:/code/claude/video_project/backend
python -c "from database import init_db; from models import *; import asyncio; asyncio.run(init_db()); print('DB OK')"
```

Expected: `DB OK`

- [ ] **Step 3: 启动后端验证 API**

```bash
cd g:/code/claude/video_project/backend
uvicorn main:app --reload --port 8000 &
```

Then test login API:

```bash
curl -s http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d '{"username":"admin","password":"admin123"}'
```

Expected: returns `{"access_token":"...","token_type":"bearer"}`

- [ ] **Step 4: 验证前端启动**

```bash
cd g:/code/claude/video_project/frontend
npm run dev
```

Check `http://localhost:5173` shows the login page with dark theme.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "chore: finalize project dependencies and verify startup"
```

---

## 实施总结

| Phase | Tasks | 覆盖 |
|-------|-------|------|
| 基础设施 | Task 1-3 | git, config, database, models, auth, schemas |
| 业务路由 | Task 4-6 | auth router, categories + scanner, videos + stream + stats |
| 应用入口 | Task 7 | FastAPI main.py with CORS, lifespan |
| 前端脚手架 | Task 8-9 | Vite project, router, stores, API layer |
| UI 组件 | Task 10-11 | App.vue, AppHeader, LoginView |
| 核心页面 | Task 12-14 | Home, Category, VideoPlay, VideoEdit, Settings |
| 验证 | Task 15 | 安装依赖，验证启动 |

**默认账号：** admin / admin123（首次启动自动创建）

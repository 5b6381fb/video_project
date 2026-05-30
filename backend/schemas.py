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

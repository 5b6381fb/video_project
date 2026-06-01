"""
Pydantic 数据校验模型（Schemas）

定义所有 API 请求和响应的数据结构，FastAPI 自动根据这些模型进行参数校验和序列化。

模型分组：
  - Auth：登录请求、Token 响应、密码修改
  - Category：分类创建、更新、响应
  - Video：视频更新、响应、分页列表
  - Stats：统计概览
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


# ==================== 认证相关 ====================

class LoginRequest(BaseModel):
    """登录请求体"""
    username: str                              # 用户名
    password: str                              # 密码


class TokenResponse(BaseModel):
    """登录成功返回的 JWT Token"""
    access_token: str                          # JWT 访问令牌
    token_type: str = "bearer"                 # Token 类型（固定为 bearer）


class PasswordChangeRequest(BaseModel):
    """修改密码请求体"""
    old_password: str                          # 旧密码（用于验证身份）
    new_password: str = Field(min_length=4, max_length=100)  # 新密码（4-100 字符）


# ==================== 分类相关 ====================

class CategoryCreate(BaseModel):
    """创建分类请求体"""
    name: str = Field(min_length=1, max_length=100)       # 分类名称
    folder_path: str = Field(min_length=1, max_length=500) # 绑定的本地文件夹绝对路径
    cover_image: Optional[str] = None                      # 封面图路径（可选）
    sort_order: int = 0                                    # 排序权重


class CategoryUpdate(BaseModel):
    """更新分类请求体 —— 所有字段可选，只传需要修改的字段"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    cover_image: Optional[str] = None
    sort_order: Optional[int] = None


class CategoryResponse(BaseModel):
    """分类响应体（列表/详情通用）"""
    id: int                                    # 分类 ID
    name: str                                  # 分类名称
    folder_path: str                           # 文件夹路径
    cover_image: Optional[str] = None          # 封面图
    sort_order: int                            # 排序权重
    video_count: int = 0                       # 该分类下的活跃视频数
    created_at: Optional[datetime] = None      # 创建时间

    model_config = {"from_attributes": True}   # 允许从 SQLAlchemy 模型直接转换


# ==================== 视频相关 ====================

class VideoUpdate(BaseModel):
    """更新视频元数据请求体 —— 可修改标题、描述、标签"""
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    tags: Optional[str] = None                 # 逗号分隔的标签字符串


class VideoResponse(BaseModel):
    """视频响应体（详情/列表项）"""
    id: int
    category_id: int                           # 所属分类 ID
    title: str                                 # 视频标题
    original_filename: str                     # 原始文件名
    file_path: str                             # 相对路径
    subfolder: Optional[str] = None            # 子文件夹路径（相对于分类根目录）
    file_size: int                             # 文件大小（字节）
    duration: float                            # 时长（秒）
    cover_image: Optional[str] = None          # 封面图
    description: str                           # 简介
    tags: str                                  # 标签
    play_count: int                            # 播放次数
    play_progress: float                       # 播放进度（秒）
    is_active: bool                            # 是否活跃
    last_scanned_at: Optional[datetime] = None # 最后扫描时间
    created_at: Optional[datetime] = None      # 入库时间

    model_config = {"from_attributes": True}


class VideoListResponse(BaseModel):
    """视频分页列表响应"""
    items: list[VideoResponse]                 # 当前页视频列表
    total: int                                 # 符合条件的总记录数
    page: int                                  # 当前页码
    page_size: int                             # 每页数量


# ==================== 统计相关 ====================

class StatsResponse(BaseModel):
    """首页统计概览响应"""
    total_videos: int                          # 视频总数
    total_duration: float                      # 总时长（秒）
    total_size: int                            # 总文件大小（字节）
    category_count: int                        # 分类数量
    categories: list[dict]                     # 各分类的视频数量（[{id, name, video_count}]）

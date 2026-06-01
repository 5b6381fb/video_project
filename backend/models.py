"""
SQLAlchemy ORM 数据模型

定义三张核心表：
  - User：用户表（单用户系统）
  - Category：视频分类表（每个分类对应一个本地文件夹）
  - Video：视频文件表（存储视频元数据）
"""
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, BigInteger
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base


class User(Base):
    """用户模型 —— 单用户登录"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)          # 自增主键
    username = Column(String(50), unique=True, nullable=False)          # 用户名（唯一）
    password_hash = Column(String(256), nullable=False)                 # bcrypt 密码哈希
    created_at = Column(DateTime, server_default=func.now())           # 创建时间


class Category(Base):
    """分类模型 —— 一个分类绑定一个本地文件夹"""
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, autoincrement=True)          # 自增主键
    name = Column(String(100), nullable=False)                          # 分类显示名称（可自定义）
    folder_path = Column(String(500), unique=True, nullable=False)      # 本地文件夹绝对路径（唯一，避免重复绑定）
    cover_image = Column(String(500))                                   # 分类封面图路径（可选）
    sort_order = Column(Integer, default=0)                             # 排序权重（越小越靠前）
    created_at = Column(DateTime, server_default=func.now())           # 创建时间
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())  # 更新时间

    # 关联视频列表，删除分类时级联删除视频记录（不删文件）
    videos = relationship("Video", back_populates="category", cascade="all, delete-orphan")


class Video(Base):
    """视频模型 —— 存储扫描到的视频文件元数据"""
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, autoincrement=True)          # 自增主键
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)  # 所属分类
    title = Column(String(200), nullable=False)                         # 视频标题（可手动修改）
    original_filename = Column(String(500), nullable=False)             # 原始文件名，用于扫描时匹配已有视频
    file_path = Column(String(500), nullable=False)                     # 相对于分类文件夹的文件路径
    subfolder = Column(String(500), nullable=True)                      # 子文件夹路径（相对于分类根目录），用于层级展示
    file_size = Column(BigInteger, default=0)                           # 文件大小（字节）
    duration = Column(Float, default=0)                                 # 视频时长（秒），扫描时由 ffprobe 提取
    cover_image = Column(String(500))                                   # 视频封面图路径（可选）
    description = Column(Text, default="")                              # 视频简介
    tags = Column(String(500), default="")                              # 标签（逗号分隔）
    play_count = Column(Integer, default=0)                             # 播放次数
    play_progress = Column(Float, default=0)                            # 播放进度（秒），用于断点续播
    is_active = Column(Boolean, default=True)                           # 是否活跃（False 表示软删除）
    last_scanned_at = Column(DateTime)                                  # 最后一次扫描时间
    created_at = Column(DateTime, server_default=func.now())           # 首次发现时间
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())  # 更新时间

    # 反向关联所属分类
    category = relationship("Category", back_populates="videos")

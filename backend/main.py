"""
MyFlix 应用入口 —— FastAPI 应用工厂

功能：
  - 启动时自动初始化数据库并创建默认管理员用户
  - 配置 CORS 中间件（允许前端开发服务器跨域）
  - 注册所有路由模块
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import init_db, async_session
from models import User
from auth import hash_password
from config import DEFAULT_USERNAME, DEFAULT_PASSWORD
from routers import auth, categories, videos, stream, stats, hls
from sqlalchemy import select


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理

    启动时：
      1. 创建所有数据库表
      2. 若默认管理员不存在则自动创建（admin/admin123）
    关闭时：无特殊清理操作
    """
    # 启动：初始化数据库
    await init_db()

    # 创建默认管理员用户（仅首次启动时）
    async with async_session() as db:
        result = await db.execute(
            select(User).where(User.username == DEFAULT_USERNAME)
        )
        if result.scalar_one_or_none() is None:
            user = User(
                username=DEFAULT_USERNAME,
                password_hash=hash_password(DEFAULT_PASSWORD)
            )
            db.add(user)
            await db.commit()

    yield  # 应用运行期间在此处暂停

    # 关闭时的清理操作（当前无需处理）


# 创建 FastAPI 应用实例
app = FastAPI(
    title="MyFlix — Personal Video Library",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS 中间件：允许 Vite 开发服务器 (5173 端口) 跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册各功能模块路由
app.include_router(auth.router)         # 认证：登录、Token 验证、修改密码
app.include_router(categories.router)   # 分类：CRUD + 扫描触发
app.include_router(videos.router)       # 视频：列表查询、详情、编辑、软删除
app.include_router(stream.router)       # 流媒体：Range 传输 + 封面图
app.include_router(stats.router)        # 统计：概览数据
app.include_router(hls.router)          # HLS：m3u8 播放列表 + TS 分片

# 启动方式：uvicorn main:app --reload --port 8000
# API 文档：http://localhost:8000/docs（Swagger UI 自动生成）

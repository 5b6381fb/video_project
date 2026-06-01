"""
数据库连接模块

使用 SQLAlchemy 异步引擎连接 PostgreSQL，提供会话工厂和初始化函数。
"""
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from config import DATABASE_URL

# 创建异步数据库引擎（echo=False 关闭 SQL 日志）
engine = create_async_engine(DATABASE_URL, echo=False)

# 异步会话工厂：每次请求创建一个新会话，提交后自动过期属性
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    """SQLAlchemy 声明式基类，所有 ORM 模型继承此类"""
    pass


async def get_db():
    """FastAPI 依赖注入：为每个请求提供数据库会话，请求结束后自动关闭"""
    async with async_session() as session:
        yield session


async def init_db():
    """初始化数据库：创建所有未存在的表（仅在应用启动时调用）"""

    # 1. 确保所有模型被导入才能建表
    from models import User  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 2. 为已有数据库做增量迁移（新增列等）
    #    使用 IF NOT EXISTS 保证幂等性
    migrations = [
        "ALTER TABLE videos ADD COLUMN IF NOT EXISTS subfolder VARCHAR(500)",
    ]
    async with engine.begin() as conn:
        for stmt in migrations:
            await conn.execute(text(stmt))

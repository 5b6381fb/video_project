"""
MyFlix 应用配置文件

包含数据库连接、JWT 认证、视频扫描等所有配置项。
可通过环境变量覆盖默认值。
"""
import os

# 项目根目录（backend 文件夹）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 数据库配置：默认使用 PostgreSQL（异步驱动 asyncpg），可通过环境变量 DATABASE_URL 覆盖
DEFAULT_DATABASE_URL = "postgresql+asyncpg://myuser:mypassword@localhost:5432/mydb"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)

# JWT 认证配置
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production-use-a-random-string")  # 生产环境务必修改
ALGORITHM = "HS256"                         # JWT 签名算法
ACCESS_TOKEN_EXPIRE_HOURS = 24              # Token 过期时间（小时）

# 支持的视频文件扩展名（扫描时用于过滤）
VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv"}

# 默认管理员账号（首次启动时自动创建）
DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "admin123"

# 视频封面图存储目录
COVER_DIR = os.path.join(BASE_DIR, "covers")

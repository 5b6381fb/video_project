import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite+aiosqlite:///{BASE_DIR}/video_library.db")
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production-use-a-random-string")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24
VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv"}
DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "admin123"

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
app.include_router(hls.router)

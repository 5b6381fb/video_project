"""
文件夹扫描服务

遍历分类绑定的本地文件夹，自动发现视频文件并入库。
使用 ffprobe 提取视频时长等元数据。

扫描逻辑：
  1. 递归遍历文件夹
  2. 按扩展名过滤视频文件
  3. 按相对路径（file_path）匹配已有记录（精确匹配，支持同名不同目录）
  4. 未匹配到 → 按原始文件名回退匹配（处理文件重命名/移动）
  5. 仍未匹配到 → 新建视频记录
  6. 数据库中存在但磁盘已删除的文件 → 标记为 inactive（软删除）
"""
import os
import subprocess
import json
import hashlib
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from models import Category, Video
from config import VIDEO_EXTENSIONS, COVER_DIR

logger = logging.getLogger(__name__)


def get_video_duration(file_path: str) -> float:
    """
    使用 ffprobe 提取视频时长（秒）。

    通过 JSON 格式输出直接解析 duration 字段。
    使用 binary 模式避免 Windows GBK 编码问题。
    失败时返回 0（不抛出异常，允许扫描继续）。
    """
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet",
                "-print_format", "json",
                "-show_format", file_path,
            ],
            capture_output=True,       # binary mode（避免 Windows GBK 编码错误）
            timeout=30,
        )
        if result.returncode == 0 and result.stdout:
            info = json.loads(result.stdout.decode("utf-8", errors="replace"))
            return float(info.get("format", {}).get("duration", 0))
    except (subprocess.TimeoutExpired, json.JSONDecodeError, ValueError, FileNotFoundError, TypeError):
        pass
    return 0


def _cover_path(file_path: str) -> str:
    """根据源文件路径生成封面图路径"""
    h = hashlib.md5(file_path.encode("utf-8")).hexdigest()
    return os.path.join(COVER_DIR, f"{h}.jpg")


def extract_cover(file_path: str, duration: float):
    """
    从视频中提取一帧作为封面图。

    取视频 10% 位置的一帧（最少 5 秒，避免片头黑屏），
    缩放到 320px 宽，保存为 JPEG。
    使用 CUDA 加速解码。失败时记录日志但不抛出异常。
    """
    cover_path = _cover_path(file_path)
    if os.path.exists(cover_path):
        return cover_path  # 已有封面

    os.makedirs(COVER_DIR, exist_ok=True)

    # 取 10% 位置，最少 5 秒（避免片头黑屏）
    seek_time = max(5, duration * 0.1)

    try:
        result = subprocess.run(
            [
                "ffmpeg", "-y",
                "-hwaccel", "cuda",              # CUDA 加速解码（最耗性能的部分）
                "-ss", str(seek_time),
                "-i", file_path,
                "-vf", "scale=320:-1",           # CPU 缩放（单帧极轻量）
                "-vframes", "1",
                "-q:v", "3",
                cover_path,
            ],
            capture_output=True,
            timeout=30,
        )
        if result.returncode != 0:
            stderr = result.stderr.decode("utf-8", errors="replace")[:500]
            logger.warning("extract_cover ffmpeg failed (rc=%d) for %s: %s",
                           result.returncode, file_path, stderr)
    except subprocess.TimeoutExpired:
        logger.warning("extract_cover timed out for %s", file_path)

    return cover_path if os.path.exists(cover_path) else None


async def scan_category(db: AsyncSession, category: Category):
    """
    扫描单个分类绑定的文件夹

    返回：发现的视频文件数量
    可抛出 ValueError（文件夹不存在）
    """
    folder = category.folder_path
    if not os.path.isdir(folder):
        raise ValueError(f"Folder not found: {folder}")

    scanned_files = set()  # 本次扫描发现的文件名集合

    # 递归遍历文件夹
    for root, dirs, files in os.walk(folder):
        for f in files:
            # 过滤非视频文件
            ext = os.path.splitext(f)[1].lower()
            if ext not in VIDEO_EXTENSIONS:
                continue

            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(full_path, folder)  # 相对于分类根目录的路径
            subfolder = os.path.dirname(rel_path)          # 子文件夹路径（空字符串表示根目录）
            file_size = os.path.getsize(full_path)
            scanned_files.add(rel_path)                    # 改为用相对路径去重，支持子文件夹

            # 按相对路径匹配已有视频记录（比按文件名更准确，支持同名不同目录）
            result = await db.execute(
                select(Video).where(
                    Video.category_id == category.id,
                    Video.file_path == rel_path,
                )
            )
            existing = result.scalar_one_or_none()

            # 回退匹配：按原始文件名匹配（处理文件重命名或跨文件夹移动）
            if not existing:
                result = await db.execute(
                    select(Video).where(
                        Video.category_id == category.id,
                        Video.original_filename == f,
                        Video.is_active == True,
                    )
                )
                existing = result.scalar_one_or_none()
                if existing:
                    # 文件被移动/重命名 → 更新路径和子文件夹信息
                    existing.file_path = rel_path
                    existing.subfolder = subfolder or None

            if existing:
                # 已存在 → 更新大小、时长、子文件夹、扫描时间
                existing.file_size = file_size
                existing.duration = get_video_duration(full_path)
                # 提取封面（仅当有有效时长时）
                if existing.duration > 0:
                    cover = extract_cover(full_path, existing.duration)
                    if cover:
                        existing.cover_image = cover
                from datetime import datetime
                existing.last_scanned_at = datetime.utcnow()
            else:
                # 新文件 → 创建视频记录，标题默认使用文件名（不含扩展名）
                title = os.path.splitext(f)[0]
                duration = get_video_duration(full_path)
                cover = extract_cover(full_path, duration) if duration > 0 else None
                video = Video(
                    category_id=category.id,
                    title=title,
                    original_filename=f,
                    file_path=rel_path,
                    subfolder=subfolder or None,  # 空字符串转 None，前端统一判断
                    file_size=file_size,
                    duration=duration,
                    cover_image=cover,
                )
                db.add(video)

    # 标记缺失文件：数据库中标记为活跃但磁盘上已不存在的文件 → 软删除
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
    """
    全库扫描：遍历所有分类并依次扫描

    返回：扫描的分类数 + 发现的文件总数
    """
    result = await db.execute(select(Category))
    categories = result.scalars().all()
    total = 0
    for cat in categories:
        total += await scan_category(db, cat)
    return {"scanned_categories": len(categories), "total_files": total}

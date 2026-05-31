"""
文件夹扫描服务

遍历分类绑定的本地文件夹，自动发现视频文件并入库。
使用 ffprobe 提取视频时长等元数据。

扫描逻辑：
  1. 递归遍历文件夹
  2. 按扩展名过滤视频文件
  3. 按 original_filename 匹配已有记录（更新路径/大小/时长）
  4. 未匹配到的文件 → 新建视频记录
  5. 数据库中存在但磁盘已删除的文件 → 标记为 inactive（软删除）
"""
import os
import subprocess
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models import Category, Video
from config import VIDEO_EXTENSIONS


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
            file_size = os.path.getsize(full_path)
            scanned_files.add(f)

            # 尝试按原始文件名匹配已有视频记录
            result = await db.execute(
                select(Video).where(
                    Video.category_id == category.id,
                    Video.original_filename == f,
                )
            )
            existing = result.scalar_one_or_none()

            if existing:
                # 已存在 → 更新路径、大小、时长、扫描时间
                existing.file_path = rel_path
                existing.file_size = file_size
                existing.duration = get_video_duration(full_path)
                from datetime import datetime
                existing.last_scanned_at = datetime.utcnow()
            else:
                # 新文件 → 创建视频记录，标题默认使用文件名（不含扩展名）
                title = os.path.splitext(f)[0]
                duration = get_video_duration(full_path)
                video = Video(
                    category_id=category.id,
                    title=title,
                    original_filename=f,
                    file_path=rel_path,
                    file_size=file_size,
                    duration=duration,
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

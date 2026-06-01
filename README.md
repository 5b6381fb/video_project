# MyFlix — 个人视频库

一个轻量级的个人视频网站，Netflix 风格暗色 UI，本地文件夹扫描自动入库，浏览器直接播放。

## 功能

- 📁 **文件夹扫描** — 指定本地文件夹，自动发现视频文件并入库（支持子文件夹层级）
- 🎬 **HLS 流式播放** — 点击即播，GPU 加速实时切片，支持拖动进度条
- 🖼️ **自动封面** — 扫描时自动截取视频封面
- 🏠 **分类管理** — 多分类组织视频（电影、剧集、演唱会等）
- 🔍 **搜索过滤** — 按标题搜索、标签筛选、多种排序
- 🔐 **单用户登录** — JWT 身份认证，简单安全
- 🌙 **暗色主题** — Naive UI 暗色风格，护眼

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Vue 3 + Vite + Naive UI + hls.js |
| 后端 | Python FastAPI + SQLAlchemy |
| 数据库 | PostgreSQL（Docker） |
| 流媒体 | FFmpeg NVENC GPU 编码 + JIT HLS 切片 |
| 认证 | JWT + bcrypt |

## 快速开始

### 前提条件

- **Windows 系统**（脚本仅支持 Windows）
- **Python 3.10+**
- **Node.js 18+**
- **Docker Desktop**（用于运行 PostgreSQL）
- **FFmpeg**（安装到 PATH 中，需支持 NVENC）
- **NVIDIA GPU**（用于硬件解码/编码，可选但推荐）

### 第一步：启动数据库

```bash
docker run -d --name postgres -e POSTGRES_USER=myuser -e POSTGRES_PASSWORD=mypassword -e POSTGRES_DB=mydb -p 5432:5432 postgres:16
```

### 第二步：启动项目

**方式一：双击脚本（推荐）**

双击项目根目录的 `myflix.cmd`，输入 `1` 启动：

```
MyFlix - 个人视频库 启停管理

   1. 启动 (Start)
   2. 停止 (Stop)
   3. 重启 (Restart)
   0. 退出
```

脚本会自动完成：创建虚拟环境 → 安装依赖 → 启动后端 → 启动前端。

**方式二：手动启动**

```bash
# 终端 1 — 后端
cd backend
.venv\Scripts\activate.bat
python -m uvicorn main:app --reload --port 8000 --host 0.0.0.0

# 终端 2 — 前端
cd frontend
npm run dev
```

### 第三步：打开浏览器

访问 **http://localhost:5173**

默认账号：`admin` / `admin123`

## 使用指南

### 添加分类

1. 点击导航栏「分类管理」
2. 点击「添加分类」，填写名称和本地文件夹路径
3. 点击「扫描」按钮，自动发现该文件夹下的视频文件

### 播放视频

- 首页展示分类卡片，点击进入分类详情页
- 点击视频卡片即可播放（HLS 流式，GPU 加速）
- 支持拖动进度条、倍速播放

### 子文件夹

扫描时自动识别文件夹内的子目录结构，在页面中按层级分组展示：

```
分类: "电视剧"
├── Season 1  ← 子文件夹组
└── Season 2  ← 子文件夹组
```

## 配置

编辑 `backend/config.py`：

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `DATABASE_URL` | `postgresql+asyncpg://myuser:mypassword@localhost:5432/mydb` | 数据库连接 |
| `SECRET_KEY` | `change-me-in-production-use-a-random-string` | JWT 密钥 |
| `DEFAULT_USERNAME` | `admin` | 默认管理员账号 |
| `DEFAULT_PASSWORD` | `admin123` | 默认管理员密码 |
| `VIDEO_EXTENSIONS` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.flv` | 支持的文件类型 |

## API 文档

后端启动后访问 **http://localhost:8000/docs** 查看 Swagger API 文档。

## 截图

| 首页 | 分类详情 | 播放 |
|------|---------|------|
| 分类卡片网格 | 视频网格 + 子文件夹分组 | HLS 播放器 |

# 个人视频库网站 — 需求设计文档

## 1. 项目概述

构建一个轻量级个人视频库网站，本地文件夹存放视频文件，通过 Web 界面浏览、管理和播放。界面借鉴 Netflix 风格（深色主题、横向滚动分类、沉浸式播放体验），采用现代 SPA 架构。

## 2. 目标用户与场景

- **目标用户**：单人使用（个人视频收藏管理）
- **核心场景**：本地/远程访问个人视频库 → 按分类浏览 → 点击播放 → 沉浸观看
- **管理场景**：添加分类（绑定文件夹）→ 扫描入库 → 编辑元数据 → 整理收藏

## 3. 功能清单

### 3.1 用户认证
- 单用户登录（JWT Token）
- 可修改密码
- Token 过期自动跳转登录页
- 登录态持久化（localStorage）

### 3.2 分类管理
- 创建分类（绑定本地文件夹路径，验证路径是否存在且可读）
- 编辑分类名称、封面图、排序
- 删除分类（不删文件）
- 分类列表展示

### 3.3 视频扫描与入库
- 手动触发全库扫描
- 手动触发单个分类扫描
- 扫描逻辑：遍历文件夹 → 匹配已知文件（按 `original_filename`）→ 新增/更新 → 标记 `is_active=false` 的缺失文件
- 支持视频格式：mp4, mkv, avi, mov, webm, flv
- 自动获取文件大小

### 3.4 视频管理
- 按分类浏览视频列表（支持搜索、标签筛选、排序）
- 查看视频详情（标题、时长、大小、标签、播放次数等）
- 编辑视频元数据（标题、描述、标签、封面图）
- 软删除视频（隐藏，不删文件）

### 3.5 视频播放
- HTML5 视频播放器（支持 H.264 编码的 mp4 直接播放）
- HTTP Range 流式传输（206 Partial Content），支持拖动进度条
- 播放进度记录（下次继续观看）

### 3.6 首页仪表盘
- 统计概览（总视频数、总时长、总大小）
- 最近添加视频（主海报区，展示最新视频的大横幅）
- 按分类横向滚动展示（Netflix 风格行）

### 3.7 设置
- 修改登录密码
- 扫描目录配置

## 4. 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 前端框架 | Vue 3 (Composition API) | SPA |
| UI 框架 | Naive UI | 暗色主题、Tree Shaking |
| 构建工具 | Vite | 快速开发构建 |
| 路由 | Vue Router 4 | SPA 路由 |
| HTTP 客户端 | Axios | 请求拦截、Token 注入 |
| 后端框架 | FastAPI | 异步 Python 框架 |
| 数据库 | SQLite | 轻量级，零配置 |
| ORM | SQLAlchemy (async) | 异步数据库操作 |
| 认证 | python-jose (JWT) | 无状态 Token 认证 |
| 密码哈希 | passlib (bcrypt) | 安全存储密码 |
| 视频元数据 | ffmpeg-python / ffprobe | 获取视频时长等 |
| 前端视频播放 | video.js | 功能完善的 HTML5 播放器 |

> **数据库选型调整**：从 PostgreSQL 改为 SQLite。个人单用户场景下 SQLite 零配置、无需额外安装服务，更符合"轻量化"理念。若后续需迁移到 PostgreSQL，SQLAlchemy 只需改连接串即可。

## 5. 系统架构

```
┌──────────────────────────────────────────────────┐
│                 浏览器 (SPA)                       │
│         Vue 3 + Naive UI + video.js              │
└────────────────────┬─────────────────────────────┘
                     │ HTTP REST API (JSON)
┌────────────────────▼─────────────────────────────┐
│                 FastAPI 后端                       │
│  ┌──────────┐ ┌──────────┐ ┌──────────────────┐  │
│  │  用户认证  │ │  视频索引  │ │  文件夹/文件扫描   │  │
│  │  (JWT)   │ │  (CRUD)  │ │                  │  │
│  └──────────┘ └──────────┘ └──────────────────┘  │
│  ┌──────────────────────────────────────────────┐ │
│  │        静态文件服务 (视频流 + 封面图)           │ │
│  └──────────────────────────────────────────────┘ │
└────┬────────────────────────────┬────────────────┘
     │                            │
┌────▼──────┐              ┌─────▼──────┐
│   SQLite   │              │  本地文件系统  │
│  (元数据)   │              │  (视频文件)   │
└───────────┘              └────────────┘
```

## 6. 数据模型

```sql
-- 用户表
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(256) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 分类表（每个分类对应一个本地文件夹）
CREATE TABLE categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL,
    folder_path VARCHAR(500) UNIQUE NOT NULL,
    cover_image VARCHAR(500),
    sort_order INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 视频表
CREATE TABLE videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL,
    original_filename VARCHAR(500) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_size BIGINT DEFAULT 0,
    duration REAL DEFAULT 0,
    cover_image VARCHAR(500),
    description TEXT DEFAULT '',
    tags VARCHAR(500) DEFAULT '',
    play_count INTEGER DEFAULT 0,
    play_progress REAL DEFAULT 0,      -- 播放进度（秒）
    is_active BOOLEAN DEFAULT 1,
    last_scanned_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_videos_category ON videos(category_id);
CREATE INDEX idx_videos_active ON videos(is_active);
CREATE INDEX idx_videos_title ON videos(title);
```

## 7. API 设计

### 认证

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/login` | 登录，返回 access_token |
| GET | `/api/auth/check` | 验证 token 有效性 |
| PUT | `/api/auth/password` | 修改密码（需旧密码验证） |

### 分类

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/categories` | 分类列表 |
| POST | `/api/categories` | 新增分类 |
| PUT | `/api/categories/{id}` | 编辑分类 |
| DELETE | `/api/categories/{id}` | 删除分类 |
| POST | `/api/categories/scan` | 全库扫描 |
| POST | `/api/categories/{id}/scan` | 单分类扫描 |

### 视频

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/videos` | 视频列表（支持 category_id, search, tags, sort_by, page, page_size） |
| GET | `/api/videos/{id}` | 视频详情 |
| PUT | `/api/videos/{id}` | 更新视频元数据 |
| DELETE | `/api/videos/{id}` | 软删除视频 |

### 流媒体与文件

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/stream/{video_id}` | 视频流（Range 支持） |
| GET | `/api/cover/{video_id}` | 视频封面图 |
| POST | `/api/videos/{id}/cover` | 上传封面图 |
| GET | `/api/cover/category/{category_id}` | 分类封面图 |

### 统计

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/stats` | 总视频数、总时长、总大小、分类统计 |

### 通用设计

- 除 `/api/auth/login` 外，所有接口需 JWT 认证（Header: `Authorization: Bearer <token>`）
- 视频流接口使用 HTTP Range 请求（206 Partial Content）
- 统一错误响应格式：`{"detail": "错误信息"}`
- 分页响应格式：`{"items": [...], "total": N, "page": N, "page_size": N}`

## 8. 前端路由

| 路径 | 页面 | 说明 |
|------|------|------|
| `/login` | 登录页 | 不需要认证 |
| `/` | 首页 | 仪表盘，分类横向滚动 + 最近添加 |
| `/category/{id}` | 分类视频列表 | 网格展示 |
| `/video/{id}` | 视频播放页 | 全宽播放器 + 视频信息 |
| `/video/{id}/edit` | 视频编辑 | 编辑元数据 |
| `/categories/manage` | 分类管理 | 增删改分类 |
| `/settings` | 设置 | 改密码 |

## 9. 界面设计方向

- **UI 框架**：Naive UI（暗色主题）
- **配色**：深黑背景 (#141414) + 红色强调 + 白色文字
- **布局**：
  - 首页：顶部固定导航 + 主海报横幅 + 分类横向滚动行（Netflix 风格）
  - 分类页：响应式网格布局
  - 播放页：顶部视频播放器 + 下方元数据信息
- **导航**：顶部固定导航栏 + 侧边栏（可选折叠）
- **播放器**：video.js 定制 Naive UI 风格皮肤

## 10. 项目结构

```
video_project/
├── backend/
│   ├── main.py                 # FastAPI 入口
│   ├── config.py               # 配置（JWT密钥、扫描路径等）
│   ├── database.py             # 数据库连接
│   ├── models.py               # SQLAlchemy 模型
│   ├── schemas.py              # Pydantic 模型
│   ├── auth.py                 # JWT 认证逻辑
│   ├── routers/
│   │   ├── auth.py             # 认证路由
│   │   ├── categories.py       # 分类路由
│   │   ├── videos.py           # 视频路由
│   │   ├── stream.py           # 流媒体路由
│   │   └── stats.py            # 统计路由
│   ├── services/
│   │   ├── scanner.py          # 文件夹扫描服务
│   │   └── media.py            # 媒体元数据提取（ffprobe）
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── vite.config.js
│   ├── package.json
│   ├── src/
│   │   ├── main.js
│   │   ├── App.vue
│   │   ├── router/
│   │   │   └── index.js
│   │   ├── api/
│   │   │   └── index.js        # Axios 封装 + API 方法
│   │   ├── stores/
│   │   │   ├── auth.js         # 认证状态 (Pinia)
│   │   │   └── app.js          # 全局状态
│   │   ├── views/
│   │   │   ├── LoginView.vue
│   │   │   ├── HomeView.vue
│   │   │   ├── CategoryView.vue
│   │   │   ├── VideoPlayView.vue
│   │   │   ├── VideoEditView.vue
│   │   │   ├── CategoryManageView.vue
│   │   │   └── SettingsView.vue
│   │   ├── components/
│   │   │   ├── AppHeader.vue
│   │   │   ├── VideoCard.vue
│   │   │   ├── CategoryRow.vue
│   │   │   ├── HeroBanner.vue
│   │   │   └── VideoPlayer.vue
│   │   └── assets/
│   └── public/
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-05-30-personal-video-library-design.md
└── .claude/
```

## 11. 非功能需求

- **性能**：视频流延迟 < 500ms，API 响应 < 200ms（单用户场景）
- **安全**：JWT Token 24小时过期，密码 bcrypt 哈希，SQL 注入防护（ORM）
- **可维护性**：前后端分离，清晰的目录结构，API 文档自动生成（Swagger）
- **兼容性**：支持 Chrome/Firefox/Edge 最新版本，mp4 H.264 编码确保浏览器直接播放

## 12. 不做的（范围边界）

- ❌ 多用户 / 权限系统
- ❌ 视频转码（仅支持浏览器原生可播放格式）
- ❌ 自动扫描（手动触发，不做文件监控）
- ❌ 字幕管理
- ❌ 评论系统
- ❌ 自动截取视频封面
- ❌ 移动端 App
- ❌ 视频上传（直接放文件到文件夹）

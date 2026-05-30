# Task Plan: 为所有代码添加中文注释

## Goal
为 MyFlix 个人视频库项目的所有源代码文件（Python 后端 + Vue/JS 前端）添加完整的中文注释，确保代码可读性。

## Current Phase
Phase 1

## Phases

### Phase 1: 后端 Python 文件注释
- [ ] backend/config.py
- [ ] backend/database.py
- [ ] backend/models.py
- [ ] backend/auth.py
- [ ] backend/schemas.py
- [ ] backend/main.py
- [ ] backend/routers/auth.py
- [ ] backend/routers/categories.py
- [ ] backend/routers/videos.py
- [ ] backend/routers/stream.py
- [ ] backend/routers/stats.py
- [ ] backend/routers/hls.py
- [ ] backend/services/scanner.py
- [ ] backend/services/media.py
- **Status:** in_progress

### Phase 2: 前端 Vue/JS 文件注释
- [ ] frontend/src/main.js
- [ ] frontend/src/App.vue
- [ ] frontend/src/router/index.js
- [ ] frontend/src/api/index.js
- [ ] frontend/src/stores/auth.js
- [ ] frontend/src/stores/app.js
- [ ] frontend/src/components/AppHeader.vue
- [ ] frontend/src/components/VideoCard.vue
- [ ] frontend/src/components/CategoryRow.vue
- [ ] frontend/src/components/HeroBanner.vue
- [ ] frontend/src/views/LoginView.vue
- [ ] frontend/src/views/HomeView.vue
- [ ] frontend/src/views/CategoryView.vue
- [ ] frontend/src/views/CategoryManageView.vue
- [ ] frontend/src/views/VideoPlayView.vue
- [ ] frontend/src/views/VideoEditView.vue
- [ ] frontend/src/views/SettingsView.vue
- **Status:** pending

### Phase 3: 提交
- [ ] git commit 所有修改
- **Status:** pending

## Notes
- 注释风格：函数/类用 docstring，关键逻辑用行内注释
- 保持代码原样，只添加注释

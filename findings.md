# Findings & Decisions

## Requirements
- 所有 Python 后端文件添加中文 docstring 和行内注释
- 所有 Vue/JS 前端文件添加中文注释
- 保持代码逻辑不变

## Technical Decisions
| Decision | Rationale |
|----------|-----------|
| Python 用三重引号 docstring | 标准 Python 文档约定 |
| Vue SFC 用 HTML 注释 + JS 行注释 | 适配 .vue 单文件组件格式 |
| 逐个文件手工添加 | 确保注释质量，与代码上下文匹配 |

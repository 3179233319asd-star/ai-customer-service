# AI 智能客服系统

基于 RAG（检索增强生成）架构的企业级 AI 智能客服系统，前后端分离，支持多知识库路由、意图识别、流式对话、管理后台。

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | Vue 3 + TypeScript + Vite + Pinia |
| 后端 | Python FastAPI + SQLAlchemy 2.0 (async) |
| 数据库 | MySQL 8.0 |
| LLM | OpenAI-compatible API（DeepSeek / 通义千问 / Ollama） |
| Embedding | bge-m3（火山引擎 ARK / OpenAI-compatible） |
| 向量库 | Chroma（本地文件模式） |
| 流式输出 | SSE（Server-Sent Events） |

## 快速开始

### 1. 环境要求

- Python 3.12+
- Node.js 20+
- MySQL 8.0+

### 2. 配置

```bash
cp .env.example .env
# 编辑 .env，填入 LLM_API_KEY、Embedding API Key、MySQL 连接信息等
```

### 3. 启动后端

```bash
cd backend
pip install -r requirements.txt
python database/init/seed.py    # 初始化数据库 + 示例知识库数据
python -m uvicorn app.main:app --reload --port 8000
```

### 4. 启动前端

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 `http://localhost:5173` 即可使用。

详细步骤见 [运行指南.md](./运行指南.md)。

## 项目结构

```
├── backend/                # FastAPI 后端
│   ├── app/
│   │   ├── ai/             # RAG 核心链路（解析/切分/Embedding/检索/LLM/意图识别）
│   │   ├── api/v1/         # RESTful API + SSE 流式端点
│   │   ├── models/         # SQLAlchemy 数据模型
│   │   ├── schemas/        # Pydantic 请求/响应模型
│   │   ├── services/       # 业务逻辑层
│   │   └── core/           # 配置/安全/中间件
│   ├── database/init/      # 建表 SQL + 种子数据
│   └── tests/              # 后端测试
├── frontend/               # Vue 3 前端
│   └── src/
│       ├── views/          # 页面（聊天工作台/知识库管理/管理后台/登录注册）
│       ├── components/     # 组件（聊天/管理后台/通用 UI）
│       ├── stores/         # Pinia 状态管理
│       ├── api/            # API 调用 + SSE 客户端
│       └── types/          # TypeScript 类型定义
├── docs/                   # 文档
│   ├── API_DOCUMENTATION.md
│   ├── DATABASE_DESIGN.md
│   ├── AI_ARCHITECTURE.md
│   ├── BUSINESS_FLOW.md
│   └── RAG_FLOW.md
├── .env.example            # 环境变量模板
└── 运行指南.md
```

## 核心功能

- **RAG 智能问答**：文档上传 → 自动向量化 → 语义检索 → LLM 流式生成，引用知识来源
- **多轮对话**：携带最近 N 轮历史，上下文连续
- **意图识别**：自动分类用户问题（产品咨询/售后/闲聊/投诉）
- **多知识库路由**：自动判断问题归属，路由到最相关知识库
- **管理后台**：全量会话记录、反馈统计、日均问答量折线图
- **反馈系统**：点赞/踩 + 文字反馈

## 文档

- [运行指南](./运行指南.md) — 零基础从安装到运行
- [项目说明](./项目说明.md) — 技术选型、架构设计、AI 工程问题思考
- [API 文档](./docs/API_DOCUMENTATION.md) — 完整接口 + SSE 流式格式
- [数据库设计](./docs/DATABASE_DESIGN.md) — ER 图 + 表结构
- [AI 架构设计](./docs/AI_ARCHITECTURE.md) — RAG 流程 + Prompt 设计 + 检索策略
- [业务流程说明](./docs/BUSINESS_FLOW.md) — 问答完整链路

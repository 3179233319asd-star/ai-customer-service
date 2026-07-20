# 部署指南

## 部署环境规划

- 本地开发环境。
- Docker Compose 开发环境。
- 生产环境部署：使用外部 MySQL、持久化 Chroma 存储、托管密钥。

运行时配置必须通过环境变量注入。

## 后端运行

安装依赖：

```bash
python -m pip install -r backend/requirements.txt
```

启动 API 服务：

```bash
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

本地开发模式（热重载）：

```bash
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000 --reload
```

## 必要的后端配置

核心配置从环境变量或 `.env` 文件加载：

- `APP_NAME`
- `APP_ENV`
- `APP_DEBUG`
- `API_V1_PREFIX`
- `CORS_ORIGINS`
- `JWT_SECRET_KEY`
- `JWT_ALGORITHM`
- `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`
- `PASSWORD_HASH_SCHEME`
- `MYSQL_HOST`
- `MYSQL_PORT`
- `MYSQL_DATABASE`
- `MYSQL_USER`
- `MYSQL_PASSWORD`
- `DATABASE_URL`（覆盖以上 MySQL 组件配置）

LLM 和 Embedding 配置：

- `LLM_PROVIDER`
- `LLM_MODEL`
- `LLM_API_BASE`
- `LLM_API_KEY`
- `LLM_TIMEOUT_SECONDS`
- `LLM_MAX_TOKENS`
- `LLM_TEMPERATURE`
- `EMBEDDING_PROVIDER`
- `EMBEDDING_MODEL`
- `EMBEDDING_API_BASE`
- `EMBEDDING_API_KEY`
- `EMBEDDING_BATCH_SIZE`
- `EMBEDDING_TIMEOUT_SECONDS`

向量库配置：

- `VECTOR_STORE_PROVIDER`
- `CHROMA_HOST`
- `CHROMA_PORT`
- `CHROMA_PERSIST_DIRECTORY`
- `CHROMA_COLLECTION_NAME`

RAG 参数：

- `RAG_TOP_K`
- `RAG_SIMILARITY_THRESHOLD`
- `RAG_MAX_CONTEXT_TOKENS`
- `RAG_HISTORY_TURNS`
- `RAG_CHUNK_SIZE`
- `RAG_CHUNK_OVERLAP`
- `RAG_ROUTE_TOP_K`
- `RAG_ROUTE_THRESHOLD`

用量限制：

- `MAX_QUESTION_LENGTH`
- `DAILY_QUESTION_LIMIT`
- `SSE_HEARTBEAT_SECONDS`
- `SSE_STREAM_TIMEOUT_SECONDS`
- `UPLOAD_DIRECTORY`
- `MAX_UPLOAD_SIZE_MB`
- `ALLOWED_UPLOAD_EXTENSIONS`

日志配置：

- `LOG_LEVEL`
- `LOG_JSON`

生产环境部署必须替换 `.env.example` 中的占位密钥，尤其是 `JWT_SECRET_KEY`、数据库凭据、LLM 密钥和 Embedding 密钥。

## 健康检查

使用 `GET /api/v1/health` 进行负载均衡器和部署检查。当 API 进程存活但 MySQL 不可用时，该端点返回 `degraded`。

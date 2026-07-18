# 2026-07-17 Daily Summary

## 今天完成的部分

### 后端核心能力

- 完成并验证了认证与用户模块：注册、登录、JWT 鉴权、当前用户、登出确认、每日用量查询。
- 完成会话模块：创建会话、会话列表、会话详情、用户消息写入、用户隔离。
- 完成知识库主链路：txt/md/pdf 上传、文件校验、重复内容检测、存储、解析、切分、Embedding、Chroma 写入、状态流转。
- 补齐知识库管理能力：列表、详情、状态查询、管理员删除文档、软删除 chunk、清理向量、删除后排除检索。
- 完成手写 RAG 基础链路：问题 Embedding、向量检索、相似度阈值、MySQL 二次校验、citation-ready chunk 返回。
- 完成 Prompt Builder：System Prompt、Business Prompt、Retrieved Context、Conversation History、User Input 分段构建，支持空检索兜底和上下文截断提示。
- 完成 LLM 编排：OpenAI-compatible 非流式与流式客户端、deterministic 测试客户端。
- 完成聊天模块：非流式 RAG 问答持久化、SSE 流式问答、回答引用、token usage、finish reason、retrieval snapshot 持久化。
- 完成反馈模块：用户可对自己的 assistant message 提交反馈，也可针对具体 citation 反馈。
- 完成管理员后端 API：全量会话审计、反馈统计、每日用量统计。
- 补齐题目硬性规则：聊天问题默认最多 500 字，非流式和流式入口都返回统一 `422 VALIDATION_ERROR`。

### 工程与文档

- 新增/更新 Docker 相关文件：`docker-compose.yml`、后端 Dockerfile、前端 nginx/Dockerfile 骨架。
- 更新 README、Backend README、API 文档、后端架构文档、业务流程文档。
- 修复 `项目说明.md` 和 `运行指南.md` 的乱码与过期内容。
- 全量后端测试通过：`99 passed, 5 warnings`。warnings 为现有 Starlette/FastAPI 弃用提示。
- 前端 Chat Workbench 已在后续提交中完成：登录、路由守卫、typed REST/SSE client、POST SSE 流式问答、停止/重试、引用面板、反馈控件和 Playwright E2E mock 后端流程。

## 还没完成的部分

- Docker Compose 还没有做完整端到端验证，需要在装有 Docker 的环境里验证 MySQL + Chroma + Backend + Frontend 启动和基本业务流。
- 缺少示例知识库初始化脚本和 2-3 篇可直接导入的测试文档。
- 数据库迁移体系还没建立，目前主要依赖初始化 SQL，缺少 Alembic 或等价迁移流程。
- 真实模型/向量库联调还没记录：MySQL + Chroma + Embedding 服务 + LLM 服务的完整冒烟测试仍待做。
- 加分项仍未完成：意图识别、追问建议、多知识库路由、混合检索、重排、规则优先级/分层摘要。

## 需要优化的地方

- `daily_usage` 里已有 `upload_count`、`embedding_tokens` 等字段，但上传流程的统计还不完整，需要补齐。
- SSE heartbeat 目前偏事件计数触发，后续可改成更严格的按时间间隔发送。
- 错误处理可继续细化：模型限流、超时、断连、Chroma 异常、上传失败等已经有基础映射，但生产环境还需要更完整日志和可观测性。
- Docker 状态还需要在真实 Docker 环境里做一次端到端冒烟验证。

## 接下来建议优先级

1. 先完成剩余后端/Admin/Docker/root 文档改动的提交边界。
2. 再补示例知识库和初始化脚本，让系统启动后可直接测试 RAG。
3. 然后做 Docker Compose 端到端冒烟测试，并把运行指南同步到真实可跑状态。
4. 视时间补强管理端前端能力：知识库上传、列表、状态、详情和管理员删除。

## 当前验证记录

```bash
cd backend
pytest -q
```

结果：

```text
99 passed, 5 warnings
```

## 明天接手提醒

- 当前工作区有较多未提交改动，其中一部分是今天先前完成的后端功能与 Docker 文件，不要误删。
- 前端已经有 Chat Workbench 主闭环；继续开发时优先补知识库和管理员视图，不要绕过后端直接调用 LLM。
- 前端界面已覆盖流式逐字输出、引用来源、历史会话和反馈；知识库状态与管理端视图仍可继续增强。

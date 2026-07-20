# 后端架构

## 分层结构

后端遵循 Clean Architecture 边界：

- `app/api/`：FastAPI 路由处理器。路由验证 HTTP 输入、调用服务，并返回 `ApiResponse`。
- `app/schemas/`：Pydantic 请求与响应契约。
- `app/services/`：业务用例和事务编排。
- `app/repositories/`：SQLAlchemy 查询边界。
- `app/models/`：SQLAlchemy ORM 表映射。
- `app/core/`：配置、安全辅助工具、中间件、日志和异常映射。
- `app/db/`：异步引擎、会话工厂以及数据库健康检查辅助工具。

API 模块必须保持轻量。密码验证、重复用户检查、令牌创建、当前用户解析以及使用量查询位于 `UserService` 中。会话归属检查、会话分页、消息持久化以及事务编排位于 `SessionService` 中。非流式和流式 RAG 聊天轮次持久化、每日配额检查、意图存储以及使用量递增位于 `ChatService` 中。知识上传验证、重复内容检查、知识库路由、本地文件存储、解析器执行、分块生成、嵌入、向量索引、状态转换以及事务编排位于 `KnowledgeService` 中。知识库 CRUD、默认知识库自动创建以及文档数量修复位于 `KnowledgeBaseService` 中。助手消息反馈验证和持久化位于 `FeedbackService` 中。

## 已实现的用户模块流程

注册：

1. `POST /api/v1/auth/register` 验证邮箱、密码和可选的显示名称。
2. `UserService.register_user` 规范化邮箱，通过 `UserRepository` 检查重复，对密码进行哈希处理，创建用户，提交事务，并签发 JWT。
3. API 返回令牌元数据和公开的 `UserProfile`。

登录：

1. `POST /api/v1/auth/login` 验证凭据。
2. `UserService.authenticate_user` 加载用户，验证密码哈希，强制要求账户处于激活状态，更新 `last_login_at`，提交事务，并签发 JWT。

受保护的个人资料和使用量：

1. `AuthenticationMiddleware` 验证 bearer 令牌，并将声明存储在 `request.state.token_claims` 中。
2. `get_current_user` 将 `sub` 解析为活跃的数据库用户。
3. 个人资料和每日使用量接口返回公开的用户数据以及每日计数器。

登出：

当前系统使用无状态访问令牌，且没有令牌吊销表。`POST /api/v1/auth/logout` 确认登出并指示客户端丢弃令牌。

## 已实现的会话模块流程

会话创建：

1. `POST /api/v1/sessions` 验证可选的标题和渠道。
2. `get_current_user` 将 JWT 主题解析为活跃用户。
3. `SessionService.create_session` 通过 `SessionRepository` 创建一条 `sessions` 记录并提交事务。

会话列表：

1. `GET /api/v1/sessions` 验证 `limit` 和 `offset`。
2. `SessionService.list_sessions` 仅加载属于当前用户的未删除会话，按 `COALESCE(last_message_at, created_at)` 降序和 id 降序排列。
3. `MessageRepository.count_by_sessions` 返回每个会话的消息数量，用于响应摘要。

会话详情与消息写入：

1. `GET /api/v1/sessions/{session_uuid}` 仅在会话属于当前用户时加载会话；跨用户访问返回 `SESSION_NOT_FOUND`。
2. `POST /api/v1/sessions/{session_uuid}/messages` 仅接受 `role=user` 且内容非空的消息。
3. `SessionService.append_user_message` 对消息内容进行哈希处理，创建 `messages` 记录，更新 `sessions.last_message_at`，并一次性提交。

直接的会话消息接口刻意停留在用户消息持久化阶段。助手消息创建、引用以及 SSE 流式传输由 chat/RAG 模块处理。

## 已实现的知识库流程

文档上传：

1. `POST /api/v1/knowledge/documents` 接受 multipart 表单数据，包含必填的 `file` 字段和可选的 `knowledge_base_uuid` 表单字段。
2. `get_current_user` 将 JWT 主题解析为活跃用户。
3. `KnowledgeService.upload_document` 验证文件名、扩展名、非空内容以及配置的大小限制。
4. 当提供 `knowledge_base_uuid` 时，服务解析该知识库；否则，使用用户的默认知识库（如需则自动创建）。
5. 服务计算 SHA-256 内容哈希，并通过 `KnowledgeDocumentRepository.get_active_duplicate_for_user` 检查重复，确保重复检测按用户隔离。
6. 服务使用生成的唯一文件名将原始字节存储在 `UPLOAD_DIRECTORY` 下。
7. 创建一条 `knowledge_documents` 记录，状态转为 `parsing`。
8. `DocumentParser` 从 txt、md 或 pdf 输入中提取文本。PDF 提取使用 `pypdf`；解析失败变为 `KNOWLEDGE_PARSE_FAILED`。
9. `TextChunker` 创建确定性的重叠分块，并将 markdown 标题文本保留为 `section_title` 元数据。
10. `KnowledgeChunkRepository.create_many` 写入 `knowledge_chunks` 记录，包含内容哈希和临时向量引用。
11. 文档标记为 `parsed`，同时记录 `chunk_count`、`parser_version`、解析器元数据和 `processed_at`。
12. 文档转为 `embedding` 状态，分块文本批量嵌入，向量存储将分块插入或更新到知识库的 Chroma 集合中。
13. `KnowledgeChunkRepository.update_vector_ids` 将临时向量 id 替换为稳定的 `knowledge:<document_uuid>:<chunk_uuid>` 引用。
14. 文档标记为 `ready`，知识库的 `document_count` 递增，然后提交事务。

嵌入和向量存储仍然是明确的 AI 边界：`app.ai.embeddings` 负责嵌入提供商，`app.ai.vector_store` 负责 Chroma/内存向量存储适配器。检索、提示构建和回答编排在 `app.ai.retrieval`、`app.ai.prompts` 和 `app.services.rag_answer_service` 中处理。非流式与流式聊天轮次的助手消息持久化由 `ChatService` 处理。

## 已实现的检索基础

内部检索：

1. `KnowledgeRetriever.retrieve` 接受当前用户、问题、可选的 `top_k` 和可选的 `similarity_threshold`。
2. 检索器通过 `EmbeddingClient` 对规范化后的问题进行嵌入。
3. 配置的 `VectorStore` 返回按相似度排序的向量候选项。
4. 检索器应用相似度阈值，并请求 `KnowledgeChunkRepository.list_ready_with_documents_by_vector_ids_for_user` 在 MySQL 中重新验证归属、文档就绪状态和软删除状态。
5. 检索器返回排名的 `RetrievalItem` 值，包含分块文本、分数、令牌数以及引用元数据。
6. `RetrievalSnapshot` 捕获查询、top-k、阈值、候选项数量、返回数量、嵌入模型和向量集合，用于后续 `messages.retrieval_snapshot` 持久化。

此基础被非流式和流式聊天接口所使用。助手消息写入仍由 `ChatService` 负责。

## 已实现的非流式聊天流程

聊天轮次：

1. `POST /api/v1/sessions/{session_uuid}/chat` 验证客户内容非空，并强制应用配置的 `MAX_QUESTION_LENGTH` 限制。
2. `ChatService.create_chat_turn` 加载属于当前用户的未删除会话；对于不存在的会话或跨用户访问返回 `SESSION_NOT_FOUND`。
3. 服务将当天的 `daily_usage.message_count` 与 `DAILY_QUESTION_LIMIT` 进行对比检查。
4. 服务在插入当前问题之前加载近期历史记录，然后使用 SHA-256 内容哈希写入用户消息。
5. `RagAnswerService.generate_answer` 分类意图，检索用户范围内的知识分块（闲聊时跳过检索），构建结构化提示，并调用配置的 LLM 客户端。
6. 服务写入助手消息，包含模型名称、令牌使用量、完成原因、引用、检索快照以及元数据中的 `intent`。
7. 服务通过 LLM 生成后续建议，存储在 `metadata` 中，更新 `sessions.last_message_at`，递增每日使用量计数器，并一次性提交。

如果检索、嵌入、向量存储、LLM 补全或持久化失败，服务将回滚事务，确保会话不会保留未收到回复的用户消息。LLM 失败在回滚后计入 `daily_usage.llm_error_count`。

## 已实现的 SSE 流式聊天流程

流式聊天轮次：

1. `POST /api/v1/sessions/{session_uuid}/chat/stream` 验证客户内容非空，强制应用配置的 `MAX_QUESTION_LENGTH` 限制，并返回 `text/event-stream`。
2. API 路由保持轻量：委托给 `ChatService.stream_chat_turn`，并将服务事件编码为 SSE 帧。
3. `ChatService` 验证会话归属，检查每日配额，加载近期历史记录，写入用户消息，并启动 `RagAnswerService.stream_answer`。
4. `RagAnswerService` 分类意图，执行检索（闲聊时跳过），构建与非流式回答相同的结构化提示，发射包含 intent/citations 的元数据，通过 `LLMClient.stream` 流式传输 LLM 增量，生成建议，并返回最终使用量元数据。
5. `ChatService` 聚合增量，将意图持久化到用户消息上，写入包含引用和检索快照的助手消息，更新 `sessions.last_message_at`，一次性提交，然后发射 `done`。

SSE 协议发射 `metadata`、`delta`、`heartbeat`、`done` 和 `error` 事件。超时、客户端断开、取消、检索失败、LLM 流式传输失败以及数据库失败会在服务报告失败之前回滚事务。成功的流式传输在发射 `done` 之前递增每日使用量计数器。

## 已实现的反馈流程

反馈：

1. `POST /api/v1/messages/{message_uuid}/feedback` 验证评分、类别、可选评论以及可选的 `citation_id`。
2. `FeedbackService.create_feedback` 仅在其会话属于当前用户时加载目标消息。
3. 仅接受对助手消息的反馈。
4. 当提供 `citation_id` 时，服务将 `messages.citations` 中的匹配项复制到 `feedback.citation_snapshot` 中。
5. 服务拒绝同一用户、同一助手消息、同一反馈目标的重复反馈。
6. 反馈记录通过 `FeedbackRepository` 提交。

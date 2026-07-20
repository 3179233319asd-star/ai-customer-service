# Database Design

本文档定义 AI 智能客服系统首个生产级 MySQL 数据库模式。

SQL 源文件：`backend/database/init/001_schema.sql`

## 设计原则

- 使用 MySQL 8.0+、InnoDB、`utf8mb4_unicode_ci` 和外键约束。
- 关系型数据保持 3NF 规范化；仅在数据结构因事件而异时才使用 JSON 存储灵活的业务元数据。
- 使用 `BIGINT UNSIGNED` 主键以实现高效 join，使用 `uuid CHAR(36)` 作为对外 API 标识符。
- 保留对话、反馈、用量和系统日志的审计历史。
- 在 MySQL 中存储向量数据库引用，而非向量嵌入本身。
- 通过文档和分块内容哈希支持增量式知识接入。

## ER 图

```mermaid
erDiagram
    users ||--o{ sessions : owns
    users ||--o{ messages : writes
    users ||--o{ knowledge_bases : owns
    users ||--o{ knowledge_documents : uploads
    users ||--o{ feedback : submits
    users ||--o{ daily_usage : consumes
    users ||--o{ system_logs : triggers

    knowledge_bases ||--o{ knowledge_documents : contains
    sessions ||--o{ messages : contains
    messages ||--o{ messages : parent_of
    messages ||--o{ feedback : receives
    knowledge_documents ||--o{ knowledge_chunks : contains
    knowledge_chunks ||--o{ feedback : cited_by

    users {
        BIGINT id PK
        CHAR uuid UK
        VARCHAR email UK
        VARCHAR password_hash
        VARCHAR full_name
        ENUM role
        ENUM status
        DATETIME last_login_at
        DATETIME password_updated_at
        DATETIME created_at
        DATETIME updated_at
        DATETIME deleted_at
    }

    knowledge_bases {
        BIGINT id PK
        CHAR uuid UK
        BIGINT user_id FK
        VARCHAR name
        TEXT description
        VARCHAR collection_name UK
        INT document_count
        DATETIME created_at
        DATETIME updated_at
        DATETIME deleted_at
    }

    sessions {
        BIGINT id PK
        CHAR uuid UK
        BIGINT user_id FK
        VARCHAR title
        ENUM channel
        ENUM status
        DATETIME last_message_at
        JSON metadata
        DATETIME created_at
        DATETIME updated_at
        DATETIME closed_at
        DATETIME deleted_at
    }

    messages {
        BIGINT id PK
        CHAR uuid UK
        BIGINT session_id FK
        BIGINT user_id FK
        BIGINT parent_message_id FK
        ENUM role
        LONGTEXT content
        CHAR content_hash
        VARCHAR model_name
        INT prompt_tokens
        INT completion_tokens
        INT latency_ms
        VARCHAR finish_reason
        JSON citations
        JSON retrieval_snapshot
        JSON metadata
        DATETIME created_at
    }

    knowledge_documents {
        BIGINT id PK
        CHAR uuid UK
        BIGINT knowledge_base_id FK
        BIGINT uploaded_by FK
        VARCHAR original_filename
        VARCHAR stored_filename
        ENUM file_type
        VARCHAR mime_type
        VARCHAR storage_path
        BIGINT file_size_bytes
        CHAR content_hash
        ENUM status
        INT chunk_count
        VARCHAR parser_version
        VARCHAR error_message
        JSON metadata
        DATETIME created_at
        DATETIME updated_at
        DATETIME processed_at
        DATETIME deleted_at
    }

    knowledge_chunks {
        BIGINT id PK
        CHAR uuid UK
        BIGINT document_id FK
        INT chunk_index
        TEXT content
        CHAR content_hash
        INT token_count
        VARCHAR embedding_model
        VARCHAR vector_collection
        VARCHAR vector_id
        INT page_number
        VARCHAR section_title
        JSON metadata
        DATETIME created_at
        DATETIME updated_at
        DATETIME deleted_at
    }

    feedback {
        BIGINT id PK
        CHAR uuid UK
        BIGINT user_id FK
        BIGINT message_id FK
        BIGINT chunk_id FK
        TINYINT rating
        ENUM category
        TEXT comment
        JSON citation_snapshot
        BIGINT chunk_unique_key
        DATETIME created_at
    }

    daily_usage {
        BIGINT id PK
        CHAR uuid UK
        BIGINT user_id FK
        DATE usage_date
        INT message_count
        INT assistant_message_count
        INT upload_count
        INT retrieval_count
        BIGINT prompt_tokens
        BIGINT completion_tokens
        BIGINT embedding_tokens
        INT llm_request_count
        INT llm_error_count
        DATETIME created_at
        DATETIME updated_at
    }

    system_logs {
        BIGINT id PK
        CHAR uuid UK
        VARCHAR trace_id
        VARCHAR request_id
        BIGINT user_id FK
        ENUM level
        VARCHAR event_type
        VARCHAR source
        VARCHAR message
        VARCHAR error_code
        JSON payload
        DATETIME created_at
    }
```

## 表说明

### users

存储已认证用户、密码哈希、角色和账户状态。

关键字段：

- `email`：唯一登录标识符。
- `password_hash`：仅存储哈希后的密码；绝不存储明文密码。
- `role`：`customer`（客户）、`agent`（客服）或 `admin`（管理员）。
- `status`：支持账户锁定、禁用和软删除。
- `password_updated_at`：记录上次密码修改时间。

实现说明：

- ORM 映射：`backend/app/models/user.py`。
- 密码通过 SHA-256 预哈希后再进行 bcrypt 哈希存储，前缀为 `bcrypt_sha256$`。
- 注册和登录仅通过 `UserRepository` 和 `UserService` 访问此表。

索引：

- `uq_users_uuid`
- `uq_users_email`
- `idx_users_role_status`
- `idx_users_created_at`

### knowledge_bases

存储用户创建的知识库，每个知识库映射到一个独立的 Chroma 集合以实现向量隔离。

关键字段：

- `user_id`：知识库的所有者。
- `name`：人类可读的显示名称。
- `description`：可选的长描述文本。
- `collection_name`：Chroma 集合名称；每个用户唯一。
- `document_count`：为提高运维效率而冗余存储的计数器。

实现说明：

- ORM 映射：`backend/app/models/knowledge_base.py`。
- 仓库边界：`backend/app/repositories/knowledge_base_repository.py`。
- 每个用户首次使用时自动分配一个默认知识库（名称："默认知识库"，集合名："default"）。
- 默认知识库不可删除。
- 文档删除时递减 `document_count`；修复端点可重新同步计数。

索引：

- `uq_kb_uuid`
- `uq_kb_user_collection`
- `idx_kb_user`
- `idx_kb_created`

外键：

- `knowledge_bases.user_id -> users.id`

### sessions

存储客服对话会话。

关键字段：

- `user_id`：会话所有者。
- `channel`：入口渠道，如 web、API、admin 或集成。
- `status`：active（活跃）、closed（已关闭）或 archived（已归档）。
- `last_message_at`：支持对话列表快速排序。
- `metadata`：可选的客户端、浏览器或集成相关属性。
- `closed_at`：会话关闭时间戳。
- `deleted_at`：软删除时间戳；已删除的会话在 API 响应中不可见。

索引：

- `uq_sessions_uuid`
- `idx_sessions_user_status_last_message`
- `idx_sessions_status_created_at`

外键：

- `sessions.user_id -> users.id`

实现说明：

- ORM 映射：`backend/app/models/session.py`。
- 仓库边界：`backend/app/repositories/session_repository.py`。
- 面向用户的 API 仅暴露当前认证用户拥有的会话，并忽略已软删除的行。

### messages

存储用户、助手、系统和工具消息。

关键字段：

- `session_id`：所属对话。
- `user_id`：对于助手、系统和工具消息可为空。
- `parent_message_id`：支持重试、分支和可追溯性。
- `content_hash`：消息内容的 SHA-256 哈希值。
- `model_name`：生成助手消息所用的 LLM 模型。
- `prompt_tokens`、`completion_tokens`：Token 用量计数器。
- `latency_ms`：生成延迟，单位为毫秒。
- `finish_reason`：LLM 完成原因（如 `stop`、`length`）。
- `citations`：返回给用户的引用文档分块。
- `retrieval_snapshot`：检索诊断信息，用于审计和调试。
- `metadata`：灵活的 JSON 字段，用于存储意图、建议和其他业务数据。

索引：

- `uq_messages_uuid`
- `idx_messages_session_created`
- `idx_messages_user_created`
- `idx_messages_parent`
- `idx_messages_role_created`

外键：

- `messages.session_id -> sessions.id`
- `messages.user_id -> users.id`
- `messages.parent_message_id -> messages.id`

实现说明：

- ORM 映射：`backend/app/models/message.py`。
- 仓库边界：`backend/app/repositories/message_repository.py`。
- 当前直接写入 API 接受 `role=user` 的消息；助手、系统和工具消息保留给聊天/RAG 管线使用。
- 助手消息通过 `ChatService` 持久化存储模型名称、Token 用量、完成原因、引用和检索快照。

### knowledge_documents

存储已上传知识库文档的元数据。

关键字段：

- `knowledge_base_id`：所属知识库。
- `uploaded_by`：上传文档的用户。
- `file_type`：仅限于 `txt`、`md` 和 `pdf`。
- `content_hash`：支持重复检测和增量嵌入。
- `status`：追踪从上传到就绪或失败的接入生命周期。
- `storage_path`：由后端管理的对象存储或文件系统位置。
- `chunk_count`：为提高运维效率而冗余存储的计数器。
- `stored_filename`：生成的文件名，用于磁盘存储。
- `mime_type`：内容的 MIME 类型。
- `file_size_bytes`：原始文件大小，单位为字节。
- `parser_version`：用于文本提取的解析器版本。
- `error_message`：接入失败时捕获的错误消息。
- `metadata`：解析器相关元数据（如页数、编码）。
- `deleted_at`：软删除时间戳。

索引：

- `uq_knowledge_documents_uuid`
- `idx_knowledge_documents_hash`
- `idx_knowledge_documents_status_created`
- `idx_knowledge_documents_uploaded_by_created`
- `idx_knowledge_documents_file_type`
- `idx_knowledge_documents_kb`

外键：

- `knowledge_documents.knowledge_base_id -> knowledge_bases.id`
- `knowledge_documents.uploaded_by -> users.id`

实现说明：

- ORM 映射：`backend/app/models/knowledge_document.py`。
- 仓库边界：`backend/app/repositories/knowledge_document_repository.py`。
- 上传、重复内容检测、本地存储、解析、分块、嵌入和向量索引均在 `backend/app/services/knowledge_service.py` 中实现。
- 文档必须属于某个知识库；上传 API 接受可选的 `knowledge_base_uuid` 参数，如果未提供则自动创建默认知识库。
- 解析失败时保留文档行，状态为 `status=failed`，`chunk_count=0`，并记录 `error_message`。
- 嵌入或向量库失败时保留已解析的分块，将文档标记为 `failed`，并保留 `error_message`。
- 文档删除时软删除文档及其分块，移除相应的向量记录，并保留 `storage_path` 文件以供审计。

### knowledge_chunks

存储解析后的文档分块及其向量数据库引用。

关键字段：

- `document_id`：源文档。
- `chunk_index`：在源文档中的稳定顺序。
- `content`：用于提示词上下文和引用显示的分块文本。
- `content_hash`：支持分块级别的重复嵌入避免。
- `token_count`：分块的预估 Token 数量。
- `embedding_model`：创建嵌入所用的模型。
- `vector_collection`：Chroma 集合名称。
- `vector_id`：外部向量数据库引用。
- `page_number`：PDF 文档的源页码。
- `section_title`：从源文档继承的最近 Markdown 标题。
- `metadata`：分块级别的元数据（如重叠标记）。

索引：

- `uq_knowledge_chunks_uuid`
- `uq_knowledge_chunks_document_index`
- `uq_knowledge_chunks_vector_ref`
- `idx_knowledge_chunks_document_created`
- `idx_knowledge_chunks_content_hash`
- `idx_knowledge_chunks_embedding_model`

外键：

- `knowledge_chunks.document_id -> knowledge_documents.id`

实现说明：

- ORM 映射：`backend/app/models/knowledge_chunk.py`。
- 仓库边界：`backend/app/repositories/knowledge_chunk_repository.py`。
- 分块在同步上传解析期间创建，并存储确定性的 `content_hash` 值。
- `vector_id` 初始创建为临时待定引用，在向量库 upsert 后更新为 `knowledge:<document_uuid>:<chunk_uuid>`。
- 分块删除通过 `deleted_at` 实现软删除；检索查询忽略已软删除的分块。

### feedback

存储用户对助手回答的可选反馈及引用的分块。

关键字段：

- `message_id`：被评分的回答。
- `chunk_id`：可为空的引用分块，用于针对特定引用的反馈。
- `rating`：限制为 1 到 5。
- `category`：用于分析的结构化原因。
- `citation_snapshot`：即使分块内容后续变更，也能保留引用详情。
- `chunk_unique_key`：强制执行每个用户、每条消息和可选分块仅有一条反馈记录。

索引：

- `uq_feedback_uuid`
- `uq_feedback_user_message_chunk`
- `idx_feedback_message_created`
- `idx_feedback_chunk_created`
- `idx_feedback_rating_category`

外键：

- `feedback.user_id -> users.id`
- `feedback.message_id -> messages.id`
- `feedback.chunk_id -> knowledge_chunks.id`

实现说明：

- ORM 映射：`backend/app/models/feedback.py`。
- 仓库边界：`backend/app/repositories/feedback_repository.py`。
- 服务边界：`backend/app/services/feedback_service.py`。
- 对外 API：`POST /api/v1/messages/{message_uuid}/feedback`。
- MySQL 模式使用生成列 `chunk_unique_key`；ORM 显式存储相同的逻辑键，使 SQLite 测试无需依赖 MySQL 特有的生成列语法即可强制执行重复行为约束。

### daily_usage

存储每用户的每日计数器，用于配额管理、计费式报表和滥用控制。

关键字段：

- `usage_date`：统计日期。
- `message_count`、`assistant_message_count`：对话计数器。
- `upload_count`、`retrieval_count`：知识库和 RAG 用量计数器。
- `prompt_tokens`、`completion_tokens`、`embedding_tokens`：模型用量计数器。
- `llm_request_count`、`llm_error_count`：可靠性指标。

实现说明：

- ORM 映射：`backend/app/models/daily_usage.py`。
- 仓库边界：`backend/app/repositories/daily_usage_repository.py`。
- `GET /api/v1/users/me/daily-usage` 在请求日期无数据时返回零值计数器。
- 聊天成功时递增消息、助手消息、检索、Token 和 LLM 请求计数器。聊天生成失败时在回滚消息持久化后递增 `llm_error_count`。

索引：

- `uq_daily_usage_uuid`
- `uq_daily_usage_user_date`
- `idx_daily_usage_date`

外键：

- `daily_usage.user_id -> users.id`

### system_logs

存储重要的后端、AI、数据库、向量库和流式事件的结构化运维日志。

关键字段：

- `trace_id`：关联完整请求或 SSE 流。
- `request_id`：关联单个 HTTP 请求。
- `user_id`：对于未认证事件可为空。
- `level`：debug（调试）、info（信息）、warning（警告）、error（错误）或 critical（严重）。
- `event_type`：机器可读的事件类别。
- `source`：发出事件的模块或子系统。
- `payload`：不含机密信息的结构化上下文。

索引：

- `uq_system_logs_uuid`
- `idx_system_logs_trace_id`
- `idx_system_logs_request_id`
- `idx_system_logs_user_created`
- `idx_system_logs_level_created`
- `idx_system_logs_event_created`
- `idx_system_logs_created_at`

外键：

- `system_logs.user_id -> users.id`

## 外键删除策略

- 当存在依赖的业务记录时，禁止物理删除用户。
- 当存在文档时，禁止物理删除知识库；默认知识库不可删除。
- 禁止物理删除会话和消息以保留审计历史。
- 消息存在时保留反馈记录；分块被删除时，分块引用设为 `NULL`。
- 源文档被物理删除时，知识分块随之删除。
- 用户被物理删除时，系统日志保留事件并将 `user_id` 设为 `NULL`。

服务层删除规则在删除知识文档或分块时，还必须同时移除相应的向量记录。

## 可扩展性说明

- 对话列表查询应使用 `sessions(user_id, status, last_message_at)`。
- 消息分页应基于 `messages(session_id, created_at, id)` 使用键集分页。
- 知识接入工作线程应查询 `knowledge_documents(status, created_at)`。
- 用量配额检查应按 `daily_usage(user_id, usage_date)` 进行 upsert。
- 运维仪表盘应按 `trace_id`、`request_id`、`level`、`event_type` 和 `created_at` 筛选日志。
- 大型生产部署可在了解流量模式后按时间对 `messages`、`system_logs` 和 `daily_usage` 进行分区。
- 嵌入向量属于向量数据库；MySQL 仅存储元数据、文本分块和稳定的向量标识符。

## SQL

可执行的模式定义维护在：

```text
backend/database/init/001_schema.sql
```

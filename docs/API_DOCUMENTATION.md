# API 文档

## 响应封装

所有 JSON API 返回标准响应封装：

```json
{
  "success": true,
  "code": "OK",
  "message": "OK",
  "data": {},
  "trace_id": "request-trace-id"
}
```

错误响应使用相同结构：

```json
{
  "success": false,
  "code": "AUTHENTICATION_REQUIRED",
  "message": "Authentication is required.",
  "data": null,
  "trace_id": "request-trace-id"
}
```

`X-Trace-Id` 响应头与响应体中的 `trace_id` 一致。客户端可以发送 `X-Trace-Id`；否则后端会自动生成。

## 身份认证

受保护的路由需要 JWT Bearer Token：

```http
Authorization: Bearer <access_token>
```

后端使用 `JWT_SECRET_KEY` 和 `JWT_ALGORITHM` 校验 Token。受保护的用户端点还会将 JWT `sub` 声明解析为有效的 `users.uuid` 行。

公开路由：

- `GET /api/v1/health`
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /docs`
- `GET /openapi.json`
- `GET /redoc`

密码使用 bcrypt 对 SHA-256 预哈希进行加密。API 绝不会返回明文密码或密码哈希。

### POST `/api/v1/auth/register`

注册客户账户并返回访问 Token。

请求：

```json
{
  "email": "customer@example.com",
  "password": "StrongPass123!",
  "full_name": "Ada Customer"
}
```

成功响应：`201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "User registered.",
  "data": {
    "access_token": "jwt-token",
    "token_type": "bearer",
    "expires_in": 86400,
    "user": {
      "uuid": "user-uuid",
      "email": "customer@example.com",
      "full_name": "Ada Customer",
      "role": "customer",
      "status": "active",
      "last_login_at": null,
      "created_at": "2026-07-17T13:40:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `409 USER_ALREADY_EXISTS`：邮箱已存在。
- `422 VALIDATION_ERROR`：无效邮箱、密码少于 8 个字符或字段类型无效。

### POST `/api/v1/auth/login`

验证已有活跃用户并返回访问 Token。

请求：

```json
{
  "email": "customer@example.com",
  "password": "StrongPass123!"
}
```

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "User authenticated.",
  "data": {
    "access_token": "jwt-token",
    "token_type": "bearer",
    "expires_in": 86400,
    "user": {
      "uuid": "user-uuid",
      "email": "customer@example.com",
      "full_name": "Ada Customer",
      "role": "customer",
      "status": "active",
      "last_login_at": "2026-07-17T13:42:00",
      "created_at": "2026-07-17T13:40:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `401 INVALID_CREDENTIALS`：邮箱或密码错误。API 有意不透露具体是哪个字段出错。
- `403 USER_NOT_ACTIVE`：账户被锁定、禁用、删除或软删除。

### POST `/api/v1/auth/logout`

确认无状态 JWT 认证的登出操作。当前数据库结构不包含 Token 吊销表，因此客户端必须自行丢弃 Token。

成功响应：

```json
{
  "success": true,
  "code": "OK",
  "message": "User logged out.",
  "data": {
    "revoked": false,
    "message": "Discard the access token on the client."
  },
  "trace_id": "request-trace-id"
}
```

### GET `/api/v1/users/me`

返回当前认证用户的个人资料。

成功响应：

```json
{
  "success": true,
  "code": "OK",
  "message": "User profile loaded.",
  "data": {
    "user": {
      "uuid": "user-uuid",
      "email": "customer@example.com",
      "full_name": "Ada Customer",
      "role": "customer",
      "status": "active",
      "last_login_at": "2026-07-17T13:42:00",
      "created_at": "2026-07-17T13:40:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

### GET `/api/v1/users/me/daily-usage`

返回当前认证用户的每日用量计数器。如果当天没有对应记录，计数器以零值返回。

可选查询参数：

- `usage_date`：ISO 日期，如 `2026-07-17`；默认值为今天。

成功响应：

```json
{
  "success": true,
  "code": "OK",
  "message": "Daily usage loaded.",
  "data": {
    "usage": {
      "usage_date": "2026-07-17",
      "message_count": 0,
      "assistant_message_count": 0,
      "upload_count": 0,
      "retrieval_count": 0,
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "embedding_tokens": 0,
      "llm_request_count": 0,
      "llm_error_count": 0
    }
  },
  "trace_id": "request-trace-id"
}
```

## 会话

所有会话端点都需要 `Authorization: Bearer <access_token>`。会话始终限定为当前认证用户所有。属于其他用户的会话 UUID 将返回 `404 SESSION_NOT_FOUND`，以避免泄露会话存在信息。

### POST `/api/v1/sessions`

创建对话会话。

请求：

```json
{
  "title": "Billing question",
  "channel": "web"
}
```

成功响应：`201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Session created.",
  "data": {
    "session": {
      "uuid": "session-uuid",
      "title": "Billing question",
      "channel": "web",
      "status": "active",
      "message_count": 0,
      "last_message_at": null,
      "created_at": "2026-07-17T13:55:00",
      "updated_at": "2026-07-17T13:55:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

验证规则：

- `channel`：可选值 `web`、`api`、`admin` 或 `integration`；默认值为 `web`。
- `title`：可选，去除首尾空格，最大 255 个字符；空白字符串将变为 `null`。

### GET `/api/v1/sessions`

按最新活动时间排序，列出当前认证用户所有未删除的会话，相同活动时间则按最新 ID 排序。

可选查询参数：

- `limit`：1 到 100 的整数；默认值为 20。
- `offset`：大于等于 0 的整数；默认值为 0。

成功响应：

```json
{
  "success": true,
  "code": "OK",
  "message": "Sessions loaded.",
  "data": {
    "sessions": [
      {
        "uuid": "session-uuid",
        "title": "Billing question",
        "channel": "web",
        "status": "active",
        "message_count": 1,
        "last_message_at": "2026-07-17T13:56:00",
        "created_at": "2026-07-17T13:55:00",
        "updated_at": "2026-07-17T13:56:00"
      }
    ],
    "total": 1,
    "limit": 20,
    "offset": 0
  },
  "trace_id": "request-trace-id"
}
```

### GET `/api/v1/sessions/{session_uuid}`

返回指定拥有的会话及其所有消息（按时间顺序排列）。

错误：

- `404 SESSION_NOT_FOUND`：会话不存在、已删除或属于其他用户。

### POST `/api/v1/sessions/{session_uuid}/messages`

将用户编写的消息持久化到拥有的会话中。此端点不执行 RAG 生成、检索或流式响应。

请求：

```json
{
  "role": "user",
  "content": "I need help with invoice INV-100."
}
```

成功响应：`201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Message appended.",
  "data": {
    "message": {
      "uuid": "message-uuid",
      "role": "user",
      "content": "I need help with invoice INV-100.",
      "user_uuid": "user-uuid",
      "parent_message_uuid": null,
      "model_name": null,
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "latency_ms": null,
      "finish_reason": null,
      "citations": null,
      "created_at": "2026-07-17T13:56:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

验证规则：

- `role`：目前仅接受 `user` 进行直接写入。
- `content`：去除首尾空格，必填，最大 20000 个字符。

### POST `/api/v1/sessions/{session_uuid}/chat`

在拥有的会话中创建一个非流式 RAG 对话轮次。后端会持久化用户问题、检索知识、构建结构化提示词、调用配置的 LLM、持久化带有审计元数据的助手回答、更新 `last_message_at`，然后一次性提交。如果答案生成失败，事务将回滚，会话不会保留未回答的用户消息。

请求：

```json
{
  "content": "Can I get a refund?"
}
```

成功响应：`201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Chat turn created.",
  "data": {
    "turn": {
      "user_message": {
        "uuid": "user-message-uuid",
        "role": "user",
        "content": "Can I get a refund?",
        "user_uuid": "user-uuid",
        "parent_message_uuid": null,
        "model_name": null,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "latency_ms": null,
        "finish_reason": null,
        "citations": null,
        "created_at": "2026-07-17T16:20:00"
      },
      "assistant_message": {
        "uuid": "assistant-message-uuid",
        "role": "assistant",
        "content": "Refunds are available within 30 days. [C1]",
        "user_uuid": null,
        "parent_message_uuid": null,
        "model_name": "qwen-plus",
        "prompt_tokens": 1200,
        "completion_tokens": 80,
        "latency_ms": null,
        "finish_reason": "stop",
        "citations": [
          {
            "citation_id": "C1",
            "original_filename": "refund-policy.txt",
            "chunk_uuid": "chunk-uuid",
            "rank": 1,
            "score": 0.93
          }
        ],
        "created_at": "2026-07-17T16:20:02"
      }
    }
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `404 SESSION_NOT_FOUND`：会话不存在、已删除或属于其他用户。
- `429 DAILY_LIMIT_EXCEEDED`：认证用户已达到 `DAILY_QUESTION_LIMIT` 限制。
- `422 VALIDATION_ERROR`：`content` 为空、缺失或超过配置的 `MAX_QUESTION_LENGTH` 字符数。默认限制为 500 个字符。
- `503 SERVICE_UNAVAILABLE`：检索、嵌入、向量存储、LLM 或数据库持久化失败。

### POST `/api/v1/sessions/{session_uuid}/chat/stream`

在拥有的会话中创建一个流式 RAG 对话轮次。响应格式为 `text/event-stream`。后端保存用户消息、流式传输助手增量内容，然后在发出 `done` 事件之前持久化最终的助手消息（包含模型名称、Token 用量、完成原因、引用和检索快照）。

请求：

```json
{
  "content": "Can I get a refund?"
}
```

响应头：

```http
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive
X-Accel-Buffering: no
```

事件序列：

```text
event: metadata
data: {"retry":3000,"user_message_uuid":"user-message-uuid","model_name":"qwen-plus","citations":[{"citation_id":"C1","original_filename":"refund-policy.txt"}],"retrieval_snapshot":{"returned_count":1},"intent":{"intent":"product_inquiry","confidence":0.95,"skipped_retrieval":false}}

event: delta
data: {"content":"Refunds are "}

event: delta
data: {"content":"available within 30 days. [C1]"}

event: done
data: {"assistant_message_uuid":"assistant-message-uuid","model_name":"qwen-plus","prompt_tokens":1200,"completion_tokens":80,"finish_reason":"stop","citations":[{"citation_id":"C1"}],"retrieval_snapshot":{"returned_count":1},"intent":{"intent":"product_inquiry","confidence":0.95,"skipped_retrieval":false},"suggestions":["退款需要多长时间？","退货的运费谁承担？"]}
```

错误事件：

```text
event: error
data: {"code":"ServiceUnavailable","message":"Chat stream failed."}
```

流式语义：

- `metadata`：在所有权验证、用户消息创建、检索和提示词准备之后发出。
- `delta`：每个助手内容片段发出一次。
- `heartbeat`：为长时间运行的流和具备重试能力的客户端保留的协议事件。
- `done`：仅在助手消息持久化且事务提交后发出。
- `error`：当流式失败传递到 API 生成器时发出。服务层失败将回滚事务，会话不会保留未回答的用户消息。

错误：

- `401 AUTHENTICATION_REQUIRED`：流式开始前缺少或无效的 Bearer Token。
- `404 SESSION_NOT_FOUND`：会话不存在、已删除或属于其他用户。
- `429 DAILY_LIMIT_EXCEEDED`：认证用户已达到 `DAILY_QUESTION_LIMIT` 限制。
- `422 VALIDATION_ERROR`：`content` 为空、缺失或超过配置的 `MAX_QUESTION_LENGTH` 字符数。默认限制为 500 个字符。
- `503 SERVICE_UNAVAILABLE`：检索、嵌入、向量存储、LLM 流式、超时、断开连接或数据库持久化失败。

## 反馈

所有反馈端点都需要 `Authorization: Bearer <access_token>`。只能对认证用户所属会话中的助手消息提交反馈。

### POST `/api/v1/messages/{message_uuid}/feedback`

为一条拥有的助手消息创建反馈。反馈可以针对整个答案，也可以通过传递 `citation_id` 针对某条已存储的引用。

请求：

```json
{
  "rating": 5,
  "category": "helpful",
  "comment": "Clear and useful.",
  "citation_id": null
}
```

有效分类：

- `helpful`
- `not_helpful`
- `incorrect`
- `unsafe`
- `missing_citation`
- `other`

成功响应：`201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Feedback created.",
  "data": {
    "feedback": {
      "uuid": "feedback-uuid",
      "message_uuid": "assistant-message-uuid",
      "rating": 5,
      "category": "helpful",
      "comment": "Clear and useful.",
      "citation_id": null,
      "citation_snapshot": null,
      "created_at": "2026-07-17T17:10:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

针对特定引用的反馈会存储从助手消息的 `citations` 数组中复制的快照：

```json
{
  "rating": 2,
  "category": "missing_citation",
  "citation_id": "C1"
}
```

错误：

- `400 FEEDBACK_CITATION_NOT_FOUND`：`citation_id` 在助手消息中不存在。
- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `404 MESSAGE_NOT_FOUND`：消息不存在、不是助手消息或属于其他用户。
- `409 FEEDBACK_ALREADY_EXISTS`：当前用户已对此消息目标提交过反馈。
- `422 VALIDATION_ERROR`：无效的评分、分类、评论或引用字段。

## 知识库

所有知识库端点都需要 `Authorization: Bearer <access_token>`。上传的文档限定为认证用户所有。重复检测仅在该用户未删除、未失败的知识文档范围内比较 SHA-256 内容哈希。

### POST `/api/v1/knowledge/documents`

上传、存储、解析、分块、嵌入并索引知识库文档。

请求：

```http
Content-Type: multipart/form-data
Authorization: Bearer <access_token>
```

多部分表单字段：

- `file`：必填上传文件。支持扩展名为 `.txt`、`.md` 和 `.pdf`。
- `knowledge_base_uuid`：可选表单字段。提供时，文档将被添加到该知识库；否则使用用户的默认知识库（如不存在则自动创建）。

成功响应：`201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge document uploaded.",
  "data": {
    "document": {
      "uuid": "document-uuid",
      "original_filename": "refund-policy.txt",
      "stored_filename": "generated-name.txt",
      "file_type": "txt",
      "mime_type": "text/plain",
      "storage_path": "backend/storage/uploads/generated-name.txt",
      "file_size_bytes": 512,
      "content_hash": "sha256-hex",
      "status": "ready",
      "chunk_count": 3,
      "parser_version": "manual-parser-v1",
      "error_message": null,
      "knowledge_base_uuid": "kb-uuid",
      "created_at": "2026-07-17T14:20:00",
      "updated_at": "2026-07-17T14:20:00",
      "processed_at": "2026-07-17T14:20:00",
      "chunks": [
        {
          "uuid": "chunk-uuid",
          "chunk_index": 0,
          "content": "Refund policy...",
          "content_hash": "sha256-hex",
          "token_count": 42,
          "page_number": null,
          "section_title": null,
          "vector_collection": "customer_service_knowledge",
          "vector_id": "knowledge:document-uuid:chunk-uuid",
          "created_at": "2026-07-17T14:20:00"
        }
      ]
    }
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `400 KNOWLEDGE_FILE_REQUIRED`：缺少文件名或内容为空。
- `400 KNOWLEDGE_FILE_TYPE_NOT_ALLOWED`：扩展名不在 `ALLOWED_UPLOAD_EXTENSIONS` 列表中。
- `400 KNOWLEDGE_FILE_TOO_LARGE`：上传文件超过 `MAX_UPLOAD_SIZE_MB` 限制。
- `400 KNOWLEDGE_PARSE_FAILED`：无法提取文本；失败的文档摘要通过 `data.document` 返回。
- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `409 KNOWLEDGE_DOCUMENT_DUPLICATE`：当前用户的相同活跃内容哈希已存在；已有文档摘要通过 `data.document` 返回。
- `503 SERVICE_UNAVAILABLE`：嵌入生成、向量索引、存储或数据库持久化失败；索引失败时通过 `data.document` 返回失败的文档摘要。

### DELETE `/api/v1/knowledge/documents/{document_uuid}`

从活跃检索中删除知识库文档。需要管理员角色。

授权：`Bearer <admin_token>`（用户必须具备 `role: "admin"`）。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge document deleted.",
  "data": {
    "document": {
      "uuid": "document-uuid",
      "original_filename": "refund-policy.txt",
      "status": "ready",
      "chunk_count": 3,
      "chunks": [
        {
          "uuid": "chunk-uuid",
          "chunk_index": 0,
          "vector_id": "knowledge:document-uuid:chunk-uuid"
        }
      ]
    }
  },
  "trace_id": "request-trace-id"
}
```

删除语义：

- 文档和分块通过设置 `deleted_at` 进行软删除。
- 向量记录从配置的向量存储中移除。
- `storage_path` 处的上传文件保留用于审计。
- 重复检测会忽略已删除的文档，因此相同内容可以再次上传。

错误：

- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `403 PERMISSION_DENIED`：用户不具有管理员角色。
- `404 KNOWLEDGE_DOCUMENT_NOT_FOUND`：文档不存在或已被删除。
- `503 SERVICE_UNAVAILABLE`：向量清理或数据库持久化失败。

### GET `/api/v1/knowledge/documents`

列出当前用户拥有的知识文档，按最新优先排序。

可选查询参数：

- `offset`：大于等于 0 的整数；默认值为 0。
- `limit`：1-100 的整数；默认值为 20。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge documents retrieved.",
  "data": {
    "documents": [
      {
        "uuid": "document-uuid",
        "original_filename": "refund-policy.txt",
        "file_type": "txt",
        "mime_type": "text/plain",
        "file_size_bytes": 512,
        "status": "ready",
        "chunk_count": 3,
        "error_message": null,
        "knowledge_base_uuid": "kb-uuid",
        "created_at": "2026-07-17T14:20:00",
        "updated_at": "2026-07-17T14:20:00",
        "processed_at": "2026-07-17T14:20:00"
      }
    ],
    "total": 1,
    "limit": 20,
    "offset": 0
  },
  "trace_id": "request-trace-id"
}
```

- 列表响应省略了分块详情、`stored_filename`、`storage_path`、`content_hash` 和 `parser_version`。
- 已删除的文档不会出现在列表中。

错误：

- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。

### GET `/api/v1/knowledge/documents/{document_uuid}`

返回单个知识文档及其完整详情（包括分块信息），仅限文档所有者。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge document retrieved.",
  "data": {
    "document": {
      "uuid": "document-uuid",
      "original_filename": "refund-policy.txt",
      "stored_filename": "generated-name.txt",
      "file_type": "txt",
      "mime_type": "text/plain",
      "storage_path": "backend/storage/uploads/generated-name.txt",
      "file_size_bytes": 512,
      "content_hash": "sha256-hex",
      "status": "ready",
      "chunk_count": 3,
      "parser_version": "manual-parser-v1",
      "error_message": null,
      "knowledge_base_uuid": "kb-uuid",
      "created_at": "2026-07-17T14:20:00",
      "updated_at": "2026-07-17T14:20:00",
      "processed_at": "2026-07-17T14:20:00",
      "chunks": [
        {
          "uuid": "chunk-uuid",
          "chunk_index": 0,
          "content": "Refund policy...",
          "content_hash": "sha256-hex",
          "token_count": 42,
          "page_number": null,
          "section_title": null,
          "vector_collection": "customer_service_knowledge",
          "vector_id": "knowledge:document-uuid:chunk-uuid",
          "created_at": "2026-07-17T14:20:00"
        }
      ]
    }
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `404 KNOWLEDGE_DOCUMENT_NOT_FOUND`：文档不存在、已删除或属于其他用户。

### GET `/api/v1/knowledge/documents/{document_uuid}/status`

返回拥有文档的轻量级处理状态，不包含分块详情或完整文档元数据。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge document status retrieved.",
  "data": {
    "uuid": "document-uuid",
    "status": "ready",
    "chunk_count": 3,
    "error_message": null,
    "created_at": "2026-07-17T14:20:00",
    "processed_at": "2026-07-17T14:20:00"
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `404 KNOWLEDGE_DOCUMENT_NOT_FOUND`：文档不存在、已删除或属于其他用户。

## 健康检查

### GET `/api/v1/health`

返回 API 和依赖服务的状态。

示例响应：

```json
{
  "success": true,
  "code": "OK",
  "message": "Service health checked.",
  "data": {
    "status": "degraded",
    "application": {
      "name": "Enterprise AI Customer Service System",
      "environment": "development",
      "debug": false
    },
    "database": {
      "status": "unavailable"
    }
  },
  "trace_id": "request-trace-id"
}
```

## 管理

所有管理端点都需要 `Authorization: Bearer <admin_token>`，认证用户必须具备 `role: "admin"`。非管理员用户将收到 `403 PERMISSION_DENIED`。

### GET `/api/v1/admin/sessions`

列出所有未删除的会话及所有者信息，按最新活动排序。

可选查询参数：

- `offset`：大于等于 0 的整数；默认值为 0。
- `limit`：1-100 的整数；默认值为 20。
- `q`：可选搜索关键词，匹配会话标题或所有者名称（最大 100 个字符）。
- `status`：按会话状态筛选（`active`、`closed` 或 `archived`）。
- `min_rating`：按最低平均反馈评分筛选（1-5）。
- `sort`：排序字段（`last_message_at`、`created_at`、`message_count` 或 `average_rating`）；默认为 `last_message_at`。
- `order`：排序方向（`asc` 或 `desc`）；默认为 `desc`。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Admin sessions retrieved.",
  "data": {
    "sessions": [
      {
        "uuid": "session-uuid",
        "title": "Billing question",
        "channel": "web",
        "status": "active",
        "message_count": 2,
        "feedback_count": 1,
        "average_rating": 4.0,
        "helpful_count": 1,
        "not_helpful_count": 0,
        "owner": {
          "uuid": "user-uuid",
          "email": "customer@example.com",
          "full_name": "Ada Customer"
        },
        "last_message_at": "2026-07-17T16:20:00",
        "created_at": "2026-07-17T13:55:00",
        "updated_at": "2026-07-17T16:20:00"
      }
    ],
    "total": 1,
    "limit": 20,
    "offset": 0
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `403 PERMISSION_DENIED`：用户不具有管理员角色。

### GET `/api/v1/admin/sessions/{session_uuid}`

返回会话详情及所有消息，用于管理员审计。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Admin session detail retrieved.",
  "data": {
    "session": {
      "uuid": "session-uuid",
      "title": "Billing question",
      "channel": "web",
      "status": "active",
      "message_count": 2,
      "owner": {
        "uuid": "user-uuid",
        "email": "customer@example.com",
        "full_name": "Ada Customer"
      }
    },
    "messages": [
      {
        "uuid": "message-uuid",
        "role": "user",
        "content": "Can I get a refund?",
        "user_email": "customer@example.com",
        "model_name": null,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "finish_reason": null,
        "created_at": "2026-07-17T16:20:00"
      },
      {
        "uuid": "assistant-uuid",
        "role": "assistant",
        "content": "Refunds are available within 30 days.",
        "user_email": null,
        "model_name": "qwen-plus",
        "prompt_tokens": 1200,
        "completion_tokens": 80,
        "finish_reason": "stop",
        "created_at": "2026-07-17T16:20:02"
      }
    ]
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `403 PERMISSION_DENIED`：用户不具有管理员角色。
- `404 SESSION_NOT_FOUND`：会话不存在或已删除。

### GET `/api/v1/admin/feedback/stats`

返回所有用户的反馈汇总统计。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Feedback statistics retrieved.",
  "data": {
    "total": 42,
    "average_rating": 4.2,
    "rating_distribution": {
      "1": 2,
      "2": 1,
      "3": 5,
      "4": 10,
      "5": 24
    },
    "category_counts": {
      "helpful": 30,
      "not_helpful": 3,
      "incorrect": 4,
      "other": 5
    }
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `403 PERMISSION_DENIED`：用户不具有管理员角色。

### GET `/api/v1/admin/usage`

返回所有用户的每日用量汇总指标。

可选查询参数：

- `from_date`：ISO 日期筛选（含）；默认为所有日期。
- `to_date`：ISO 日期筛选（含）；默认为所有日期。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Usage statistics retrieved.",
  "data": {
    "unique_users": 15,
    "message_count": 320,
    "assistant_message_count": 160,
    "upload_count": 12,
    "retrieval_count": 158,
    "prompt_tokens": 450000,
    "completion_tokens": 82000,
    "embedding_tokens": 24000,
    "llm_request_count": 160,
    "llm_error_count": 3
  },
  "trace_id": "request-trace-id"
}
```

错误：

- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `403 PERMISSION_DENIED`：用户不具有管理员角色。

## 知识库管理

所有知识库端点都需要 `Authorization: Bearer <access_token>`。知识库始终限定为认证用户所有。仅当知识库不是默认知识库时才允许删除。

### POST `/api/v1/knowledge-bases`

创建新的知识库并分配专用的 Chroma 集合。

请求：

```json
{
  "name": "产品文档库",
  "description": "存放产品相关文档"
}
```

成功响应：`201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge base created.",
  "data": {
    "knowledge_base": {
      "uuid": "kb-uuid",
      "name": "产品文档库",
      "description": "存放产品相关文档",
      "collection_name": "kb_1_abc123def456",
      "document_count": 0,
      "created_at": "2026-07-17T15:00:00",
      "updated_at": "2026-07-17T15:00:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

### GET `/api/v1/knowledge-bases`

按创建时间列出当前用户拥有的知识库。

可选查询参数：

- `offset`：大于等于 0 的整数；默认值为 0。
- `limit`：1-100 的整数；默认值为 20。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge bases retrieved.",
  "data": {
    "knowledge_bases": [
      {
        "uuid": "kb-uuid",
        "name": "默认知识库",
        "description": "系统自动创建的默认知识库。",
        "collection_name": "default",
        "document_count": 3,
        "created_at": "2026-07-17T14:00:00",
        "updated_at": "2026-07-17T14:30:00"
      }
    ],
    "total": 1,
    "limit": 20,
    "offset": 0
  },
  "trace_id": "request-trace-id"
}
```

### GET `/api/v1/knowledge-bases/{kb_uuid}`

获取当前用户拥有的单个知识库。

错误：

- `401 AUTHENTICATION_REQUIRED`：缺少或无效的 Bearer Token。
- `404 KNOWLEDGE_BASE_NOT_FOUND`：未找到或属于其他用户。

### PUT `/api/v1/knowledge-bases/{kb_uuid}`

更新知识库的名称或描述。

请求：

```json
{
  "name": "新名称",
  "description": "新描述"
}
```

### DELETE `/api/v1/knowledge-bases/{kb_uuid}`

软删除知识库。默认知识库不可删除。

错误：

- `400 KNOWLEDGE_BASE_DEFAULT_FORBIDDEN`：不能删除默认知识库。
- `404 KNOWLEDGE_BASE_NOT_FOUND`：未找到或属于其他用户。

### POST `/api/v1/knowledge-bases/repair-counts`

修复当前用户所有知识库的文档计数。返回更新后的列表。

## 会话（扩展）

### PUT `/api/v1/sessions/{session_uuid}`

更新拥有的对话会话的标题。

请求：

```json
{
  "title": "Updated title",
  "channel": "web"
}
```

### POST `/api/v1/sessions/{session_uuid}/archive`

软删除（归档）拥有的对话会话。

成功响应：`200 OK`

## 管理（扩展）

### GET `/api/v1/admin/sessions/export`

将所有会话记录导出为 CSV 文件，使用 UTF-8 BOM 编码以兼容 Excel。

响应：`200 OK`，附带 `Content-Type: text/csv` 和 `Content-Disposition: attachment`。

CSV 列：会话UUID, 会话标题, 用户名称, 用户邮箱, 会话状态, 消息角色, 消息内容, 模型名称, Prompt Tokens, Completion Tokens, 反馈评分, 反馈分类, 反馈评价, 消息时间, 会话创建时间.

### GET `/api/v1/admin/usage/daily`

按日期分组返回用量数据，用于图表渲染。

可选查询参数：

- `from_date`：ISO 日期筛选（含）；默认为所有日期。
- `to_date`：ISO 日期筛选（含）；默认为所有日期。

成功响应：`200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Daily usage breakdown retrieved.",
  "data": {
    "daily": [
      {
        "usage_date": "2026-07-17",
        "message_count": 45,
        "assistant_message_count": 22,
        "upload_count": 2,
        "retrieval_count": 20,
        "prompt_tokens": 60000,
        "completion_tokens": 12000,
        "embedding_tokens": 3000,
        "llm_request_count": 22,
        "llm_error_count": 1
      }
    ]
  },
  "trace_id": "request-trace-id"
}
```

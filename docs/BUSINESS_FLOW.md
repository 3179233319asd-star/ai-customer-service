# 业务流程说明

## 完整问答链路

```mermaid
sequenceDiagram
    participant 用户 as 用户 (浏览器)
    participant 前端 as Vue3 前端
    participant 后端 as FastAPI 后端
    participant 检索 as RAG 检索模块
    participant LLM as DeepSeek LLM
    participant DB as MySQL
    participant VDB as Chroma 向量库

    Note over 用户,DB: === 注册与登录 ===
    用户->>前端: 输入邮箱+密码注册
    前端->>后端: POST /auth/register
    后端->>DB: 查重 → bcrypt 哈希 → 写入
    后端-->>前端: JWT access_token + 用户信息
    前端->>前端: 存储 token，跳转工作台

    Note over 用户,DB: === 上传知识库 ===
    用户->>前端: 选择 .txt/.md/.pdf 文件上传
    前端->>后端: POST /knowledge/documents (multipart)
    后端->>后端: 解析目标知识库（未指定则用默认）
    后端->>后端: 校验扩展名/大小/SHA256去重
    后端->>后端: 解析文本 → 重叠切分 → Embedding
    后端->>VDB: 写入向量（知识库对应 Chroma collection）
    后端->>DB: 写入 knowledge_documents + chunks
    后端-->>前端: 文档已就绪 (status: ready)

    Note over 用户,DB: === 发起 AI 对话 ===
    用户->>前端: 输入问题点击发送
    前端->>后端: POST /sessions/{uuid}/chat/stream (SSE)
    后端->>后端: JWT鉴权 + 参数校验 + 配额检查
    后端->>DB: 写入用户消息
    后端->>后端: 意图分类（闲聊则跳过检索）
    后端->>检索: 向量化问题 → VDB搜索 → MySQL回查
    检索-->>后端: Top-5 检索片段 + 引用元数据
    后端->>后端: 分段构建 Prompt
    后端-->>前端: SSE: metadata {citations, model, intent}
    后端->>LLM: Chat Completions (stream=true)
    LLM-->>后端: token 1
    后端-->>前端: SSE: delta {content: "根据"}
    LLM-->>后端: token 2
    后端-->>前端: SSE: delta {content: "退货"}
    LLM-->>后端: token N (finish)
    后端->>后端: LLM 生成追问建议
    后端->>DB: 写助手消息+引用+intent+用量 → 提交事务
    后端-->>前端: SSE: done {message_uuid, usage, intent, suggestions}
    前端->>前端: 渲染完整回答 + 引用面板 + 追问建议

    Note over 用户,DB: === 提交反馈 ===
    用户->>前端: 点赞/踩 + 分类 + 文字反馈
    前端->>后端: POST /messages/{uuid}/feedback
    后端->>DB: 写入 feedback 记录
    后端-->>前端: 反馈已记录
```

## 用户端流程

1. **注册/登录**：邮箱 + 密码注册，获取 JWT token
2. **创建会话**：在工作台创建新的对话会话
3. **管理知识库**：创建多个知识库用于隔离不同业务域的文档
4. **上传知识库**：选择知识库后上传 `.txt`、`.md`、`.pdf` 文档，系统自动解析并向量化
5. **发起提问**：在会话中输入问题（不超过 500 字），接收 AI 流式回答
6. **查看引用**：点击回答中的 `[C1]` 等引用标记查看知识来源原文
7. **提交反馈**：对回答点赞/踩，选择分类（有帮助/不正确/缺少引用等）
8. **历史回顾**：查看历史会话列表和完整对话记录

## 检索为空流程

当用户提问在知识库中找不到匹配内容时：

1. `PromptBuilder` 在 Prompt 中标记 `检索状态：EMPTY`
2. LLM 被告知知识库不包含该答案，不得编造
3. LLM 回复引导用户提供更多细节或联系人工客服
4. 前端展示兜底话术，不展示引用面板

## 知识库删除流程

1. 管理员在前端点击删除某个知识文档
2. 后端 → Chroma 向量库：删除该文档所有 chunk 的向量记录
3. 后端 → MySQL：软删除（`deleted_at` 标记）document 和 chunks 行
4. 本地文件保留用于审计
5. 被删除文档从后续检索中排除

## 管理员流程

管理员（`123@qq.com` / `12345678`）可访问 `/admin` 后台面板：

- **会话管理**：查看全量用户的会话列表，点击查看会话详情和完整消息
- **反馈统计**：查看总体评分分布、分类统计（helpful / not_helpful / incorrect / unsafe / missing_citation / other）
- **用量统计**：查看日均问答量折线图、token 消耗统计
- **数据导出**：将会话记录导出为 CSV
- **知识库管理**：跨用户管理所有知识文档

管理员账号初始化：

```bash
cd backend
python -m database.init.seed
```

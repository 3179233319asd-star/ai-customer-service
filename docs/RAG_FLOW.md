# RAG 链路速查

> 完整架构设计和设计决策讨论见 `docs/AI_ARCHITECTURE.md`

## 文档摄入速览

```
上传文件 → 校验(扩展名/大小/SHA256去重) → 本地存储
→ DocumentParser 提取文本 → TextChunker 重叠切分(800+120)
→ 写入 knowledge_chunks → 批量 Embedding → Chroma 写入
→ 更新 vector_id → 标记 ready
```

## 知识检索速览

```
用户问题 → 向量化 → Chroma 相似搜索 → 相似度阈值过滤(≥0.35)
→ MySQL 回查(用户+文档状态校验) → Top-K(5)排序 → 返回 RetrievalItem[]
```

## 非流式问答速览

```
POST /chat → 配额检查 → 写用户消息
→ 意图分类 → 检索（闲聊跳过） → 构建Prompt → LLM生成
→ 生成suggestions → 写助手消息(含citations/token/intent/retrieval_snapshot)
→ 更新会话时间 → 提交事务 → 返回JSON
```

## SSE 流式问答速览

```
POST /chat/stream → 配额检查 → 写用户消息
→ 意图分类 → 检索（闲聊跳过） → 构建Prompt
→ SSE: metadata{citations, intent} → delta{content} ×N
→ LLM生成suggestions → 写助手消息+intent
→ SSE: done{usage, intent, suggestions}
→ 中途失败：回滚事务
```

## 关键配置参数

| 参数 | 值 | 说明 |
|------|-----|------|
| `RAG_TOP_K` | 5 | 返回最相关片段数 |
| `RAG_SIMILARITY_THRESHOLD` | 0.35 | 最低相似度阈值 |
| `RAG_MAX_CONTEXT_TOKENS` | 6000 | 检索上下文 token 上限 |
| `RAG_HISTORY_TURNS` | 6 | 携带最近对话轮数 |
| `RAG_CHUNK_SIZE` | 800 | 文本切分块大小 |
| `RAG_CHUNK_OVERLAP` | 120 | 块间重叠字符数 |
| `RAG_ROUTE_TOP_K` | 3 | 知识库路由返回数量 |
| `RAG_ROUTE_THRESHOLD` | 0.3 | 知识库路由相似度阈值 |

# AI 架构设计

## RAG 整体架构概览

本项目基于 RAG（检索增强生成）架构，手动实现了从文档摄入、向量检索、Prompt 构建到 LLM 流式生成的完整链路，未使用 LangChain 等高层框架封装核心逻辑。

核心模块分工：

| 模块 | 文件 | 职责 |
|------|------|------|
| 文档解析 | `ai/parsers/document_parser.py` | 提取 txt/md/pdf 文件文本 |
| 文本切分 | `ai/chunking/text_chunker.py` | 将长文本切分为重叠段落，保留 Markdown 标题元数据 |
| 向量化 | `ai/embeddings/` | 批量文本 Embedding，支持 OpenAI-compatible 和火山引擎多模态接口 |
| 向量存储 | `ai/vector_store/` | Chroma 向量库适配器，支持内存模式用于测试；每个知识库对应独立 collection |
| 知识检索 | `ai/retrieval/retriever.py` | 向量搜索 + MySQL 用户隔离校验 + 相似度过滤 |
| Prompt 构建 | `ai/prompts/prompt_builder.py` | 分段组装 System/Business/Context/History/User Prompt |
| 意图识别 | `ai/intent/classifier.py` | 问答前进行意图分类（闲聊/售后等），闲聊类跳过检索 |
| LLM 调用 | `ai/llm/` | 封装 OpenAI-compatible Chat Completions API，支持流式和非流式 |
| 回答编排 | `services/rag_answer_service.py` | 串联意图识别→检索→Prompt→LLM→suggestions，输出回答或 SSE 事件流 |
| 对话服务 | `services/chat_service.py` | 会话级事务编排：配额检查、消息持久化、intent 存储、用量统计 |
| 知识库管理 | `services/knowledge_base_service.py` | 知识库 CRUD、默认知识库自动创建、文档计数修复 |

---

## RAG 核心链路（Mermaid 流程图）

```mermaid
flowchart TD
    A[用户提问] --> B{输入验证}
    B -->|空白/超长| B1[返回 422 错误]
    B -->|通过| C{每日配额检查}
    C -->|超限| C1[返回 429 限流]
    C -->|通过| D[加载最近 N 轮历史消息]
    D --> E[持久化用户消息]
    E --> F{意图分类}
    F -->|闲聊/跳过检索| F1[检索空结果]
    F -->|正常提问| G[向量化用户问题]
    G --> H[向量数据库相似性搜索]
    H --> I{相似度阈值过滤}
    I -->|低于阈值| I1[标记检索空结果]
    I -->|通过| J[MySQL 回查：确认 chunk 归属当前用户<br/>且文档状态为 ready，未被删除]
    J --> K[Top-K 排序，构建引用元数据]
    K --> L[Prompt 构建]
    F1 --> L
    I1 --> L
    L --> M{调用 LLM}
    M -->|非流式| N1[生成完整回答]
    M -->|流式 SSE| N2[逐 token 生成]
    N1 --> O[LLM 生成追问建议]
    N2 --> P[SSE delta 事件逐字推送前端]
    P --> Q[汇总文本 → LLM 生成追问建议]
    Q --> R[SSE done 事件<br/>含意图 + 追问建议]
    O --> S[持久化助手消息（含引用、token 用量、意图）]
    R --> S
    S --> T[更新会话时间 + 日用量计数]
    T --> U[返回回答给用户]
```

---

## 文档摄入流程

```mermaid
flowchart LR
    A[上传文档] --> B[验证：扩展名 + 大小 + 非空]
    B --> C[计算 SHA-256 内容哈希]
    C --> D{该用户已有相同哈希?}
    D -->|是| D1[返回 409 重复]
    D -->|否| E[解析目标知识库<br/>未指定则使用默认知识库]
    E --> F[存储至本地文件系统]
    F --> G[创建 knowledge_documents 行 → 状态: 解析中]
    G --> H[DocumentParser 提取文本]
    H -->|失败| H1[标记失败 + 记录错误信息]
    H -->|成功| I[TextChunker 重叠切分<br/>保留 Markdown 标题元数据]
    I --> J[写入 knowledge_chunks 行]
    J --> K[标记文档已解析]
    K --> L[批量 Embedding 向量化]
    L -->|失败| L1[保留分块 → 标记文档失败]
    L -->|成功| M[Chroma 向量库写入<br/>集合名称 = 知识库 collection_name]
    M -->|失败| M1[保留分块 → 标记文档失败]
    M -->|成功| N[更新分块 vector_id<br/>标记文档就绪 → 增加知识库文档计数]
```

### 关键设计决策

- **为什么手动实现而非使用 LangChain？** 文档摄入链路（解析→切分→向量化→写入）每一步都有明确的业务边界（用户隔离、去重、状态流转、错误审计），手动实现能更精细地控制错误处理和事务回滚。LangChain 的高度抽象会隐藏这些关键控制点。
- **为什么用重叠切分？** 配置 `RAG_CHUNK_SIZE=800`、`RAG_CHUNK_OVERLAP=120`，15% 重叠确保跨块边界的关键信息不会被截断。
- **为什么存储 content_hash？** 支持字节级去重，同一用户重复上传相同内容文档时直接拒绝，避免浪费 Embedding 资源。

---

## Prompt 模板设计

### System Prompt

```
你是一个专业的企业客服助手。你的回答必须基于提供的知识库内容，不得编造信息。
如果知识库中没有相关答案，请明确告知用户并引导其联系人工客服。
回答时请引用知识来源，格式为 [C1]、[C2]。
```

### 分段 Prompt 组装

`PromptBuilder` 将不同信息源分段组装为结构化 Prompt，避免信息混杂导致模型混淆：

| 段落 | 内容 | 说明 |
|------|------|------|
| **System Prompt** | 系统角色指令 + 回答约束 | 定义助手身份、禁止编造、引用格式要求 |
| **Business Prompt** | 业务规则（检索为空、上下文溢出等） | 动态注入，根据检索结果状态切换 |
| **Retrieved Context** | 向量检索到的知识片段 | 格式化为 `[C1] 文档名 · 章节名\n内容...` |
| **Conversation History** | 最近 N 轮对话历史 | 格式化为 `用户: xxx\n助手: xxx` |
| **User Input** | 当前用户问题 | 保持原始提问，不做改写 |

### 关键 Prompt 策略

**检索为空时**：
```
检索状态：EMPTY
知识库中未找到与用户问题相关的信息。请如实告知用户当前知识库无法回答此问题，
建议用户：1) 提供更多细节重新提问 2) 联系人工客服获取帮助。
严禁在无检索结果时编造答案。
```

**检索上下文超长时**：
```
注意：检索结果已超出 token 限制，部分内容被截断（保留前 N 条，已标记截断位置）。
仅基于可见的检索内容回答，不要推测被截断部分的信息。
```

**反幻觉规则**：
```
回答规则：
1. 只使用上述"知识库检索结果"中提供的信息回答问题
2. 每条陈述后标注引用编号 [C1]、[C2] 等
3. 如果检索结果之间出现矛盾，请指出矛盾并列出双方观点，不要自行判断
4. 不要使用知识库以外的知识，不要编造任何事实、数字或政策
5. 如果问题涉及多个知识点，请分别引用各自的来源
```

---

## 向量检索策略

### 参数配置与设计思路

| 参数 | 默认值 | 为什么这样设置 |
|------|--------|----------------|
| `RAG_TOP_K=5` | 返回 5 条最相关片段 | 平衡覆盖面和上下文长度：太少可能遗漏关键信息，太多会稀释注意力。5条是客服场景的经验值 |
| `RAG_SIMILARITY_THRESHOLD=0.35` | 相似度 ≥ 0.35 才采纳 | 设置较低以避免漏检（recall 优先），同时通过 MySQL 用户隔离二次过滤保证 precision |
| `RAG_MAX_CONTEXT_TOKENS=6000` | 检索上下文上限 6000 tokens | 结合 `LLM_MAX_TOKENS=2048` 和模型上下文窗口（DeepSeek 128K），保留充足空间给历史消息 |
| `RAG_HISTORY_TURNS=6` | 携带最近 6 轮对话 | 覆盖典型的多轮追问场景，超过 6 轮的历史上下文收益递减 |

### 检索策略选型说明

- **为什么选择向量检索而非关键词检索？** 客服场景中用户表达方式多样，同一问题可能有多种问法（如"退货"vs"想退掉"）。向量语义检索能捕获同义表达，而关键词匹配容易遗漏。
- **为什么需要 MySQL 二次校验？** 向量数据库可能因为删除延迟、索引不一致等原因返回已删除文档的向量。通过 MySQL 关联查 `knowledge_chunks` + `knowledge_documents` 确认 `deleted_at IS NULL AND status = 'ready'`，确保检索结果的安全性。
- **为什么不采用混合检索（Hybrid Search）？** 当前文档规模（2000-5000 字测试数据）下纯向量检索已足够。若未来知识库达到数十万条级别，可引入 BM25 + 向量的混合检索，通过 RRF（Reciprocal Rank Fusion）融合排序。

---

## AI 特有问题处理策略

### 1. 检索为空（Empty Retrieval）

```
场景：用户提问在知识库中找不到任何相关内容
策略：
  - PromptBuilder 在 Business Prompt 中注入 "检索状态：EMPTY"
  - 指导 LLM 明确告知用户"知识库暂无相关答案"并提供替代建议
  - 严禁 LLM 在无检索结果时编造答案
  - 前端空状态展示引导用户上传更多知识文档
```

### 2. 上下文超长（Context Overflow）

```
场景：检索结果拼接后超 RAG_MAX_CONTEXT_TOKENS
策略：
  - PromptBuilder 按相似度从高到低截断，标记超出部分
  - Prompt 中显式告知 LLM "部分内容已截断，不要推测"
  - 避免 LLM 自行推断被截断内容的含义
  - 可根据 LLM 的上下文窗口动态调整（DeepSeek 支持 128K）
```

### 3. LLM 幻觉（Hallucination）

```
场景：LLM 编造知识库中没有的信息
策略：
  - System Prompt 明确要求"只基于提供的知识库内容回答"
  - 每条陈述要求附 [C1] 引用标注
  - 引用标注可被用户点击验证原文，形成反馈闭环
  - 检索结果出现矛盾时，要求 LLM 列出双方观点而非自行裁断
  - 通过 feedback 收集用户报告的不准确回答，持续优化 Prompt
```

### 4. 用户隔离

```
场景：用户 A 上传的知识库文档不应被用户 B 的提问检索到
策略：
  - 向量库按知识库 collection_name 隔离，每个知识库对应独立的 Chroma collection
  - 向量检索后，通过 knowledge_chunks JOIN knowledge_documents JOIN knowledge_bases 回查 MySQL
  - 过滤条件：kb.user_id = current_user AND document.deleted_at IS NULL AND document.status = 'ready'
  - 向量库仅做语义匹配，权限控制完全在 MySQL 层实现
```

---

## 流式输出架构（SSE）

```mermaid
sequenceDiagram
    participant F as 前端 (Vue3)
    participant B as 后端 (FastAPI)
    participant R as 检索模块
    participant L as LLM API
    participant D as MySQL

    F->>B: POST /chat/stream (SSE)
    B->>B: JWT 鉴权 + 参数校验
    B->>B: 每日配额检查
    B->>D: 写入用户消息
    B->>I: 意图分类
    I-->>B: IntentResult (闲聊则跳过检索)
    B->>R: 检索相关知识片段
    R-->>B: 返回 RetrievalSnapshot
    B->>B: 构建 Prompt
    B-->>F: event: metadata {citations, model, intent, retrieval_snapshot}
    B->>L: 流式 Chat Completions
    L-->>B: chunk 1
    B-->>F: event: delta {content}
    L-->>B: chunk 2
    B-->>F: event: delta {content}
    L-->>B: chunk N (finish)
    B->>L: 生成追问建议
    L-->>B: 追问建议列表
    B->>D: 持久化助手消息 + 意图 + 更新用量
    B-->>F: event: done {message_uuid, usage, intent, suggestions}
```

### SSE 事件类型

| 事件 | 说明 | 触发时机 |
|------|------|----------|
| `metadata` | 模型名、引用列表、检索快照、用户消息 UUID、意图分类结果 | 检索和 Prompt 构建完成后 |
| `delta` | 助手回答片段 | LLM 每输出一个 token |
| `heartbeat` | 心跳保活（15s 间隔） | 长回答时防止连接超时 |
| `done` | 最终消息 UUID、token 用量、finish_reason、citations、retrieval_snapshot、intent、suggestions | 消息持久化并提交事务后 |
| `error` | 错误码和描述 | 任何环节失败时，事务回滚 |

### 错误与回滚策略

失败的流式请求会回滚事务：不保留无回答的用户消息。具体回滚条件包括：

- 检索失败（向量库不可用）
- LLM 超时或 API 错误
- 客户端断开连接
- 数据库写入失败

成功流式请求在 `done` 事件前完成事务提交，确保即使后续连接断开，回答也已被持久化。

---

## 意图识别（已实现）

在调用 LLM 前，通过 `IntentClassifier`（`ai/intent/classifier.py`）对用户问题进行意图分类。分类器通过 LLM 调用完成，支持以下类别：

| 意图 | 示例 |
|------|------|
| 产品咨询 | "这个产品的尺寸是多少" |
| 售后问题 | "我买的商品有问题，怎么退货" |
| 投诉 | "你们的服务太差了" |
| 闲聊 | "今天天气怎么样" |

意图分类结果会影响后续流程：
- **闲聊类意图**默认跳过 RAG 检索，直接由 LLM 回答，减少不必要的向量搜索开销。
- 意图结果以 JSON 存入 `messages.metadata` 字段，同时通过 SSE `metadata` 和 `done` 事件回传前端。
- Business Prompt 中动态注入意图相关的引导指令。

## Follow-up Suggestions（已实现）

每次回答生成后，`RagAnswerService` 会额外调用一次 LLM（低 temperature），基于最近对话历史生成 2-3 条追问建议：

- Suggestions 在 SSE `done` 事件中作为 `suggestions` 字段返回。
- 非流式回答的 `RagAnswerResult` 同样包含 `suggestions` 字段。
- 生成失败（如 LLM 超时）时静默降级，返回空数组。

---

## 设计决策总结

| 决策 | 选择 | 原因 |
|------|------|------|
| RAG 框架 | 手动实现 | 精细控制错误处理、事务、用户隔离，避免 LangChain 黑盒 |
| 文本切分 | 重叠切分 800/120 | 15% 重叠保证跨边界信息不丢失 |
| 向量化 | OpenAI-compatible 接口 | 灵活切换模型，避免供应商锁定 |
| 向量库 | Chroma（本地文件模式） | 零运维成本，适合演示和小规模部署 |
| 流式输出 | SSE | 协议简单、浏览器原生支持、比 WebSocket 更适合单向推送 |
| Prompt 策略 | 分段组装 + 显式检索状态标记 | 让 LLM 明确知道哪些信息来自知识库、哪些缺失 |
| 用户隔离 | 向量搜索 + MySQL 二次校验 | 向量库不存储权限信息，权限由业务层控制 |

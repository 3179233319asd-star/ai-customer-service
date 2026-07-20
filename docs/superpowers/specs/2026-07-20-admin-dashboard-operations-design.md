# 管理后台运营可用版优化设计

## 背景

当前管理后台已经具备概览统计、会话列表、会话详情、CSV 导出和知识库入口，但还存在三类影响运营使用的问题：

- 页面和导出文案中出现中文乱码，降低可读性和可信度。
- 会话列表只能分页浏览，缺少搜索、筛选、排序等审计常用能力。
- 概览指标以原始计数为主，缺少快捷时间范围和错误率、反馈覆盖率等派生判断。

本轮优化目标是把管理后台提升为可日常使用的运营与审计工作台，同时保持改动范围可控。

## 目标

1. 修复管理后台可见中文乱码和基础交互不顺问题。
2. 提升管理员定位会话、审计对话、查看反馈的效率。
3. 让概览页更容易判断使用趋势和风险指标。

## 非目标

- 不建设完整 BI 报表系统。
- 不新增复杂权限模型或管理员角色分层。
- 不重构知识库管理模块，只保持现有嵌入入口可用。
- 不引入新的前端 UI 框架或图表库。

## 方案概览

采用“运营可用版”方案，在现有前后端结构上增量优化：

- 前端继续以 `AdminDashboardView.vue` 为主页面，复用现有共享组件和设计令牌。
- 后端扩展 `/admin/sessions` 查询能力，支持关键词、状态、评分、排序等参数。
- 现有 `/admin/usage`、`/admin/usage/daily`、`/admin/feedback/stats` 保留，前端基于已有字段计算派生指标。
- CSV 导出继续使用独立接口，文案和文件名修正为可读中文。

## 可用性修复

### 中文文案

修复以下区域的中文乱码：

- 管理页标题、副标题、Tab、筛选栏、按钮、空态、错误态、列表字段、详情弹层。
- 前端 CSV 导出错误提示和下载文件名。
- 后端 CSV 表头。
- 全局样式注释中已乱码的装饰性注释。

### 交互状态

- 日期筛选保留起止日期输入，并新增快捷范围：近 7 天、近 30 天、本月。
- 日期范围非法时禁用应用按钮或显示明确提示。
- 重新加载按钮用于概览和会话列表。
- 详情弹层支持 `Esc` 关闭，并保持点击遮罩关闭。
- 列表行使用按钮语义或键盘可触达交互，提升可访问性。

### 响应式

- 小屏下 Tab 横向滚动保持可用。
- 会话列表在小屏下改为上下堆叠，隐藏次要字段但保留关键信息。
- 详情弹层在移动端接近全屏，避免内容被压缩。

## 会话审计效率

### 列表查询

`GET /admin/sessions` 增加可选查询参数：

- `q`: 按会话标题、用户邮箱、用户姓名搜索。
- `status`: 按会话状态筛选，支持 `active`、`closed`、`archived`。
- `min_rating`: 只显示平均评分不低于该值的会话。
- `sort`: 排序字段，支持 `last_message_at`、`created_at`、`message_count`、`average_rating`。
- `order`: `asc` 或 `desc`。

默认行为保持兼容：不传新参数时仍按现有默认顺序分页返回。

### 列表 UI

- 在会话 Tab 顶部新增筛选工具栏：搜索框、状态下拉、评分下拉、排序下拉、刷新按钮、导出按钮。
- 搜索输入使用显式“搜索/清空”动作，避免每个字符都请求后端。
- 筛选变化后重置到第一页。
- 列表顶部显示当前结果数和总数。

### 详情审计

详情弹层增加审计摘要：

- 会话所有者、邮箱、状态、创建时间、最近消息时间。
- 消息数、反馈数、平均评分、Prompt Token、Completion Token 总量。
- 消息气泡显示角色、时间、模型、Token 和完成原因。
- 每条消息提供复制按钮，复制成功后使用 Toast 提示。

## 数据概览分析

### 快捷日期

概览页提供以下快捷范围：

- 近 7 天
- 近 30 天
- 本月

选择快捷范围后同步更新起止日期，并重新加载用量和每日趋势。

### 派生指标

前端基于现有数据计算：

- LLM 错误率 = `llm_error_count / llm_request_count`
- 平均每活跃用户消息数 = `message_count / unique_users`
- 助手回复占比 = `assistant_message_count / message_count`
- 反馈覆盖率 = `feedbackStats.total / assistant_message_count`

当分母为 0 时展示 `-`，避免误导性 0%。

### 风险提示

- LLM 错误率大于 5% 时标记为风险。
- 反馈覆盖率低于 5% 且助手回复数大于 0 时标记为样本不足。
- 概览页增加简短的“运营提示”区，只展示可计算出的风险或健康状态。

## 后端设计

### Repository

在 `SessionRepository.list_all` 上扩展可选参数，构建条件查询：

- 使用 SQLAlchemy 条件表达式，不拼接 SQL 字符串。
- 搜索条件覆盖会话标题、用户邮箱、用户姓名。
- 评分筛选需要关联反馈聚合结果；如果实现复杂度过高，可先在列表聚合子查询中完成。
- 排序字段必须白名单映射，未知字段回退到默认排序。

### Service

`AdminService.list_sessions` 接收并传递查询条件。继续返回 `AdminSessionListPayload`，避免前端类型大改。

详情接口可在不改变响应结构的前提下，由前端根据 `messages` 汇总 Token；如果后端已有反馈统计在 summary 中，则复用。

### API

`/admin/sessions` 增加查询参数校验：

- `q`: 最长 100 字符。
- `status`: 枚举或空。
- `min_rating`: 1 到 5。
- `sort`: 白名单。
- `order`: `asc` 或 `desc`。

## 前端设计

### API 类型

新增 `AdminSessionListParams` 类型，并让 `listSessions` 接收对象参数：

```ts
interface AdminSessionListParams {
  offset?: number
  limit?: number
  q?: string
  status?: string
  minRating?: number
  sort?: string
  order?: 'asc' | 'desc'
}
```

保留调用方默认值，减少迁移成本。

### 管理页状态

新增状态：

- `sessionQuery`
- `sessionStatus`
- `sessionMinRating`
- `sessionSort`
- `sessionOrder`
- `dateRangePreset`

新增计算属性：

- `currentPage`
- `totalPages`
- `selectedSessionTokenTotals`
- `overviewInsights`
- `derivedUsageMetrics`

### 组件边界

本轮不拆分大组件，除非测试或维护需要。可以先在 `AdminDashboardView.vue` 内完成，保持交付集中；后续如果管理页继续扩展，再拆出 `SessionAuditToolbar`、`SessionDetailDrawer`、`OverviewInsightPanel`。

## 测试设计

### 后端

在 `backend/tests/test_admin_module.py` 增加：

- 会话列表支持关键词搜索。
- 会话列表支持状态筛选。
- 会话列表支持排序。
- 非法排序字段不会破坏接口，或按 API 约束返回验证错误。

### 前端

优先增加针对 API 参数构建和关键 UI 行为的测试：

- `frontend/src/api/admin.ts` 能正确构造查询参数。
- 管理页会话筛选会重置分页并调用列表接口。
- 派生指标在分母为 0 时展示 `-`。

如现有测试环境不便挂载完整管理页，可先覆盖 API 层和抽出的纯函数。

## 验收标准

- 管理页中文文案不再出现可见乱码。
- 管理员可以按关键词、状态、评分和排序定位会话。
- 会话详情能展示审计摘要，并支持复制消息内容。
- 概览页支持快捷日期范围，并展示错误率、反馈覆盖率等派生指标。
- 后端和前端相关测试通过，构建或类型检查通过。

## 风险与缓解

- 工作区已有大量未提交改动：只修改管理后台相关文件，提交时只纳入本轮新增或修改文件。
- SQL 聚合排序可能影响查询复杂度：字段白名单并优先用现有聚合逻辑，必要时分阶段实现评分筛选。
- 管理页单文件继续变大：本轮以可控交付为先，明显复用的逻辑抽成纯函数，后续再拆组件。

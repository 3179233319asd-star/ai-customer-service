# Admin Dashboard Operations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Improve the admin dashboard so admins can read it, filter and audit sessions efficiently, and understand core usage health at a glance.

**Architecture:** Extend the existing FastAPI admin sessions endpoint with safe query parameters, keep the response shape compatible, and calculate overview insights in focused frontend utilities. Update the existing Vue admin page in place while extracting small pure helpers where tests benefit from stable boundaries.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, Pydantic, Vue 3, TypeScript, Pinia, Vitest, pytest.

## Global Constraints

- Do not build a full BI reporting system.
- Do not add a new frontend UI framework or charting library.
- Do not change the admin response envelope shape.
- Only modify admin dashboard related files and targeted shared text/style files.
- Use SQLAlchemy expressions and whitelist maps for query filters and sorting.
- Follow TDD: write each behavior test first, verify it fails, then implement.

---

## File Structure

- Modify `backend/app/api/v1/endpoints/admin.py`: accept and validate session list query parameters.
- Modify `backend/app/services/admin_service.py`: pass query parameters into the repository and keep payload assembly compatible.
- Modify `backend/app/repositories/session_repository.py`: implement safe search, status filtering, rating filtering, message-count sorting, rating sorting, and default ordering.
- Modify `backend/app/services/admin_service.py`: fix CSV headers and row unpacking to match the repository export shape.
- Modify `backend/tests/test_admin_module.py`: cover admin session search, status filtering, sorting, and CSV export text.
- Modify `frontend/src/types/admin.ts`: add `AdminSessionListParams`.
- Modify `frontend/src/api/admin.ts`: build query strings from object params and fix CSV download copy.
- Create `frontend/src/utils/adminMetrics.ts`: pure helpers for derived usage metrics, date presets, insight messages, and session detail token totals.
- Create `frontend/tests/unit/admin-api.spec.ts`: cover admin API query construction.
- Create `frontend/tests/unit/admin-metrics.spec.ts`: cover derived metrics and date presets.
- Modify `frontend/src/views/admin/AdminDashboardView.vue`: fix Chinese copy, add overview presets/insights, session filter toolbar, detail audit summary, copy buttons, keyboard close, and responsive polish.
- Modify `frontend/src/styles/base.css`: repair corrupted Chinese comments only.

## Task 1: Backend Session Query and CSV Text

**Files:**
- Modify: `backend/app/api/v1/endpoints/admin.py`
- Modify: `backend/app/services/admin_service.py`
- Modify: `backend/app/repositories/session_repository.py`
- Test: `backend/tests/test_admin_module.py`

**Interfaces:**
- Consumes: existing `AdminService.list_sessions(limit: int, offset: int)`.
- Produces: `AdminService.list_sessions(limit: int, offset: int, q: str | None = None, status: str | None = None, min_rating: int | None = None, sort: str = "last_message_at", order: str = "desc") -> AdminSessionListPayload`.
- Produces: `SessionRepository.list_all(limit: int, offset: int, q: str | None = None, status: str | None = None, min_rating: int | None = None, sort: str = "last_message_at", order: str = "desc") -> tuple[list[tuple[ConversationSession, User]], int]`.

- [ ] **Step 1: Write failing backend tests**

Add these tests to `backend/tests/test_admin_module.py`:

```python
def test_admin_session_list_supports_keyword_search(client: TestClient) -> None:
    admin = register_admin_user(client, email="search-admin@example.com")
    user = register_user(client, email="vip-customer@example.com")
    other = register_user(client, email="other-customer@example.com")
    client.post("/api/v1/sessions", headers=auth_headers(user["access_token"]), json={"title": "Refund escalation"})
    client.post("/api/v1/sessions", headers=auth_headers(other["access_token"]), json={"title": "Shipping question"})

    response = client.get(
        "/api/v1/admin/sessions?q=refund",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["sessions"][0]["title"] == "Refund escalation"


def test_admin_session_list_supports_status_filter(client: TestClient) -> None:
    admin = register_admin_user(client, email="status-admin@example.com")
    user = register_user(client, email="status-user@example.com")
    active_resp = client.post("/api/v1/sessions", headers=auth_headers(user["access_token"]), json={"title": "Active session"})
    closed_resp = client.post("/api/v1/sessions", headers=auth_headers(user["access_token"]), json={"title": "Closed session"})
    closed_uuid = closed_resp.json()["data"]["session"]["uuid"]

    async def close_session() -> None:
        from app.api.deps import get_db_session as gds
        from app.models.session import ConversationSession
        from sqlalchemy import update

        override = client.app.dependency_overrides[gds]
        async for session in override():
            await session.execute(
                update(ConversationSession)
                .where(ConversationSession.uuid == closed_uuid)
                .values(status="closed")
            )
            await session.commit()
            break

    asyncio.run(close_session())
    assert active_resp.status_code == 201

    response = client.get(
        "/api/v1/admin/sessions?status=closed",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["sessions"][0]["title"] == "Closed session"


def test_admin_session_list_supports_message_count_sort(client: TestClient) -> None:
    admin = register_admin_user(client, email="sort-admin@example.com")
    user = register_user(client, email="sort-user@example.com")
    short_resp = client.post("/api/v1/sessions", headers=auth_headers(user["access_token"]), json={"title": "Short"})
    long_resp = client.post("/api/v1/sessions", headers=auth_headers(user["access_token"]), json={"title": "Long"})
    long_uuid = long_resp.json()["data"]["session"]["uuid"]
    client.post(f"/api/v1/sessions/{long_uuid}/chat", headers=auth_headers(user["access_token"]), json={"content": "Hello"})
    assert short_resp.status_code == 201

    response = client.get(
        "/api/v1/admin/sessions?sort=message_count&order=desc",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    sessions = response.json()["data"]["sessions"]
    assert sessions[0]["title"] == "Long"
    assert sessions[0]["message_count"] > sessions[-1]["message_count"]


def test_admin_sessions_export_uses_readable_chinese_headers(client: TestClient) -> None:
    admin = register_admin_user(client, email="csv-admin@example.com")

    response = client.get(
        "/api/v1/admin/sessions/export",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    assert "会话UUID" in response.text
    assert "消息内容" in response.text
```

- [ ] **Step 2: Run backend tests to verify RED**

Run: `python -m pytest backend/tests/test_admin_module.py -q`

Expected: at least the new search/status/sort tests fail because query parameters are not implemented, and the CSV header test fails because headers are corrupted.

- [ ] **Step 3: Implement backend query parameters**

Use this shape in `backend/app/api/v1/endpoints/admin.py`:

```python
q: str | None = Query(default=None, max_length=100),
status: str | None = Query(default=None, pattern="^(active|closed|archived)$"),
min_rating: int | None = Query(default=None, ge=1, le=5),
sort: str = Query(default="last_message_at", pattern="^(last_message_at|created_at|message_count|average_rating)$"),
order: str = Query(default="desc", pattern="^(asc|desc)$"),
```

Pass all parameters into `admin_service.list_sessions(...)`.

In `backend/app/services/admin_service.py`, extend the method signature and call `self.sessions.list_all(...)` with those parameters.

In `backend/app/repositories/session_repository.py`, add imports:

```python
from sqlalchemy import asc, desc, func, or_, select
```

Build message and feedback aggregate subqueries inside `list_all`:

```python
message_counts = (
    select(Message.session_id.label("session_id"), func.count(Message.id).label("message_count"))
    .group_by(Message.session_id)
    .subquery()
)
feedback_stats = (
    select(
        Message.session_id.label("session_id"),
        func.avg(Feedback.rating).label("average_rating"),
    )
    .join(Feedback, Feedback.message_id == Message.id)
    .group_by(Message.session_id)
    .subquery()
)
```

Apply filters with SQLAlchemy expressions:

```python
conditions = [ConversationSession.deleted_at.is_(None)]
if q:
    pattern = f"%{q.strip()}%"
    conditions.append(or_(ConversationSession.title.ilike(pattern), User.email.ilike(pattern), User.full_name.ilike(pattern)))
if status:
    conditions.append(ConversationSession.status == status)
if min_rating is not None:
    conditions.append(feedback_stats.c.average_rating >= min_rating)
```

Use a whitelist for sort fields:

```python
sort_timestamp = func.coalesce(ConversationSession.last_message_at, ConversationSession.created_at)
sort_columns = {
    "last_message_at": sort_timestamp,
    "created_at": ConversationSession.created_at,
    "message_count": func.coalesce(message_counts.c.message_count, 0),
    "average_rating": func.coalesce(feedback_stats.c.average_rating, 0),
}
sort_column = sort_columns.get(sort, sort_timestamp)
direction = asc if order == "asc" else desc
```

Run the count query and row query from the same joined base:

```python
base = (
    select(ConversationSession.id)
    .join(User, ConversationSession.user_id == User.id)
    .outerjoin(message_counts, message_counts.c.session_id == ConversationSession.id)
    .outerjoin(feedback_stats, feedback_stats.c.session_id == ConversationSession.id)
    .where(*conditions)
)
```

Use a subquery for total count and a compatible row query that returns `(ConversationSession, User)`.

Fix CSV headers in `export_sessions_csv`:

```python
writer.writerow([
    "会话UUID", "会话标题", "用户名称", "用户邮箱",
    "会话状态", "消息角色", "消息内容",
    "模型名称", "Prompt Tokens", "Completion Tokens",
    "消息时间", "会话创建时间",
])
```

Loop as `for conv, user, msg, _feedback in rows:`.

- [ ] **Step 4: Run backend tests to verify GREEN**

Run: `python -m pytest backend/tests/test_admin_module.py -q`

Expected: all admin module tests pass.

## Task 2: Frontend Admin API and Metrics Helpers

**Files:**
- Modify: `frontend/src/types/admin.ts`
- Modify: `frontend/src/api/admin.ts`
- Create: `frontend/src/utils/adminMetrics.ts`
- Test: `frontend/tests/unit/admin-api.spec.ts`
- Test: `frontend/tests/unit/admin-metrics.spec.ts`

**Interfaces:**
- Produces: `AdminSessionListParams`.
- Produces: `listSessions(params?: AdminSessionListParams): Promise<AdminSessionListPayload>`.
- Produces: `calculateDerivedUsageMetrics(usage: AdminUsageStats | null, feedback: AdminFeedbackStats | null): DerivedUsageMetrics`.
- Produces: `getDateRangePreset(preset: DateRangePreset, now?: Date): { from: string; to: string }`.
- Produces: `buildOverviewInsights(metrics: DerivedUsageMetrics, usage: AdminUsageStats | null): OverviewInsight[]`.
- Produces: `sumSessionMessageTokens(messages: AdminMessageItem[]): { promptTokens: number; completionTokens: number; totalTokens: number }`.

- [ ] **Step 1: Write failing frontend API tests**

Create `frontend/tests/unit/admin-api.spec.ts`:

```ts
import { afterEach, describe, expect, it, vi } from 'vitest'
import { listSessions } from '@/api/admin'

const okResponse = (data: unknown) =>
  new Response(JSON.stringify({
    success: true,
    code: 'OK',
    message: 'Loaded.',
    data,
    trace_id: null,
  }), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('admin api', () => {
  it('builds filtered session list query parameters', async () => {
    const fetchMock = vi.fn().mockResolvedValue(okResponse({ sessions: [], total: 0, limit: 10, offset: 20 }))
    vi.stubGlobal('fetch', fetchMock)

    await listSessions({
      offset: 20,
      limit: 10,
      q: 'refund',
      status: 'closed',
      minRating: 4,
      sort: 'average_rating',
      order: 'asc',
    })

    const [url] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toContain('/admin/sessions?')
    expect(url).toContain('offset=20')
    expect(url).toContain('limit=10')
    expect(url).toContain('q=refund')
    expect(url).toContain('status=closed')
    expect(url).toContain('min_rating=4')
    expect(url).toContain('sort=average_rating')
    expect(url).toContain('order=asc')
  })
})
```

- [ ] **Step 2: Write failing metrics tests**

Create `frontend/tests/unit/admin-metrics.spec.ts`:

```ts
import { describe, expect, it } from 'vitest'
import {
  buildOverviewInsights,
  calculateDerivedUsageMetrics,
  getDateRangePreset,
  sumSessionMessageTokens,
} from '@/utils/adminMetrics'

describe('admin metrics helpers', () => {
  it('formats derived metrics and protects zero denominators', () => {
    expect(calculateDerivedUsageMetrics(null, null).llmErrorRate.display).toBe('-')
    const metrics = calculateDerivedUsageMetrics({
      unique_users: 2,
      message_count: 10,
      assistant_message_count: 4,
      upload_count: 0,
      retrieval_count: 0,
      prompt_tokens: 20,
      completion_tokens: 30,
      embedding_tokens: 0,
      llm_request_count: 5,
      llm_error_count: 1,
    }, {
      total: 1,
      average_rating: 4,
      rating_distribution: {},
      category_counts: {},
    })

    expect(metrics.llmErrorRate.display).toBe('20.0%')
    expect(metrics.messagesPerUser.display).toBe('5.0')
    expect(metrics.feedbackCoverage.display).toBe('25.0%')
  })

  it('builds deterministic date presets', () => {
    const now = new Date('2026-07-20T10:00:00Z')

    expect(getDateRangePreset('last7', now)).toEqual({ from: '2026-07-14', to: '2026-07-20' })
    expect(getDateRangePreset('last30', now)).toEqual({ from: '2026-06-21', to: '2026-07-20' })
    expect(getDateRangePreset('month', now)).toEqual({ from: '2026-07-01', to: '2026-07-20' })
  })

  it('summarizes insight risk states and message tokens', () => {
    const metrics = calculateDerivedUsageMetrics({
      unique_users: 1,
      message_count: 10,
      assistant_message_count: 10,
      upload_count: 0,
      retrieval_count: 0,
      prompt_tokens: 0,
      completion_tokens: 0,
      embedding_tokens: 0,
      llm_request_count: 100,
      llm_error_count: 8,
    }, {
      total: 1,
      average_rating: null,
      rating_distribution: {},
      category_counts: {},
    })

    expect(buildOverviewInsights(metrics).map((item) => item.tone)).toContain('risk')
    expect(sumSessionMessageTokens([
      { uuid: 'm1', role: 'user', content: 'Hi', user_email: null, model_name: null, prompt_tokens: 2, completion_tokens: 0, finish_reason: null, created_at: '2026-07-20T00:00:00Z' },
      { uuid: 'm2', role: 'assistant', content: 'Hello', user_email: null, model_name: 'test', prompt_tokens: 0, completion_tokens: 3, finish_reason: 'stop', created_at: '2026-07-20T00:00:01Z' },
    ])).toEqual({ promptTokens: 2, completionTokens: 3, totalTokens: 5 })
  })
})
```

- [ ] **Step 3: Run frontend unit tests to verify RED**

Run: `cd frontend; npm run test:unit -- tests/unit/admin-api.spec.ts tests/unit/admin-metrics.spec.ts`

Expected: tests fail because `AdminSessionListParams` object API and `adminMetrics` do not exist.

- [ ] **Step 4: Implement frontend API and metrics helpers**

Add to `frontend/src/types/admin.ts`:

```ts
export interface AdminSessionListParams {
  offset?: number
  limit?: number
  q?: string
  status?: string
  minRating?: number
  sort?: string
  order?: 'asc' | 'desc'
}
```

Update `frontend/src/api/admin.ts`:

```ts
export function listSessions(params: AdminSessionListParams = {}): Promise<AdminSessionListPayload> {
  const search = new URLSearchParams({
    offset: String(params.offset ?? 0),
    limit: String(params.limit ?? 20),
  })
  if (params.q?.trim()) search.set('q', params.q.trim())
  if (params.status) search.set('status', params.status)
  if (params.minRating) search.set('min_rating', String(params.minRating))
  if (params.sort) search.set('sort', params.sort)
  if (params.order) search.set('order', params.order)
  return request<AdminSessionListPayload>(`/admin/sessions?${search.toString()}`)
}
```

Create `frontend/src/utils/adminMetrics.ts` with exported types and helpers:

```ts
import type { AdminFeedbackStats, AdminMessageItem, AdminUsageStats } from '@/types/admin'

export type DateRangePreset = 'last7' | 'last30' | 'month'
export type InsightTone = 'healthy' | 'warning' | 'risk'

export interface DisplayMetric {
  label: string
  value: number | null
  display: string
  tone: InsightTone
}

export interface DerivedUsageMetrics {
  llmErrorRate: DisplayMetric
  messagesPerUser: DisplayMetric
  assistantShare: DisplayMetric
  feedbackCoverage: DisplayMetric
}

export interface OverviewInsight {
  title: string
  detail: string
  tone: InsightTone
}

function toDateString(date: Date): string {
  return date.toISOString().slice(0, 10)
}

function percentMetric(label: string, numerator: number, denominator: number, riskAt?: number, warningBelow?: number): DisplayMetric {
  if (denominator === 0) return { label, value: null, display: '-', tone: 'healthy' }
  const value = numerator / denominator
  const tone = riskAt !== undefined && value > riskAt ? 'risk' : warningBelow !== undefined && value < warningBelow ? 'warning' : 'healthy'
  return { label, value, display: `${(value * 100).toFixed(1)}%`, tone }
}

function decimalMetric(label: string, numerator: number, denominator: number): DisplayMetric {
  if (denominator === 0) return { label, value: null, display: '-', tone: 'healthy' }
  const value = numerator / denominator
  return { label, value, display: value.toFixed(1), tone: 'healthy' }
}

export function getDateRangePreset(preset: DateRangePreset, now = new Date()): { from: string; to: string } {
  const end = new Date(now)
  const start = new Date(now)
  if (preset === 'last7') start.setDate(end.getDate() - 6)
  if (preset === 'last30') start.setDate(end.getDate() - 29)
  if (preset === 'month') start.setDate(1)
  return { from: toDateString(start), to: toDateString(end) }
}

export function calculateDerivedUsageMetrics(usage: AdminUsageStats | null, feedback: AdminFeedbackStats | null): DerivedUsageMetrics {
  const empty: AdminUsageStats = {
    unique_users: 0,
    message_count: 0,
    assistant_message_count: 0,
    upload_count: 0,
    retrieval_count: 0,
    prompt_tokens: 0,
    completion_tokens: 0,
    embedding_tokens: 0,
    llm_request_count: 0,
    llm_error_count: 0,
  }
  const data = usage ?? empty
  return {
    llmErrorRate: percentMetric('LLM 错误率', data.llm_error_count, data.llm_request_count, 0.05),
    messagesPerUser: decimalMetric('人均消息数', data.message_count, data.unique_users),
    assistantShare: percentMetric('助手回复占比', data.assistant_message_count, data.message_count),
    feedbackCoverage: percentMetric('反馈覆盖率', feedback?.total ?? 0, data.assistant_message_count, undefined, 0.05),
  }
}

export function buildOverviewInsights(metrics: DerivedUsageMetrics): OverviewInsight[] {
  const insights: OverviewInsight[] = []
  if (metrics.llmErrorRate.tone === 'risk') {
    insights.push({ title: 'LLM 错误率偏高', detail: `当前错误率 ${metrics.llmErrorRate.display}，建议优先检查模型服务和调用日志。`, tone: 'risk' })
  }
  if (metrics.feedbackCoverage.tone === 'warning') {
    insights.push({ title: '反馈样本偏少', detail: `当前反馈覆盖率 ${metrics.feedbackCoverage.display}，可引导管理员关注低评分会话。`, tone: 'warning' })
  }
  if (insights.length === 0) {
    insights.push({ title: '运营状态平稳', detail: '当前关键指标未触发风险阈值。', tone: 'healthy' })
  }
  return insights
}

export function sumSessionMessageTokens(messages: AdminMessageItem[]): { promptTokens: number; completionTokens: number; totalTokens: number } {
  const promptTokens = messages.reduce((sum, msg) => sum + msg.prompt_tokens, 0)
  const completionTokens = messages.reduce((sum, msg) => sum + msg.completion_tokens, 0)
  return { promptTokens, completionTokens, totalTokens: promptTokens + completionTokens }
}
```

Fix CSV copy in `exportSessionsCsv`: error message `导出失败，请稍后重试。` and filename `会话记录_YYYY-MM-DD.csv`.

- [ ] **Step 5: Run frontend unit tests to verify GREEN**

Run: `cd frontend; npm run test:unit -- tests/unit/admin-api.spec.ts tests/unit/admin-metrics.spec.ts`

Expected: both test files pass.

## Task 3: Admin Dashboard UI Upgrade

**Files:**
- Modify: `frontend/src/views/admin/AdminDashboardView.vue`
- Modify: `frontend/src/styles/base.css`
- Test: covered by Task 2 helpers plus final build/typecheck.

**Interfaces:**
- Consumes: `listSessions(params?: AdminSessionListParams)`.
- Consumes: `getDateRangePreset`, `calculateDerivedUsageMetrics`, `buildOverviewInsights`, `sumSessionMessageTokens`.
- Produces: functional admin UI with fixed text, overview presets and insights, session filters, audit detail summary, copy actions, and keyboard close.

- [ ] **Step 1: Update page script**

Modify imports in `AdminDashboardView.vue`:

```ts
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  BarChart3, BookOpen, ClipboardCopy, Download, MessageSquare, RefreshCw,
  Search, ThumbsUp, Users, AlertCircle, FileText, ChevronRight, X,
  TrendingUp, Calendar, SlidersHorizontal,
} from 'lucide-vue-next'
import {
  buildOverviewInsights,
  calculateDerivedUsageMetrics,
  getDateRangePreset,
  sumSessionMessageTokens,
  type DateRangePreset,
} from '@/utils/adminMetrics'
```

Add state:

```ts
const sessionQuery = ref('')
const sessionStatus = ref('')
const sessionMinRating = ref('')
const sessionSort = ref('last_message_at')
const sessionOrder = ref<'asc' | 'desc'>('desc')
const dateRangePreset = ref<DateRangePreset>('last30')
```

Add computed values:

```ts
const currentPage = computed(() => Math.floor(sessionsOffset.value / PAGE_SIZE) + 1)
const totalPages = computed(() => Math.ceil(sessionsTotal.value / PAGE_SIZE) || 1)
const derivedUsageMetrics = computed(() => calculateDerivedUsageMetrics(usageStats.value, feedbackStats.value))
const overviewInsights = computed(() => buildOverviewInsights(derivedUsageMetrics.value))
const selectedSessionTokenTotals = computed(() => sumSessionMessageTokens(selectedSession.value?.messages ?? []))
const hasInvalidDateRange = computed(() => Boolean(dateFrom.value && dateTo.value && dateFrom.value > dateTo.value))
```

Change `loadSessions` to call:

```ts
const data = await adminApi.listSessions({
  offset: sessionsOffset.value,
  limit: PAGE_SIZE,
  q: sessionQuery.value,
  status: sessionStatus.value,
  minRating: sessionMinRating.value ? Number(sessionMinRating.value) : undefined,
  sort: sessionSort.value,
  order: sessionOrder.value,
})
```

Add actions:

```ts
function applyPreset(preset: DateRangePreset): void {
  dateRangePreset.value = preset
  const range = getDateRangePreset(preset)
  dateFrom.value = range.from
  dateTo.value = range.to
  applyDateRange()
}

async function applySessionFilters(): Promise<void> {
  sessionsOffset.value = 0
  await loadSessions()
}

async function clearSessionFilters(): Promise<void> {
  sessionQuery.value = ''
  sessionStatus.value = ''
  sessionMinRating.value = ''
  sessionSort.value = 'last_message_at'
  sessionOrder.value = 'desc'
  sessionsOffset.value = 0
  await loadSessions()
}

async function copyMessage(content: string): Promise<void> {
  await navigator.clipboard.writeText(content)
  toast.success('消息内容已复制')
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && selectedSession.value) closeDetail()
}
```

Register and unregister keydown in lifecycle hooks.

- [ ] **Step 2: Replace corrupted template copy**

Replace visible Chinese strings with readable text:

```vue
<h1>管理后台</h1>
<p>查看用量、反馈、会话记录和知识库状态。</p>
```

Use Tab labels `概览统计`、`全部会话`、`知识库` and button labels `应用`、`刷新`、`导出 CSV`、`上一页`、`下一页`.

- [ ] **Step 3: Add overview presets and insights**

Add buttons above date inputs for `近 7 天`、`近 30 天`、`本月`.

Render derived metric cards using:

```vue
<div class="derived-grid">
  <div v-for="metric in Object.values(derivedUsageMetrics)" :key="metric.label" class="derived-card" :class="metric.tone">
    <span>{{ metric.label }}</span>
    <strong>{{ metric.display }}</strong>
  </div>
</div>
```

Render insights:

```vue
<div class="insight-panel">
  <article v-for="insight in overviewInsights" :key="insight.title" class="insight-item" :class="insight.tone">
    <strong>{{ insight.title }}</strong>
    <span>{{ insight.detail }}</span>
  </article>
</div>
```

- [ ] **Step 4: Add session filter toolbar**

Add toolbar at the top of the sessions tab:

```vue
<form class="session-toolbar" @submit.prevent="applySessionFilters">
  <label class="search-field">
    <Search :size="16" aria-hidden="true" />
    <input v-model="sessionQuery" type="search" placeholder="搜索标题、邮箱或姓名" />
  </label>
  <select v-model="sessionStatus" @change="applySessionFilters">
    <option value="">全部状态</option>
    <option value="active">活跃</option>
    <option value="closed">已关闭</option>
    <option value="archived">已归档</option>
  </select>
  <select v-model="sessionMinRating" @change="applySessionFilters">
    <option value="">全部评分</option>
    <option value="5">5 分</option>
    <option value="4">4 分及以上</option>
    <option value="3">3 分及以上</option>
  </select>
  <select v-model="sessionSort" @change="applySessionFilters">
    <option value="last_message_at">最近消息</option>
    <option value="created_at">创建时间</option>
    <option value="message_count">消息数</option>
    <option value="average_rating">平均评分</option>
  </select>
  <select v-model="sessionOrder" @change="applySessionFilters">
    <option value="desc">降序</option>
    <option value="asc">升序</option>
  </select>
  <button type="submit"><SlidersHorizontal :size="14" aria-hidden="true" />筛选</button>
  <button type="button" @click="clearSessionFilters">清空</button>
</form>
```

- [ ] **Step 5: Add detail audit summary and copy actions**

Add detail summary:

```vue
<div class="audit-summary">
  <span>用户：{{ selectedSession.session.owner.full_name || selectedSession.session.owner.email }}</span>
  <span>消息：{{ selectedSession.session.message_count }}</span>
  <span>反馈：{{ selectedSession.session.feedback_count }}</span>
  <span>平均评分：{{ formatRating(selectedSession.session.average_rating) }}</span>
  <span>Token：{{ selectedSessionTokenTotals.totalTokens }}</span>
</div>
```

Add per-message copy button:

```vue
<button type="button" class="copy-msg-btn" aria-label="复制消息内容" @click="copyMessage(msg.content)">
  <ClipboardCopy :size="14" aria-hidden="true" />
</button>
```

- [ ] **Step 6: Add focused CSS**

Add styles for `.preset-group`, `.derived-grid`, `.derived-card`, `.insight-panel`, `.session-toolbar`, `.search-field`, `.audit-summary`, `.copy-msg-btn`, and mobile layout. Keep card radius at `var(--radius-md)` or below.

Fix corrupted comments in `frontend/src/styles/base.css` to readable Chinese or remove the comments.

- [ ] **Step 7: Run frontend verification**

Run: `cd frontend; npm run build`

Expected: Vue type check and Vite build pass.

## Task 4: Final Verification and Cleanup

**Files:**
- No new source files required unless failures identify a targeted fix.

**Interfaces:**
- Consumes: all outputs from Tasks 1 through 3.
- Produces: verified admin optimization implementation.

- [ ] **Step 1: Run backend admin tests**

Run: `python -m pytest backend/tests/test_admin_module.py -q`

Expected: PASS.

- [ ] **Step 2: Run frontend unit tests**

Run: `cd frontend; npm run test:unit -- tests/unit/admin-api.spec.ts tests/unit/admin-metrics.spec.ts`

Expected: PASS.

- [ ] **Step 3: Run frontend build**

Run: `cd frontend; npm run build`

Expected: PASS with no TypeScript errors.

- [ ] **Step 4: Inspect changed files**

Run: `git diff -- backend/app/api/v1/endpoints/admin.py backend/app/services/admin_service.py backend/app/repositories/session_repository.py backend/tests/test_admin_module.py frontend/src/types/admin.ts frontend/src/api/admin.ts frontend/src/utils/adminMetrics.ts frontend/tests/unit/admin-api.spec.ts frontend/tests/unit/admin-metrics.spec.ts frontend/src/views/admin/AdminDashboardView.vue frontend/src/styles/base.css`

Expected: diff only contains management dashboard related changes.

## Self-Review

- Spec coverage: Task 1 covers backend search/filter/sort and CSV text; Task 2 covers frontend API and derived metrics; Task 3 covers Chinese copy, shortcuts, insights, filters, detail audit, copy actions, keyboard close, and responsive layout; Task 4 covers verification.
- Placeholder scan: the plan contains no TODO, TBD, or deferred implementation placeholders.
- Type consistency: `AdminSessionListParams`, `DateRangePreset`, `DerivedUsageMetrics`, `OverviewInsight`, and helper function names are defined before use and reused consistently.

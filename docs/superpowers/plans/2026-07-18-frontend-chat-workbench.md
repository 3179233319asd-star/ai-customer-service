# Frontend Chat Workbench Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a production-quality Vue 3 customer chat workbench covering login, protected routing, session history, cancellable SSE answers, citations, and message feedback.

**Architecture:** The frontend separates typed HTTP/SSE transport, Pinia application state, route-level workflow composition, and focused presentation components. REST responses are unwrapped centrally, the SSE parser is transport-only, and stores coordinate optimistic state without reproducing backend business rules.

**Tech Stack:** Vue 3.5, TypeScript, Vite, Vue Router, Pinia, native Fetch/ReadableStream, lucide-vue-next, Vitest, Vue Test Utils, jsdom, Playwright, ESLint.

## Global Constraints

- Preserve every pre-existing uncommitted backend, Docker, and documentation change in the working tree.
- Use `VITE_API_BASE_URL`; never hardcode an API key, token, or production origin.
- Store only the JWT and minimum returned user profile in `localStorage`.
- Use native `fetch` for the POST SSE endpoint so bearer authorization and the JSON request body are supported.
- Allow only one active stream; abort it on stop, session change, logout, and workbench destruction.
- Preserve partial answer text after interruption and retry as a new complete turn, never as a continuation of the partial stream.
- Disable feedback until the assistant message has a persisted UUID and streaming is complete.
- Match the backend maximum question length of exactly 500 characters.
- Do not render arbitrary server-provided HTML.
- Keep business rules on the backend and keep views free of transport parsing.
- Desktop uses a 280-pixel session sidebar and optional 360-pixel citation panel; mobile uses drawers around one primary chat column.
- Use a light neutral workbench palette, dark neutral text, restrained borders, and blue-green accents; no gradients, oversized hero content, or decorative card grids.
- All controls require accessible names, visible keyboard focus, sufficient contrast, and stable dimensions.
- Update root/frontend documentation, run instructions, and architecture documentation with delivered behavior.

---

## File Map

### Toolchain and Shell

- `frontend/package.json`: pinned commands and dependencies.
- `frontend/index.html`: Vite entry document.
- `frontend/tsconfig.json`, `frontend/tsconfig.app.json`, `frontend/tsconfig.node.json`: strict TypeScript projects.
- `frontend/vite.config.ts`: Vue plugin and Vitest/jsdom configuration.
- `frontend/playwright.config.ts`: deterministic browser test configuration.
- `frontend/eslint.config.js`: Vue and TypeScript lint rules.
- `frontend/src/env.d.ts`: Vite environment declaration.
- `frontend/src/main.ts`, `frontend/src/App.vue`: application bootstrap and router outlet.
- `frontend/src/styles/tokens.css`, `frontend/src/styles/base.css`: design tokens and global reset.

### Transport and Contracts

- `frontend/src/types/api.ts`: response envelope and typed application error data.
- `frontend/src/types/auth.ts`: user and authentication payloads.
- `frontend/src/types/chat.ts`: session, message, citation, feedback, and SSE event types.
- `frontend/src/api/client.ts`: bearer-aware REST request and envelope unwrapping.
- `frontend/src/api/auth.ts`: login/logout endpoints.
- `frontend/src/api/sessions.ts`: session list/create/detail endpoints.
- `frontend/src/api/feedback.ts`: assistant message feedback endpoint.
- `frontend/src/api/sse.ts`: incremental SSE parser and authorized streaming client.

### Application State and Routing

- `frontend/src/stores/auth.ts`: persisted authentication state and actions.
- `frontend/src/stores/conversations.ts`: session, message, citation, and stream state.
- `frontend/src/router/index.ts`: login/chat routes and authentication guard.
- `frontend/src/views/LoginView.vue`: login workflow.
- `frontend/src/views/ChatWorkbenchView.vue`: protected customer workbench composition.

### Presentation

- `frontend/src/components/app/AppHeader.vue`: identity, responsive navigation, and logout.
- `frontend/src/components/chat/SessionSidebar.vue`: session list and create command.
- `frontend/src/components/chat/MessageList.vue`: history, empty/loading states, and live region.
- `frontend/src/components/chat/MessageItem.vue`: safe text, citations, stream status, and retry affordance.
- `frontend/src/components/chat/ChatComposer.vue`: bounded multiline draft, send, and stop controls.
- `frontend/src/components/chat/CitationPanel.vue`: selected source detail.
- `frontend/src/components/chat/FeedbackControl.vue`: persisted-message feedback form.

### Tests

- `frontend/tests/setup.ts`: DOM cleanup and storage reset.
- `frontend/tests/unit/api-client.spec.ts`: response envelope and authentication behavior.
- `frontend/tests/unit/sse.spec.ts`: parser and streaming protocol.
- `frontend/tests/unit/auth-store.spec.ts`: authentication persistence and actions.
- `frontend/tests/unit/router.spec.ts`: protected and guest redirects.
- `frontend/tests/unit/conversations-store.spec.ts`: optimistic and streamed state transitions.
- `frontend/tests/components/login-view.spec.ts`: login form workflow.
- `frontend/tests/components/chat-workbench.spec.ts`: core workbench interactions.
- `frontend/tests/e2e/chat-workbench.spec.ts`: browser-level mandatory customer workflow.

---

### Task 1: Frontend Toolchain and Typed REST Boundary

**Files:**
- Modify: `frontend/package.json`
- Create: `frontend/index.html`
- Create: `frontend/tsconfig.json`
- Create: `frontend/tsconfig.app.json`
- Create: `frontend/tsconfig.node.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/eslint.config.js`
- Create: `frontend/src/env.d.ts`
- Create: `frontend/src/main.ts`
- Create: `frontend/src/App.vue`
- Create: `frontend/src/styles/tokens.css`
- Create: `frontend/src/styles/base.css`
- Create: `frontend/src/types/api.ts`
- Create: `frontend/src/types/auth.ts`
- Create: `frontend/src/types/chat.ts`
- Create: `frontend/src/api/client.ts`
- Create: `frontend/tests/setup.ts`
- Create: `frontend/tests/unit/api-client.spec.ts`

**Interfaces:**
- Produces: `ApiResponse<T>`, `ApiError`, `request<T>(path, init?)`, `setAccessTokenProvider(provider)`, `setUnauthorizedHandler(handler)`, and all backend contract types used by later tasks.

- [ ] **Step 1: Configure the executable Vue test/build shell**

Use exact package versions known to resolve together at implementation time. The package scripts must be:

```json
{
  "scripts": {
    "dev": "vite",
    "build": "vue-tsc --noEmit && vite build",
    "preview": "vite preview",
    "test:unit": "vitest run",
    "test:unit:watch": "vitest",
    "test:e2e": "playwright test",
    "lint": "eslint ."
  }
}
```

Set the exact dependency objects to:

```json
{
  "dependencies": {
    "lucide-vue-next": "1.0.0",
    "pinia": "4.0.2",
    "vue": "3.5.40",
    "vue-router": "5.2.0"
  },
  "devDependencies": {
    "@eslint/js": "10.0.1",
    "@pinia/testing": "2.0.1",
    "@playwright/test": "1.61.1",
    "@types/node": "26.1.1",
    "@vitejs/plugin-vue": "6.0.8",
    "@vue/compiler-sfc": "3.5.40",
    "@vue/test-utils": "2.4.11",
    "eslint": "10.7.0",
    "eslint-plugin-vue": "10.9.2",
    "globals": "17.7.0",
    "jsdom": "29.1.1",
    "typescript": "6.0.3",
    "typescript-eslint": "8.64.0",
    "vite": "8.1.5",
    "vitest": "4.1.10",
    "vue-tsc": "3.3.7"
  }
}
```

Configure strict TypeScript, `@` as `frontend/src`, jsdom, and `tests/setup.ts`.

Run: `cd frontend; npm install`

Expected: `package-lock.json` is created and npm exits 0 without peer dependency errors.

- [ ] **Step 2: Write failing REST client tests**

Create `tests/unit/api-client.spec.ts` with fetch mocks proving success unwrapping, bearer injection, structured failure, and 401 notification:

```ts
it('unwraps a successful API envelope', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({
    success: true,
    code: 'OK',
    message: 'loaded',
    data: { total: 2 },
    trace_id: 'trace-1'
  }), { status: 200, headers: { 'Content-Type': 'application/json' } })))

  await expect(request<{ total: number }>('/sessions')).resolves.toEqual({ total: 2 })
})

it('adds the configured bearer token', async () => {
  setAccessTokenProvider(() => 'jwt-token')
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
    success: true, code: 'OK', message: 'ok', data: {}
  }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
  vi.stubGlobal('fetch', fetchMock)

  await request('/users/me')
  expect(new Headers(fetchMock.mock.calls[0][1].headers).get('Authorization')).toBe('Bearer jwt-token')
})

it('throws an ApiError and invokes the unauthorized handler', async () => {
  const unauthorized = vi.fn()
  setUnauthorizedHandler(unauthorized)
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({
    success: false, code: 'AUTHENTICATION_REQUIRED', message: 'Sign in.', data: null,
    trace_id: 'trace-401'
  }), { status: 401, headers: { 'Content-Type': 'application/json' } })))

  await expect(request('/sessions')).rejects.toMatchObject({
    name: 'ApiError', status: 401, code: 'AUTHENTICATION_REQUIRED', traceId: 'trace-401'
  })
  expect(unauthorized).toHaveBeenCalledOnce()
})
```

- [ ] **Step 3: Run the client test and verify RED**

Run: `cd frontend; npm run test:unit -- tests/unit/api-client.spec.ts`

Expected: FAIL because `src/api/client.ts` and its exports do not exist.

- [ ] **Step 4: Implement contracts and the REST client**

Define the exact transport surface:

```ts
export interface ApiResponse<T> {
  success: boolean
  code: string
  message: string
  data: T | null
  trace_id: string | null
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code: string,
    public readonly traceId: string | null = null,
    public readonly details: unknown = null
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

export type UnauthorizedHandler = () => void
export type AccessTokenProvider = () => string | null
export function setAccessTokenProvider(provider: AccessTokenProvider | null): void
export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void
export async function request<T>(path: string, init: RequestInit = {}): Promise<T>
```

`request` must read `VITE_API_BASE_URL`, safely join it with `path`, add JSON content type only when the body is not `FormData`, apply the injected bearer token, parse the standard envelope, call the handler once on 401, and throw `ApiError` for non-success or malformed responses. It must not know the `localStorage` schema. Define contract property names exactly as returned by the Python schemas, including snake_case fields.

- [ ] **Step 5: Bootstrap the minimal application and global styles**

`main.ts` must install Pinia, import `tokens.css` before `base.css`, and mount `App.vue`. Task 1's `App.vue` is a minimal accessible application shell so the foundation builds before routes exist. Tokens define neutral canvas/surface/text/border values, one blue-green action family, danger/success colors, focus ring, 4/8/12/16/24/32 spacing, and 4/8-pixel radii.

- [ ] **Step 6: Verify the foundation**

Run: `cd frontend; npm run test:unit -- tests/unit/api-client.spec.ts; npm run build; npm run lint`

Expected: client tests PASS; type checking, Vite build, and ESLint all exit 0.

- [ ] **Step 7: Commit Task 1**

```powershell
git add frontend/package.json frontend/package-lock.json frontend/index.html frontend/tsconfig*.json frontend/vite.config.ts frontend/eslint.config.js frontend/src frontend/tests/setup.ts frontend/tests/unit/api-client.spec.ts
git commit -m "feat: establish frontend transport foundation"
```

---

### Task 2: Authentication Store, Routes, and Login Workflow

**Files:**
- Create: `frontend/src/api/auth.ts`
- Create: `frontend/src/stores/auth.ts`
- Create: `frontend/src/router/index.ts`
- Create: `frontend/src/views/LoginView.vue`
- Create: `frontend/src/views/ChatWorkbenchView.vue`
- Create: `frontend/tests/unit/auth-store.spec.ts`
- Create: `frontend/tests/unit/router.spec.ts`
- Create: `frontend/tests/components/login-view.spec.ts`
- Modify: `frontend/src/main.ts`
- Modify: `frontend/src/App.vue`

**Interfaces:**
- Consumes: `request<T>`, `setAccessTokenProvider`, `setUnauthorizedHandler`, `AuthTokenPayload`, and `UserProfile` from Task 1.
- Produces: API functions `login(credentials)` and `logout()`, `useAuthStore()`, `/login`, `/chat`, and route meta `requiresAuth`/`guestOnly`.

- [ ] **Step 1: Write failing authentication store tests**

Cover storage hydration, successful login, best-effort logout, and forced unauthorized clearing:

```ts
it('persists only the access token and returned user', async () => {
  loginApi.mockResolvedValue({ access_token: 'jwt', token_type: 'bearer', expires_in: 3600, user })
  const store = useAuthStore()
  await store.login({ email: 'agent@example.com', password: 'password123' })
  expect(store.isAuthenticated).toBe(true)
  expect(JSON.parse(localStorage.getItem(AUTH_STORAGE_KEY)!)).toEqual({ accessToken: 'jwt', user })
})

it('clears local credentials even when remote logout fails', async () => {
  logoutApi.mockRejectedValue(new Error('offline'))
  const store = useAuthStore()
  store.restore({ accessToken: 'jwt', user })
  await store.logout()
  expect(store.accessToken).toBeNull()
  expect(localStorage.getItem(AUTH_STORAGE_KEY)).toBeNull()
})
```

- [ ] **Step 2: Write failing router and login view tests**

Prove `/chat` redirects guests to `/login?redirect=/chat`, `/login` redirects authenticated users to `/chat`, invalid form input never calls the API, and pending login disables repeat submission.

- [ ] **Step 3: Run authentication tests and verify RED**

Run: `cd frontend; npm run test:unit -- tests/unit/auth-store.spec.ts tests/unit/router.spec.ts tests/components/login-view.spec.ts`

Expected: FAIL because auth modules, routes, and view do not exist.

- [ ] **Step 4: Implement authentication API and store**

Use these signatures:

```ts
export interface LoginCredentials { email: string; password: string }
export function login(credentials: LoginCredentials): Promise<AuthTokenPayload>
export function logout(): Promise<LogoutPayload>

export const AUTH_STORAGE_KEY = 'acs.auth'
export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string | null>(null)
  const user = ref<UserProfile | null>(null)
  const isAuthenticated = computed(() => Boolean(accessToken.value))
  async function loginUser(credentials: LoginCredentials): Promise<void>
  async function logoutUser(): Promise<void>
  function clear(): void
  function hydrate(): void
  return { accessToken, user, isAuthenticated, login: loginUser, logout: logoutUser, clear, hydrate }
})
```

Reject corrupt persisted JSON by removing it. After Pinia exists, register `setAccessTokenProvider(() => authStore.accessToken)` and the REST unauthorized handler so 401 clears the store and navigates to `/login` without creating a circular import in `client.ts`.

- [ ] **Step 5: Implement route guards and LoginView**

Create lazy routes for `/login` and `/chat`, redirect `/` to `/chat`, and use typed route meta. LoginView validates a real email shape, requires 8-128 password characters, displays `ApiError.message`, exposes trace ID in secondary text, and redirects to the validated local `redirect` query or `/chat`. Never redirect to an absolute external URL.

Install Router in `main.ts` and replace Task 1's temporary application shell with a `RouterView` inside an accessible top-level error/status boundary. Create a temporary `ChatWorkbenchView.vue` that renders an accessible `Customer support` heading and sign-out command; this keeps `/chat` and the Task 2 build real and testable before the full workbench is composed in Task 5.

- [ ] **Step 6: Verify authentication behavior**

Run: `cd frontend; npm run test:unit -- tests/unit/auth-store.spec.ts tests/unit/router.spec.ts tests/components/login-view.spec.ts; npm run build; npm run lint`

Expected: all listed tests PASS; build and lint exit 0.

- [ ] **Step 7: Commit Task 2**

```powershell
git add frontend/src/api/auth.ts frontend/src/stores/auth.ts frontend/src/router frontend/src/views/LoginView.vue frontend/src/views/ChatWorkbenchView.vue frontend/src/main.ts frontend/src/App.vue frontend/tests/unit/auth-store.spec.ts frontend/tests/unit/router.spec.ts frontend/tests/components/login-view.spec.ts
git commit -m "feat: add frontend authentication workflow"
```

---

### Task 3: Incremental SSE Parser and Authorized Chat Stream

**Files:**
- Create: `frontend/src/api/sse.ts`
- Create: `frontend/tests/unit/sse.spec.ts`

**Interfaces:**
- Consumes: API base URL and stored bearer token conventions from Task 1.
- Produces: `parseSseStream(stream)`, `streamChat(sessionUuid, content, options)`, `ChatStreamEvent`, and typed metadata/delta/heartbeat/done/error payloads.

- [ ] **Step 1: Write failing parser tests for real network boundaries**

Create byte streams that split inside `event:`, inside JSON, between `\r` and `\n`, and immediately before the last blank delimiter:

```ts
it('parses split CRLF events and flushes the final buffer', async () => {
  const stream = byteStream([
    'event: metadata\r\nda',
    'ta: {"session_uuid":"s1","user_message_uuid":"u1","citations":[]}\r',
    '\n\r\nevent: delta\ndata: {"content":"Hel"}\n\n',
    'event: delta\ndata: {"content":"lo"}\n\nevent: done\ndata: {"assistant_message_uuid":"a1","finish_reason":"stop","prompt_tokens":4,"completion_tokens":2,"citations":[]}'
  ])

  const events: ChatStreamEvent[] = []
  for await (const event of parseSseStream(stream)) events.push(event)
  expect(events.map((event) => event.event)).toEqual(['metadata', 'delta', 'delta', 'done'])
})
```

Also prove malformed JSON yields a typed `SseProtocolError`, unknown event names are rejected, and multi-line `data:` fields are combined according to SSE rules before JSON parsing.

- [ ] **Step 2: Write failing stream transport tests**

Verify `streamChat` POSTs `{ content }`, adds bearer authorization and `Accept: text/event-stream`, forwards an AbortSignal, rejects non-2xx JSON envelopes as `ApiError`, and rejects EOF without `done` as `SseProtocolError`.

- [ ] **Step 3: Run SSE tests and verify RED**

Run: `cd frontend; npm run test:unit -- tests/unit/sse.spec.ts`

Expected: FAIL because `src/api/sse.ts` does not exist.

- [ ] **Step 4: Implement the protocol-only parser**

Expose the exact surface:

```ts
export class SseProtocolError extends Error {}
export async function* parseSseStream(
  stream: ReadableStream<Uint8Array>
): AsyncGenerator<ChatStreamEvent>

export interface StreamChatOptions {
  signal: AbortSignal
  onEvent: (event: ChatStreamEvent) => void | Promise<void>
}

export async function streamChat(
  sessionUuid: string,
  content: string,
  options: StreamChatOptions
): Promise<void>
```

Use one `TextDecoder` with streaming decode. Normalize CRLF only after retaining a trailing `\r` across chunks. Accumulate fields until a blank line, ignore comments, concatenate repeated `data` lines with `\n`, JSON-decode once per event, validate the event discriminant, and flush one unterminated final event at EOF. Track whether `done` was received.

- [ ] **Step 5: Verify SSE transport**

Run: `cd frontend; npm run test:unit -- tests/unit/sse.spec.ts; npm run build; npm run lint`

Expected: all parser and transport tests PASS; build and lint exit 0.

- [ ] **Step 6: Commit Task 3**

```powershell
git add frontend/src/api/sse.ts frontend/tests/unit/sse.spec.ts
git commit -m "feat: add cancellable SSE chat transport"
```

---

### Task 4: Conversation Store and Stream State Machine

**Files:**
- Create: `frontend/src/api/sessions.ts`
- Create: `frontend/src/api/feedback.ts`
- Create: `frontend/src/stores/conversations.ts`
- Create: `frontend/tests/unit/conversations-store.spec.ts`

**Interfaces:**
- Consumes: REST client/types from Task 1, auth clearing from Task 2, and `streamChat` events from Task 3.
- Produces: `useConversationStore()` with list/select/create/send/stop/retry/feedback actions and derived selected session/message state.

- [ ] **Step 1: Write failing session lifecycle tests**

Test session list loading, new-session selection, detail loading, stale request protection, and selection abort:

```ts
it('aborts the active stream before selecting another session', async () => {
  const store = useConversationStore()
  await store.selectSession('session-a')
  const sendPromise = store.sendQuestion('Where is my refund?')
  await nextTick()
  await store.selectSession('session-b')
  expect(streamSignal?.aborted).toBe(true)
  await sendPromise
  expect(store.selectedSessionUuid).toBe('session-b')
})
```

- [ ] **Step 2: Write failing stream transition tests**

Prove the following exact sequence: optimistic user/transient assistant insertion; metadata UUID/citation reconciliation; ordered delta append; heartbeat timestamp update without a message; done persistence; interrupted partial answer; explicit stopped state; retry as a new question; cleanup on `dispose()`.

Also prove sending is rejected when there is no selected session, content is blank, content exceeds 500 characters, or a stream is already active.

- [ ] **Step 3: Write failing feedback eligibility tests**

Verify feedback is rejected for user messages, transient assistant messages, and streaming messages, but passes the exact rating/category/comment/citation payload for a completed persisted assistant message. Prevent a second submit for the same message in the current store lifetime.

- [ ] **Step 4: Run store tests and verify RED**

Run: `cd frontend; npm run test:unit -- tests/unit/conversations-store.spec.ts`

Expected: FAIL because APIs and conversation store do not exist.

- [ ] **Step 5: Implement typed session and feedback APIs**

Use these functions:

```ts
export function listSessions(limit = 100, offset = 0): Promise<SessionListPayload>
export function createSession(input: { title: string | null; channel: 'web' }): Promise<SessionSummary>
export function getSessionDetail(sessionUuid: string): Promise<SessionDetailPayload>
export function createFeedback(messageUuid: string, input: CreateFeedbackInput): Promise<Feedback>
```

URL-encode UUID path segments. Do not expose the non-streaming chat endpoint through this initial UI.

- [ ] **Step 6: Implement the conversation store state machine**

Use explicit statuses:

```ts
export type LoadStatus = 'idle' | 'loading' | 'ready' | 'error'
export type StreamStatus = 'idle' | 'connecting' | 'streaming' | 'completed' | 'stopped' | 'interrupted'

export interface UiMessage extends Message {
  clientId: string
  persisted: boolean
  streamStatus: StreamStatus
  streamError: string | null
  originalQuestion: string | null
}
```

Generate client IDs with `crypto.randomUUID()`. Retain one `AbortController`, one monotonically increasing selection request ID, and one last failed question. Ignore late detail results whose request ID or selected UUID no longer matches. `stopStream()` aborts and marks stopped; unexpected abort or protocol failure marks interrupted. `dispose()` aborts without leaving pending state.

After `done`, update the matching session activity/count locally and then refresh detail in the background; only replace optimistic messages if the same session remains selected. After failure, preserve the visible partial message.

- [ ] **Step 7: Verify the state machine**

Run: `cd frontend; npm run test:unit -- tests/unit/conversations-store.spec.ts; npm run build; npm run lint`

Expected: all conversation tests PASS; build and lint exit 0.

- [ ] **Step 8: Commit Task 4**

```powershell
git add frontend/src/api/sessions.ts frontend/src/api/feedback.ts frontend/src/stores/conversations.ts frontend/tests/unit/conversations-store.spec.ts
git commit -m "feat: coordinate streamed conversation state"
```

---

### Task 5: Responsive Chat Workbench, Citations, and Feedback UI

**Files:**
- Create: `frontend/src/components/app/AppHeader.vue`
- Create: `frontend/src/components/chat/SessionSidebar.vue`
- Create: `frontend/src/components/chat/MessageList.vue`
- Create: `frontend/src/components/chat/MessageItem.vue`
- Create: `frontend/src/components/chat/ChatComposer.vue`
- Create: `frontend/src/components/chat/CitationPanel.vue`
- Create: `frontend/src/components/chat/FeedbackControl.vue`
- Modify: `frontend/src/views/ChatWorkbenchView.vue`
- Create: `frontend/tests/components/chat-workbench.spec.ts`
- Modify: `frontend/src/styles/tokens.css`
- Modify: `frontend/src/styles/base.css`

**Interfaces:**
- Consumes: auth and conversation stores from Tasks 2 and 4.
- Produces: complete protected customer workflow at `/chat` on desktop and mobile.

- [ ] **Step 1: Write failing component workflow tests**

Mount the real workbench with testing Pinia and mocked store actions. Verify initial session load, empty state, session selection, create session, safe plain-text message rendering, send, stop, retry, citation selection/close, feedback submit, logout, and store disposal on unmount.

Include accessibility-focused assertions:

```ts
expect(wrapper.get('[aria-label="New conversation"]').attributes('disabled')).toBeUndefined()
expect(wrapper.get('[aria-live="polite"]').text()).toContain('Assistant is responding')
expect(wrapper.get('textarea').attributes('maxlength')).toBe('500')
expect(wrapper.find('[data-testid="citation-panel"]').attributes('aria-labelledby')).toBe('citation-title')
```

Prove a message containing `<img src=x onerror=alert(1)>` renders as text and creates no `img` element.

- [ ] **Step 2: Run component tests and verify RED**

Run: `cd frontend; npm run test:unit -- tests/components/chat-workbench.spec.ts`

Expected: FAIL because the workbench components do not exist.

- [ ] **Step 3: Implement focused chat components**

Use typed props/emits; do not import transport modules inside components. Required commands and labels are:

```ts
// SessionSidebar
defineEmits<{ select: [sessionUuid: string]; create: [] }>()

// ChatComposer
defineEmits<{ send: [content: string]; stop: [] }>()

// MessageItem
defineEmits<{ citation: [citation: Citation]; retry: [question: string] }>()

// FeedbackControl
defineEmits<{ submit: [input: CreateFeedbackInput] }>()
```

Render content with interpolation, never `v-html`. Use lucide icons for menu, plus, send, square stop, rotate retry, close, source, and logout commands. Give icon-only buttons tooltips and accessible labels. Feedback uses native radio/select/textarea controls with explicit labels.

- [ ] **Step 4: Compose ChatWorkbenchView**

On mount, load sessions and select the first one when none is selected. Wire commands to store actions. Keep desktop sidebar fixed at 280px and citation panel at 360px. At widths below 768px, make each an overlay drawer with a backdrop, focusable close control, Escape dismissal, body scroll containment, and no overlap with the fixed composer.

The composer uses a stable minimum height, `maxlength="500"`, character count, Enter-to-send and Shift+Enter newline. Disable send during blank input or active streaming. Auto-scroll only when the reader is already near the bottom; do not steal position while they inspect earlier messages.

- [ ] **Step 5: Finish the visual system**

Use system sans fonts with zero letter spacing. Set the workbench to `100dvh`, constrain message text to a readable line length, avoid nested cards, and use unframed page regions separated by borders. Provide skeleton/loading, empty, error/reload, connecting, streaming, stopped, interrupted, feedback pending/success/error, and citation-empty states. Ensure long filenames and unbroken words wrap without resizing controls.

- [ ] **Step 6: Verify component and static quality**

Run: `cd frontend; npm run test:unit -- tests/components/chat-workbench.spec.ts; npm run build; npm run lint`

Expected: component tests PASS; build and lint exit 0.

- [ ] **Step 7: Commit Task 5**

```powershell
git add frontend/src/components frontend/src/views/ChatWorkbenchView.vue frontend/src/styles frontend/tests/components/chat-workbench.spec.ts
git commit -m "feat: build responsive chat workbench"
```

---

### Task 6: Browser Workflow, Documentation, and Full Verification

**Files:**
- Create: `frontend/playwright.config.ts`
- Create: `frontend/tests/e2e/chat-workbench.spec.ts`
- Modify: `frontend/README.md`
- Modify: `README.md`
- Modify: `.env.example`
- Modify: `docs/BACKEND_ARCHITECTURE.md`
- Modify: `docs/API_DOCUMENTATION.md`
- Modify: `运行指南.md`

**Interfaces:**
- Consumes: complete frontend workflow from Tasks 1-5 and existing backend contracts.
- Produces: deterministic browser proof, synchronized operator/developer documentation, and final verification evidence.

- [ ] **Step 1: Write the failing browser workflow**

Configure Playwright to start `npm run dev -- --host 127.0.0.1`, use Chromium, and test desktop `1440x900` plus mobile `390x844`. Route the exact backend endpoints and fulfill login/session JSON envelopes. Fulfill the stream with delayed chunks for metadata, two deltas, heartbeat, and done.

The test must perform:

```ts
await page.goto('/chat')
await expect(page).toHaveURL(/\/login\?redirect=%2Fchat/)
await page.getByLabel('Email').fill('customer@example.com')
await page.getByLabel('Password').fill('password123')
await page.getByRole('button', { name: 'Sign in' }).click()
await page.getByRole('button', { name: 'New conversation' }).click()
await page.getByLabel('Message').fill('How do I request a refund?')
await page.getByRole('button', { name: 'Send message' }).click()
await expect(page.getByText('You can request a refund')).toBeVisible()
await page.getByRole('button', { name: /Source C1/ }).click()
await expect(page.getByRole('heading', { name: 'refund-policy.txt' })).toBeVisible()
```

Continue through feedback submission and logout. A second test delays `done`, clicks stop, verifies partial text remains, then retries and receives a separate completed answer.

- [ ] **Step 2: Run E2E and verify RED**

Run: `cd frontend; npx playwright install chromium; npm run test:e2e`

Expected before fixture/config completion: FAIL at the first missing or incorrect integration behavior.

- [ ] **Step 3: Complete deterministic fixtures and responsive assertions**

Use Playwright `route.fulfill` and a small local SSE fixture response rather than a live LLM. Assert desktop regions do not overlap and mobile sidebar/citation drawers open and close without horizontal overflow:

```ts
const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
expect(overflow).toBe(0)
```

Capture screenshots to Playwright test output for desktop workbench, mobile conversation drawer, streaming answer, and citation drawer.

- [ ] **Step 4: Synchronize documentation**

Document Node/npm prerequisites, `npm install`, `npm run dev`, `npm run build`, unit/E2E commands, `VITE_API_BASE_URL`, route structure, state/transport boundaries, POST SSE handling, cancellation semantics, feedback eligibility, and current exclusions. Preserve the existing backend/Docker documentation changes and edit around them rather than replacing files wholesale.

In `.env.example`, retain `VITE_API_BASE_URL=http://localhost:8000/api/v1`; remove `VITE_SSE_RETRY_DELAY_MS` unless the delivered client actually consumes it, because this design exposes explicit user retry rather than automatic duplicate-turn retry.

- [ ] **Step 5: Run complete frontend verification**

Run:

```powershell
cd frontend
npm run lint
npm run test:unit
npm run build
npm run test:e2e
```

Expected: all commands exit 0; Vitest reports no failing tests; Vite produces `frontend/dist`; Playwright passes desktop and mobile projects.

- [ ] **Step 6: Run backend regression verification**

Run:

```powershell
cd backend
pytest -q
python -m compileall app
```

Expected: the existing backend suite remains green (baseline record: 99 passed, 5 warnings) and compileall exits 0. If the test count has increased because of preserved user changes, zero failures is the binding result.

- [ ] **Step 7: Perform browser visual QA against the running app**

Start the Vite server on an unused port, open the deterministic workbench in Chromium, and inspect screenshots at `1440x900`, `1024x768`, `390x844`, and `360x800`. Verify no overlap, clipped controls, unreadable long words, empty main region, unexpected horizontal scrolling, blank icons, or inaccessible focus. Exercise session drawer, stream stop/retry, citation drawer, and feedback states. Fix any issue and rerun the covering component/E2E test.

- [ ] **Step 8: Review the complete diff**

Run:

```powershell
git diff --check
git status --short
git diff --stat 3a97132..HEAD
```

Expected: no whitespace errors; all pre-existing user changes are still present; only planned frontend/spec/docs changes are newly added by this feature.

- [ ] **Step 9: Commit Task 6**

```powershell
git add frontend/playwright.config.ts frontend/tests/e2e frontend/README.md README.md .env.example docs/BACKEND_ARCHITECTURE.md docs/API_DOCUMENTATION.md '运行指南.md'
git commit -m "test: verify frontend customer chat workflow"
```

---

## Completion Gate

Before declaring the feature complete:

1. Run the complete frontend and backend commands from Task 6 with fresh output.
2. Confirm all mandatory slice criteria from the design spec have an automated test or recorded browser check.
3. Request a whole-branch code review covering transport trust boundaries, stream cancellation/races, safe rendering, authentication cleanup, responsive usability, and documentation accuracy.
4. Resolve every Critical or Important review finding and rerun its covering tests.
5. Use the `verification-before-completion` skill, then the `finishing-a-development-branch` skill.

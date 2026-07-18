# Frontend Chat Workbench Design

## Purpose

Build the first usable Vue 3 frontend slice for the enterprise AI customer
service system. This slice must let a customer authenticate, manage their
conversation history, receive a streamed RAG answer with citations, and submit
feedback without exposing backend business logic in the browser.

The implementation deliberately excludes knowledge-base management and the
administrator dashboard. Those are separate follow-up slices after the chat
workflow is complete and verified.

## Success Criteria

- A customer can log in with the existing `/api/v1/auth/login` endpoint.
- An unauthenticated visitor cannot open protected application routes.
- A customer can list, create, and open their own conversation sessions.
- Existing messages are rendered from the session detail endpoint.
- A new question is displayed immediately and its answer appears incrementally
  from the SSE stream.
- Citations returned by the backend are visible and inspectable.
- Feedback can be submitted only for a persisted assistant message.
- Streaming can be stopped and is cancelled when its owning view is destroyed.
- Authentication expiry and API or stream failures produce recoverable UI
  states instead of silent failures.
- Core API, state, SSE parsing, routing, and workbench interactions are covered
  by automated tests.

## User Experience

### Authentication

The login page is a focused, standalone route. It contains email and password
fields, a submit command, validation feedback, and a pending state. Successful
login stores the JWT and the returned user summary, then redirects to the chat
workbench. The first release does not add registration or password recovery to
the visible workflow.

### Chat Workbench

The protected `/chat` route is the main product surface:

- A session sidebar lists conversation title, last activity, and message count.
- A new-session command creates a web-channel session and selects it.
- The central pane shows the selected session's message history.
- The composer supports multiline input, send, stop generation, and retry after
  a failed or interrupted answer.
- Assistant messages expose citation markers and feedback controls after the
  backend has assigned an assistant message UUID.
- Selecting a citation opens its available source metadata in a detail panel.

Empty states distinguish between no sessions, an empty selected session, and a
session that cannot be loaded. Dynamic content must not resize the principal
layout controls or overlap the composer.

### Responsive Layout

Desktop uses three functional regions: a roughly 280-pixel session sidebar, a
flexible chat pane, and an optional roughly 360-pixel citation panel. The
citation panel is not reserved when closed.

On narrow screens, the chat pane remains the primary surface. The session list
and citation detail become independent drawers so they never compress message
content below a readable width.

## Visual Direction

The product should read as a quiet enterprise workbench rather than a marketing
site. Use a light neutral canvas, dark neutral text, restrained borders, and a
blue-green accent for primary actions and active streaming state. Avoid large
decorative cards, gradients, oversized headings, or a one-hue palette.

Use the existing icon library selected during implementation for familiar
commands such as create, send, stop, retry, close, and sign out. Unfamiliar icon
buttons require tooltips. Interactive elements need visible keyboard focus,
adequate contrast, semantic labels, and stable dimensions.

## Architecture

The frontend follows the repository's intended separation of concerns:

```text
src/
  api/          Typed REST transport, response unwrapping, and SSE transport
  components/   Reusable presentation and chat interaction components
  router/       Routes and authentication guards
  stores/       Authentication and conversation application state
  types/        Backend response and SSE event contracts
  views/        Login and workbench route composition
```

Views compose workflows but do not parse transport payloads or reproduce
backend rules. API modules own HTTP concerns. Stores coordinate state and
actions. Components receive typed data and emit user intent.

Use Vue 3 with TypeScript, Vue Router, and Pinia. Use native `fetch` for REST
and streaming so the same authorization mechanism can be applied to the POST
SSE endpoint. A browser `EventSource` is unsuitable because this endpoint
requires a POST body and bearer authorization header.

## Component Boundaries

### Route Views

- `LoginView` owns the login form and redirect behavior.
- `ChatWorkbenchView` composes navigation, session selection, message history,
  citation detail, composer actions, and responsive drawers.

### Chat Components

- `SessionSidebar` renders session summaries and emits selection or creation.
- `MessageList` renders stable message and stream states and maintains sensible
  scroll behavior.
- `MessageItem` presents one user or assistant message.
- `ChatComposer` owns draft input and exposes send, stop, and retry commands.
- `CitationPanel` presents citation metadata without interpreting retrieval
  relevance as a business decision.
- `FeedbackControl` collects rating, category, optional comment, and optional
  citation reference for a persisted assistant message.

Components should remain small and communicate through typed props and events.
Application state must not be duplicated in component-local copies.

## Data Contracts

Frontend types mirror the existing API envelope and payload shapes:

- `ApiResponse<T>` contains `success`, `code`, `message`, `data`, and `trace_id`.
- Authentication returns `access_token`, expiry, and a user profile.
- Session list and detail endpoints return summaries and persisted messages.
- Assistant messages may contain citation dictionaries returned by the RAG
  service.
- Feedback requires a persisted message UUID, rating from 1 through 5, a valid
  category, and optional comment or citation ID.

The client must unwrap successful envelopes in one place. Failed envelopes are
converted into a typed application error carrying the backend code, message,
HTTP status, and trace ID when available.

## Authentication State

Store the access token and the minimum user profile needed by the UI in
`localStorage`. Pinia hydrates this state during application startup. Protected
routes require a token; guest routes redirect authenticated users to `/chat`.

Any authenticated request that receives HTTP 401 clears local authentication
state and navigates to login. Logout calls the stateless backend endpoint when
possible, then always removes local credentials. The frontend does not attempt
to decode authorization rules from the JWT or treat local role data as a
security boundary.

## Conversation State

The conversation store owns:

- session summaries and pagination state;
- the selected session UUID and its loaded detail;
- per-workflow loading and error states;
- one active stream controller and stream status;
- the currently selected citation;
- the last failed or interrupted question available for retry.

Only one stream may be active in a selected session. Sending is disabled while
that stream is active. Switching sessions aborts the current stream before the
new session is loaded so events cannot update the wrong conversation.

## Streaming Protocol

Submitting a question creates an optimistic user message and an empty transient
assistant message, then starts a `fetch` request to
`POST /api/v1/sessions/{session_uuid}/chat/stream`.

The SSE parser must be independent of the store and support arbitrary network
chunk boundaries, multiple events in one chunk, CRLF or LF delimiters, and a
final buffered event. It handles the existing server events as follows:

- `metadata`: replace the optimistic user identity with the persisted user
  message UUID and attach initial citations to the transient assistant message.
- `delta`: append text to the active assistant message without replacing
  already-rendered content.
- `heartbeat`: record connection activity only; do not render a chat message.
- `done`: assign the persisted assistant message UUID, token counts, finish
  reason, and final citations, then mark the stream complete.
- `error`: preserve received text, mark the assistant answer interrupted, and
  expose retry.

The stream is also interrupted if the HTTP request fails, the connection closes
without `done`, parsing fails, or the user cancels it. `AbortController` is used
for explicit stop, session changes, logout, and view destruction. User-initiated
cancellation is presented as stopped rather than as an unexpected system error.

Retry sends the original complete question as a new chat turn. It never appends
a new stream to the partial answer. After completion or interruption, the store
may refresh the selected session detail to reconcile optimistic state with the
backend's persisted truth.

## Citation Behavior

Citation markers use the backend `citation_id`, such as `C1`. Selecting one
opens a detail panel with the metadata present in the response, including source
filename, section or page, excerpt, and relevance information when provided.
Missing optional fields are omitted rather than replaced with invented values.

The frontend does not fetch or expose backend storage paths as downloadable
public resources. Citation feedback passes the selected citation ID only when
the user explicitly targets that citation.

## Feedback Behavior

Feedback controls are disabled until an assistant message has a persisted UUID
and its stream is complete. The form supports the backend category set, a
rating from 1 through 5, an optional comment, and an optional citation ID.

Submission has explicit pending, success, validation-error, and retry states.
The first slice prevents duplicate submission from the same rendered message in
the current client session, while the backend remains the authority on accepted
feedback.

## Error Handling

- HTTP 401 clears authentication and redirects to login.
- Backend envelope errors show their message and expose the trace ID in a
  secondary detail for support diagnostics.
- Session list failure keeps the workbench usable and offers reload.
- Session detail failure does not discard the sidebar.
- Stream failure preserves partial content and the original question for retry.
- Feedback failure remains local to its message and does not disrupt chat.
- Empty or over-500-character chat input is blocked before transport, matching
  the configured product contract currently documented by the backend.

Error messages must be announced accessibly without taking keyboard focus away
from the user's current task.

## Testing Strategy

### Unit Tests

- API envelope success and structured error conversion.
- Authorization header application and 401 callback behavior.
- SSE parsing across split fields, split delimiters, multiple events, CRLF, and
  final buffers.
- Authentication hydration, login, logout, and route guards.
- Conversation loading, optimistic messages, metadata/delta/done transitions,
  cancellation, failure, session switching, and retry.
- Feedback eligibility and payload construction.

### Component Tests

- Login validation and pending state.
- Session selection and empty states.
- Incremental assistant rendering and stop/retry controls.
- Citation selection and accessible citation detail.
- Feedback pending, success, and failure behavior.

### End-to-End Tests

Use deterministic network fixtures for login, session creation, session history,
and a chunked SSE response. Verify the complete browser workflow without a live
LLM. A later full-stack smoke test will exercise the real Docker services.

## Documentation Impact

Implementation must update the root README, frontend README, API-facing run
instructions, and relevant architecture documentation so installation,
environment variables, development commands, frontend boundaries, and SSE
behavior match the delivered code.

## Out of Scope

- Registration and password recovery UI.
- Knowledge upload, status, detail, and deletion UI.
- Administrator dashboards and statistics.
- Multiple knowledge-base selection, intent routing, hybrid retrieval, or
  suggested follow-up questions.
- Offline persistence of conversation data.
- Rendering arbitrary server-provided HTML.

These exclusions keep the slice independently testable and ensure the mandatory
customer chat workflow is complete before broader management surfaces are
added.

# Frontend Product Experience Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Polish the Vue frontend into a more coherent AI customer service product experience.

**Architecture:** Keep the existing page/component structure and improve presentation in place. Add a small shared auth-shell pattern locally in the auth views, enhance existing chat affordances, and adjust page-level CSS without changing API contracts.

**Tech Stack:** Vue 3, TypeScript, Pinia, Vue Router, Vite, Vitest, Vue Test Utils, lucide-vue-next.

## Global Constraints

- Do not change backend APIs, authentication behavior, RAG logic, or SSE protocol handling.
- Do not introduce a UI framework.
- Keep existing Vue 3, TypeScript, Pinia, lucide-vue-next, and Vite patterns.
- Keep changes focused to frontend components, styles, and tests.
- Preserve accessibility labels for key actions.

---

### Task 1: Lock User-Visible UX Expectations

**Files:**
- Modify: `frontend/tests/components/login-view.spec.ts`
- Modify: `frontend/tests/components/chat-workbench.spec.ts`

**Interfaces:**
- Consumes: current `LoginView` and `ChatWorkbenchView` behavior.
- Produces: component tests asserting product intro copy and knowledge navigation.

- [ ] Add a login test asserting the entry page names the product and describes the secure workbench.
- [ ] Add a chat test asserting authenticated users can navigate to knowledge management from the workbench header.
- [ ] Run targeted tests and confirm they fail before implementation.

### Task 2: Refine Auth Entry Pages

**Files:**
- Modify: `frontend/src/views/LoginView.vue`
- Modify: `frontend/src/views/RegisterView.vue`

**Interfaces:**
- Consumes: existing auth store methods and redirect handling.
- Produces: clearer auth pages with unchanged form submission behavior.

- [ ] Add product context, form subtitles, helper text, and better loading labels.
- [ ] Replace duplicated flat panel styling with a two-column auth shell that collapses cleanly on mobile.
- [ ] Keep existing input ids, validation messages, and route behavior.
- [ ] Run login component tests.

### Task 3: Refine Chat Workbench

**Files:**
- Modify: `frontend/src/views/ChatWorkbenchView.vue`
- Modify: `frontend/src/components/chat/ChatComposer.vue`
- Modify: `frontend/src/components/chat/MessageItem.vue`
- Modify: `frontend/src/components/chat/SessionSidebar.vue`

**Interfaces:**
- Consumes: existing conversation store fields and emitted events.
- Produces: clearer navigation, empty states, stream status, and message layout.

- [ ] Add a knowledge management header action.
- [ ] Improve sidebar title, active row treatment, and empty state copy.
- [ ] Improve composer placeholder, count treatment, and disabled explanation.
- [ ] Improve assistant/user message chrome while preserving safe text rendering.
- [ ] Run chat component tests.

### Task 4: Refine Knowledge And Admin Pages

**Files:**
- Modify: `frontend/src/views/knowledge/KnowledgeManagementView.vue`
- Modify: `frontend/src/views/admin/AdminDashboardView.vue`

**Interfaces:**
- Consumes: existing knowledge and admin API modules.
- Produces: clearer document upload/list and admin operational screens.

- [ ] Tighten upload section copy, button states, and file metadata.
- [ ] Improve document cards and status badges for scanability.
- [ ] Improve admin tab bar, stat cards, session rows, and detail overlay.
- [ ] Keep existing API calls and pagination behavior unchanged.

### Task 5: Verify

**Files:**
- Modify as needed only if tests reveal regressions.

**Interfaces:**
- Consumes: completed UI changes.
- Produces: passing verification.

- [ ] Run `npm run test:unit -- tests/components/login-view.spec.ts tests/components/chat-workbench.spec.ts`.
- [ ] Run `npm run build`.
- [ ] Inspect `git diff -- frontend docs/superpowers` and summarize changed files.

# Frontend

Vue 3 + TypeScript customer chat workbench for login, protected routing, streaming chat, citations, feedback, and session history.

## Run

```bash
cd frontend
npm install
npm run dev
```

Set `VITE_API_BASE_URL` to point at the backend API, for example `http://localhost:8000/api/v1`. When it is unset, the client uses same-origin API paths.

## Verify

```bash
npm run lint
npm run test:unit
npm run build
npm run test:e2e
```

## Notes

- `src/api/` contains typed REST and SSE clients.
- `src/components/` contains the chat workbench UI.
- `src/router/` handles protected and guest-only routes.
- `src/stores/` owns auth and conversation state.
- `tests/` contains unit and Playwright coverage.

The streaming client uses `POST` SSE rather than `EventSource`, supports `AbortController` cancellation, and preserves backend `event: error` payloads. Feedback is only enabled for completed assistant responses, and citation-specific feedback can target a cited source only when the assistant message already exposes that citation.

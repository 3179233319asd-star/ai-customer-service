# Frontend

Vue3 + TypeScript frontend for customer chat, citation display, feedback, session history, knowledge management, and admin views.

## Layout

- `src/api/`: typed REST and SSE clients.
- `src/components/`: reusable UI components.
- `src/router/`: route definitions.
- `src/stores/`: Pinia state modules.
- `src/types/`: shared TypeScript types.
- `src/views/`: page-level views.
- `tests/`: unit and end-to-end tests.

Business rules should remain on the backend. The frontend owns presentation, state, and user interaction.


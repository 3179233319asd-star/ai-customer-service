# Frontend Product Experience Design

## Goal

Improve the Vue frontend so the AI customer service system feels like one coherent product across authentication, chat, knowledge management, and admin workflows.

## Scope

- Refine login and register pages with clearer product context, validation placement, loading states, and consistent visual hierarchy.
- Improve the chat workbench header, navigation actions, empty states, live stream status, message presentation, citation panel, and mobile drawer behavior.
- Make knowledge management easier to scan by strengthening the upload affordance, document status badges, list spacing, and failure states.
- Make the admin dashboard feel like an operational console with clearer tabs, stat cards, session rows, and detail overlay structure.

## Constraints

- Do not change backend APIs, authentication behavior, RAG logic, or SSE protocol handling.
- Do not introduce a UI framework.
- Keep existing Vue 3, TypeScript, Pinia, lucide-vue-next, and Vite patterns.
- Keep changes focused to frontend components, styles, and tests.
- Preserve accessibility labels for key actions.

## Design Direction

Use a restrained operational SaaS style: calm, dense, readable, and built for repeated work. The visual system should use a neutral canvas, high-contrast surfaces, teal action color, small radii, clear focus rings, and measured motion. The UI should avoid marketing-style hero composition inside the app.

## Validation

- Add or update frontend component tests for user-visible UX guarantees.
- Run targeted component tests.
- Run `npm run build`.

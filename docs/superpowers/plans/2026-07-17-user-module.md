# User Module Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first production-grade user module: registration, login, JWT authentication, password hashing, profile, logout, daily usage statistics, validation, exceptions, and API docs.

**Architecture:** Keep API routes thin, place business rules in services, database queries in repositories, persistence structure in ORM models, and request/response contracts in schemas. JWT remains stateless; logout acknowledges client-side token discard because the current database schema has no token revocation table.

**Tech Stack:** FastAPI, Pydantic v2, SQLAlchemy async ORM, PyJWT, bcrypt, pytest, SQLite test dependency override.

## Global Constraints

- Business logic must not live in API routes.
- Core authentication secrets and token settings must come from environment-backed `Settings`.
- Passwords must be hashed and never returned.
- All JSON APIs use `ApiResponse`.
- Implement only the current user module and minimal ORM tables it needs.
- Update README and API documentation after implementation.

---

### Task 1: User Module Tests

**Files:**
- Create: `backend/tests/test_user_module.py`

**Interfaces:**
- Consumes: `create_app(settings: Settings) -> FastAPI`
- Produces: failing behavior tests for `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/logout`, `/api/v1/users/me`, and `/api/v1/users/me/daily-usage`

- [ ] Write tests that create an in-memory SQLite async database, override `get_db_session`, and exercise the public API through `TestClient`.
- [ ] Run `python -m pytest backend/tests/test_user_module.py -q` and confirm failures are caused by missing user module routes/models/dependencies.

### Task 2: Models, Security, Repository, Service

**Files:**
- Create: `backend/app/models/user.py`
- Create: `backend/app/models/daily_usage.py`
- Modify: `backend/app/models/__init__.py`
- Create: `backend/app/repositories/user_repository.py`
- Create: `backend/app/repositories/daily_usage_repository.py`
- Create: `backend/app/services/user_service.py`
- Modify: `backend/app/core/security.py`
- Modify: `backend/app/core/exceptions.py`
- Modify: `backend/requirements.txt`

**Interfaces:**
- Produces: `UserService.register_user`, `UserService.authenticate_user`, `UserService.get_current_user_profile`, `UserService.get_daily_usage`
- Produces: `create_access_token`, `hash_password`, `verify_password`

- [ ] Add ORM mappings for `users` and `daily_usage` matching the MySQL schema fields needed by this module.
- [ ] Add password hashing and token creation helpers.
- [ ] Add repositories for email/uuid lookup, user creation, login timestamp update, and daily usage lookup.
- [ ] Add service-level errors for duplicate users, invalid credentials, and inactive users.
- [ ] Run the user module tests and iterate until service-level behavior passes via API.

### Task 3: API Routes, Dependencies, Public Paths

**Files:**
- Create: `backend/app/schemas/user.py`
- Create: `backend/app/api/v1/endpoints/auth.py`
- Create: `backend/app/api/v1/endpoints/users.py`
- Modify: `backend/app/api/v1/router.py`
- Modify: `backend/app/api/deps.py`
- Modify: `backend/app/core/config.py`

**Interfaces:**
- Produces public routes: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`
- Produces protected routes: `POST /api/v1/auth/logout`, `GET /api/v1/users/me`, `GET /api/v1/users/me/daily-usage`

- [ ] Add Pydantic request/response schemas with email and password validation.
- [ ] Add route handlers that call `UserService` and return `ApiResponse`.
- [ ] Add `get_current_user` dependency that resolves JWT claims to an active database user.
- [ ] Add register/login to `Settings.public_paths`.
- [ ] Run `python -m pytest backend/tests/test_user_module.py -q`.

### Task 4: Documentation and Full Verification

**Files:**
- Modify: `docs/API_DOCUMENTATION.md`
- Modify: `backend/README.md`
- Modify: `README.md`

**Interfaces:**
- Produces synchronized API and project documentation.

- [ ] Document auth endpoints, request/response examples, public/protected route behavior, and logout semantics.
- [ ] Update current status in README files.
- [ ] Run `python -m pytest backend/tests -q`.
- [ ] Self-review against the user requirements and report any remaining gaps.

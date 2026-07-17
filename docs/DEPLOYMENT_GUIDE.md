# Deployment Guide

## Planned Environments

- Local development.
- Docker Compose development.
- Production deployment with external MySQL, persistent Chroma storage, and managed secrets.

Runtime configuration must come from environment variables.

## Backend Runtime

Install dependencies:

```bash
python -m pip install -r backend/requirements.txt
```

Run the API:

```bash
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

For local development:

```bash
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000 --reload
```

## Required Backend Configuration

Core settings are loaded from environment variables or `.env`:

- `APP_NAME`
- `APP_ENV`
- `APP_DEBUG`
- `API_V1_PREFIX`
- `CORS_ORIGINS`
- `JWT_SECRET_KEY`
- `JWT_ALGORITHM`
- `MYSQL_HOST`
- `MYSQL_PORT`
- `MYSQL_DATABASE`
- `MYSQL_USER`
- `MYSQL_PASSWORD`
- `DATABASE_URL`

Production deployments must replace placeholder secrets from `.env.example`, especially `JWT_SECRET_KEY`, database credentials, LLM keys, and embedding keys.

## Health Check

Use `GET /api/v1/health` for load balancer and deployment checks. The endpoint returns `degraded` when the API process is alive but MySQL is unavailable.

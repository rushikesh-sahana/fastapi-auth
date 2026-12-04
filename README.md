# FastAPI Auth Service

Production-ready FastAPI + PostgreSQL authentication service (register, login, refresh, JWT).

## Architecture (SOLID)

```
app/
├── api/            # HTTP layer: routers + dependency wiring (composition root)
│   ├── dependencies.py
│   └── v1/endpoints/{auth,users}.py
├── core/           # config, security abstractions, domain exceptions
├── db/             # engine/session + declarative Base
├── models/         # SQLAlchemy ORM models
├── repositories/   # UserRepository (ABC) + SqlAlchemyUserRepository
├── schemas/        # Pydantic request/response models
└── services/       # AuthService (business logic)
```

- **S** – each class has one job (router → service → repository; hashing and token logic are separate classes).
- **O** – add new hashers, token strategies or storage by implementing the abstract classes.
- **L** – any `UserRepository` / `PasswordHasher` / `TokenProvider` is substitutable (tests use an in-memory repository).
- **I** – small focused interfaces.
- **D** – `AuthService` depends on abstractions; concrete classes are wired in `api/dependencies.py`.

## Run with Docker

```bash
cp .env.example .env      # edit secrets
docker compose up --build
```
Docs: http://localhost:8000/docs (disabled when `ENVIRONMENT=production`)

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env      # point POSTGRES_HOST at your Postgres
alembic upgrade head
uvicorn app.main:app --reload
```

## Endpoints

| Method | Path                    | Description                  |
|--------|-------------------------|------------------------------|
| POST   | /api/v1/auth/register   | Create account               |
| POST   | /api/v1/auth/login      | Returns access + refresh JWT |
| POST   | /api/v1/auth/refresh    | Exchange refresh token       |
| GET    | /api/v1/users/me        | Current user (Bearer token)  |
| GET    | /health                 | Liveness check               |

```bash
curl -X POST localhost:8000/api/v1/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"john@example.com","full_name":"John Doe","password":"StrongPass1"}'

curl -X POST localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"john@example.com","password":"StrongPass1"}'

curl localhost:8000/api/v1/users/me -H "Authorization: Bearer <access_token>"
```

## Tests

```bash
pytest
```

## New migration

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## Production notes

- Use a strong `JWT_SECRET_KEY` from a secret manager; never commit `.env`.
- Run behind HTTPS (reverse proxy / load balancer) and set `CORS_ORIGINS` explicitly.
- Add rate limiting on `/auth/login` (e.g. at the proxy or with `slowapi`).
- For refresh-token revocation/rotation, persist `jti` in Postgres or Redis.

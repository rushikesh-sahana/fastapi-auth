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

## Check API process memory

With the app running locally, show memory for its Gunicorn/Uvicorn processes:

```bash
./scripts/memory.sh
```

`RSS_KB` is resident RAM and `VSZ_KB` is virtual memory, both in KB. To inspect
a specific process, pass its PID: `./scripts/memory.sh <PID>`. For the Docker
container, use `docker stats <container>` (or `docker compose stats api`).

The `/api/v1/leaks/leak` demo deliberately retains a bounded batch of objects,
saves a `tracemalloc` `.snapshot` after each request, and returns the top live
object types reported by `objgraph`. For example:

```bash
curl 'http://localhost:8000/api/v1/leaks/leak?count=20000'
```

Call it repeatedly to grow the retained objects and compare the returned
snapshot paths. The `count` parameter is limited to 100,000 per request. To
also save a snapshot when a worker's RSS reaches a threshold, set these
environment variables before starting the app:

```bash
MEMORY_DUMP_THRESHOLD_MB=500
MEMORY_DUMP_INTERVAL_SECONDS=30
MEMORY_DUMP_DIR=memory_dumps
```

The RSS monitor is disabled by default. When enabled, each worker saves one
`.snapshot` file under the project directory's `memory_dumps/` folder after
crossing the threshold. Analyze a snapshot
with Python's `tracemalloc.Snapshot.load()`; it records traced allocation sites,
not the contents of every object. Tracing starts when the app starts, so earlier
allocations are not included.

To inspect live Python object counts with `objgraph`, call:

```bash
curl 'http://localhost:8000/api/v1/leaks/objects?limit=20'
```

This reports the most common object types and their counts; it does not report
bytes per type. After creating leak-demo objects, generate a reference graph for
one retained `Employee`:

```bash
curl 'http://localhost:8000/api/v1/leaks/backrefs'
```

The response gives the path to a `.dot` graph in `memory_dumps/`. Render it with
Graphviz, for example `dot -Tpng memory_dumps/<graph>.dot -o backrefs.png`.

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
- API requests use global middleware and a per-process token bucket: 5 requests
  per minute per IP when no valid access token is present, or per user ID when
  one is present. Configure it with `RATE_LIMIT_*` environment variables. The
  in-memory limiter is bounded and expires idle buckets; run one worker per
  instance or move the bucket store to Redis with an atomic operation before
  using multiple workers/instances. Set `RATE_LIMIT_TRUSTED_PROXIES` to trusted
  proxy IPs/CIDRs before relying on `X-Forwarded-For`; otherwise the socket peer
  address is used.
- Select the limiter backend with `RATE_LIMIT_BACKEND=memory` (default) or
  `RATE_LIMIT_BACKEND=redis`. For Redis, set `RATE_LIMIT_REDIS_URL`, for example
  `redis://localhost:6379/0`. The Redis backend uses one atomic Lua operation
  for refill/check/consume and sets a TTL on bucket keys. It checks Redis during
  startup and defaults to fail closed (`503`) during Redis outages; set
  `RATE_LIMIT_REDIS_FAILURE_MODE=open` only if allowing requests during an
  outage is the intended availability policy. Configure Redis authentication,
  TLS, and network access. Prefer a dedicated Redis deployment with a memory
  limit and `noeviction` policy; key eviction can reset a client's bucket.
- For refresh-token revocation/rotation, persist `jti` in Postgres or Redis.

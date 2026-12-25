# Multi-Instance Rate Limiting Tasks

Tasks are ordered by dependency. Complete each task and record its result before moving to the next. The initial tasks fix and verify the Redis path; later tasks add multi-instance and operational coverage.

**Status key:** Not started · In progress · Done · Blocked


## Task 1 — Status: Done

### Task 1: Fix Redis Lua key passing

**Scope**

- In `app/core/redis_rate_limiter.py`, pass the generated Redis bucket key through the Redis script call’s `keys` argument.
- Keep the Lua script arguments aligned with its expected capacity, refill rate, and TTL values.
- Confirm the response tuple is converted to the expected `RateLimitResult` fields.

**Done when**

- A Redis-backed `consume()` call reaches the Lua script with one bucket key.
- The first request to a fresh bucket succeeds and creates the expected prefixed key.

**Verification**

- Through the test API, five requests succeeded and the sixth returned `429`.
- Confirmed a key was created under the `fastapi-auth:ratelimit-test:` prefix in Redis.

**Depends on:** None

## Task 2 — Status: Done

### Task 2: Set up isolated Redis test services

**Changes made**

- Added `docker-compose.ratelimit-test.yml` with isolated Redis, Postgres, and two API services.
- Configured both API instances to use the same Redis URL, test-only key prefix, and rate-limit policy. Exposed API ports `8001` and `8002`; Redis and Postgres remain private to the Compose network.
- Added health checks and startup dependencies. API startup is serialized because both processes otherwise race while initializing the database schema.
- Validated the Compose configuration and built both API images.

**Blocker**

- Fixed the original migration defect: `0002_add_locking_examples.py` now creates `posts` before `post_likes`, and the fresh-install user ID schema matches the current `User` model (`BigInteger` identity).
- Runtime verification: user confirmed both API instances are running with the test services.

**Scope**

- Add Redis and two API instances to the local test environment, either in Compose or a separate test Compose file.
- Expose the API instances on separate ports, for example `8001` and `8002`.
- Configure both instances with the same Redis URL, key prefix, bucket policy, backend, and failure mode.
- Add Redis health checks and API startup dependencies appropriate to closed-mode startup checks.
- Keep test Redis data isolated from other environments.

**Done when**

- Redis and both API instances start successfully in the test environment.
- Both API instances report healthy and can reach the same Redis service.
- Test credentials and URLs are not committed to version control.

**Depends on:** Task 1

## Task 3 — Status: Done

### Task 3: Implement and verify local load balancing

**Changes made and verified**

- Added `nginx/ratelimit-test.conf` and an Nginx service to `docker-compose.ratelimit-test.yml`.
- Nginx listens on host port `8080` and uses round-robin across `api-1` and `api-2`; the direct diagnostic ports remain `8001` and `8002`.
- Added upstream address/status access logging, passive failure handling, and retries to the other API instance. Nginx temporarily avoids an upstream after a connection or gateway failure; the API services have startup health checks.
- Verified requests through Nginx reached both API container addresses. Stopped `api-1` temporarily and confirmed Nginx served `/health` from `api-2`.
- Sent six requests to `/api/v1/posts/1` through Nginx: five returned `200`, then the sixth returned `429`, confirming requests through the proxy use the shared Redis limiter.
- Corrected Nginx’s container health check to use `127.0.0.1`; confirmed Nginx reports healthy and `/health` returns `200` through port `8080`.
- Added `scripts/test_rate_limit_lb.sh` to automate preflight, round-robin, failover, Redis limit/header, refill, and concurrent one-token race checks. The race test leaves exactly one token and launches requests through Nginx at the same time; it requires one `200`, one `429`, and evidence that both API instances received the competing requests. Verified the script passes end to end.
- Run it from the project root with `./scripts/test_rate_limit_lb.sh`. It deletes only keys under the configured dedicated rate-limit test prefix before each run.

**Scope**

- Add a local load balancer, such as Nginx or Traefik in the test Compose setup, in front of the two API instances.
- Route the same API paths to both instances and remove unhealthy instances from rotation based on health checks.
- Expose one client-facing test port and keep direct instance ports available for diagnosis.
- Do not require sticky sessions for rate limiting; Redis must share bucket state across whichever instance receives a request.
- Document how to start the stack and verify which instance handled a request, using access logs or a non-sensitive response header if needed.

**Done when**

- Repeated requests through the load balancer reach both healthy API instances.
- If one instance is stopped or marked unhealthy, requests continue to the healthy instance.
- Requests through the load balancer for one identity still consume one shared Redis bucket.

**Depends on:** Task 2

## Task 4 — Status: Not started

### Task 4: Choose and verify a safe test endpoint

**Scope**

- Select a repeatable, non-mutating GET endpoint under `API_V1_PREFIX`.
- Confirm middleware applies rate limiting to it.
- Prepare a valid access token for user-key tests and requests without a valid token for IP-key tests.
- Define how client identity stays stable while routing requests across both instances.

**Done when**

- The endpoint returns its normal success response below the limit.
- Tests can reliably use the same user or IP bucket across both API ports.
- Proxy headers are only used with an explicitly configured trusted proxy in proxy-based tests.

**Depends on:** Task 2

## Task 5 — Status: Not started

### Task 5: Add focused Redis limiter tests

**Scope**

Test the Redis limiter against disposable Redis for:

- Fresh bucket capacity and rejection after tokens are exhausted
- Remaining, limit, and retry-after response values
- Refill rate and maximum bucket capacity
- Idle key expiry and key-prefix isolation
- Two limiter clients sharing one Redis bucket
- Concurrent token consumption without over-allowing available tokens
- Redis errors mapping to closed-mode errors and open-mode pass-through behavior at middleware level

Use small test policy values. Keep concurrency assertions short enough that refill during the test is either controlled or accounted for.

**Done when**

- Each listed behavior has a repeatable test with clear assertions.
- Tests use disposable Redis state and do not clear a shared Redis database.

**Depends on:** Tasks 1 and 2

## Task 6 — Status: Not started

### Task 6: Add two-instance integration coverage

**Scope**

- Run two actual API processes or containers against the same disposable Redis service.
- Alternate requests to both ports while preserving one identity.
- Verify the combined number of successful requests matches available tokens, followed by `429` when depleted.
- Verify refill restores tokens at the configured rate.
- Repeat with concurrent requests split across both instances.
- Capture response headers and status counts from both ports.

**Done when**

- The caller cannot obtain a separate full allowance from each instance.
- Concurrent requests do not exceed available tokens, accounting for refill.
- Both instances report consistent shared-bucket behavior.

**Depends on:** Tasks 4 and 5

## Task 7 — Status: Not started

### Task 7: Test client identity and proxy handling

**Scope**

- Verify valid bearer tokens select a user bucket across both instances.
- Verify invalid or expired bearer tokens fall back to IP bucket selection.
- Verify direct peer addresses select the expected IP bucket.
- If a proxy is used, verify trusted forwarded addresses are honored and forged forwarding headers from untrusted peers are ignored.

**Done when**

- Each identity case maps to the expected shared bucket.
- Untrusted clients cannot rotate IP buckets by supplying `X-Forwarded-For`.

**Depends on:** Tasks 4 and 6

## Task 8 — Status: Not started

### Task 8: Verify Redis outage and recovery behavior

**Scope**

- Simulate Redis unavailability in the isolated test environment.
- Closed mode: verify startup fails when Redis is unavailable and runtime requests return `503` with `Retry-After: 1`.
- Open mode: verify startup warning and API pass-through while Redis is unavailable.
- Restore Redis and verify both instances resume shared limiting without restart.

**Done when**

- Startup and runtime behavior match the configured failure mode.
- Recovery is confirmed across both API instances.
- Outage traffic is reported separately from normal limiter results.

**Depends on:** Task 2

## Task 9 — Status: Not started

### Task 9: Run load and inspect Redis state

**Scope**

- Run a short burst test and a sustained test through both instances.
- Record request rate, concurrency, per-instance routing, status counts, API latency, Redis latency, Redis connection use, and errors.
- Inspect only the test key prefix for key creation, TTL refresh, and expiry.
- Compare observations with configured capacity, refill, and connection limits.

**Done when**

- Results include enough data to explain allowed, rejected, and failed requests.
- No unexplained over-consumption or Redis errors remain.
- The test does not use broad destructive Redis cleanup commands on shared services.

**Depends on:** Tasks 6, 7, and 8

## Task 10 — Status: Not started

### Task 10: Publish test results and rollout follow-ups

**Scope**

- Record commit, environment, Redis topology, policy values, identity type, load settings, status counts, timing, errors, and pass/fail result for each task.
- List unresolved defects and follow-up work.
- Before production rollout, confirm Redis availability/monitoring, connection sizing, failure-mode choice, and trusted proxy CIDRs.

**Done when**

- Results are reviewable and every task is marked complete, failed with evidence, or blocked with a specific reason.
- Production follow-ups have owners or are clearly listed as outstanding.

**Depends on:** Tasks 1–9

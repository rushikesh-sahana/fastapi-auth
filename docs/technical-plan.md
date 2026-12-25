# Technical Plan: Multi-Instance Rate Limiting

## Objective

Make the Redis token bucket the shared source of truth for all API instances, then verify its behavior with repeatable tests. Each API process may handle a request, but each request for the same user or client IP must consume from the same Redis bucket.

## Target architecture

```mermaid
flowchart LR
    C[Load test client] --> LB[Load balancer or round-robin test driver]
    LB --> A1[FastAPI instance 1\nRedis rate limiter]
    LB --> A2[FastAPI instance 2\nRedis rate limiter]
    A1 -->|Atomic Lua consume\nshared bucket key| R[(Redis)]
    A2 -->|Atomic Lua consume\nshared bucket key| R
    A1 --> S1[API endpoint]
    A2 --> S2[API endpoint]
    R -. health check .-> A1
    R -. health check .-> A2
```

The load balancer can be a real local proxy or a test driver that alternates requests between two API ports. The test driver must preserve the same bucket identity while switching instances.

## Work plan

### 1. Repair and validate the Redis script call
    
In `app/core/redis_rate_limiter.py`, pass the generated Redis key to the registered Lua script using its `keys` argument. The script reads `KEYS[1]`, so this is required for every consume operation.

Confirm that the script call passes exactly one key and the configured capacity, refill rate, and TTL arguments. Confirm the returned Lua values map to `RateLimitResult` as allowed, remaining, and retry-after values.

### 2. Provide a repeatable local multi-instance environment

Add a Redis service and two API services to the local Compose configuration, or create a separate test Compose file so the current profiling services can remain available. Configure both API services identically:

- Redis backend enabled
- Same Redis URL and key prefix
- Same capacity and refill settings
- Same failure mode
- Separate host ports, such as `8001` and `8002`

Use service health checks and startup dependencies so Redis is ready before API startup in closed mode. Keep Redis data isolated to this test environment. A test-specific prefix should prevent collisions with other environments.

### 3. Make endpoint selection deterministic

Select a safe GET route under `API_V1_PREFIX` that can be called repeatedly without changing data. Confirm it is limited by the middleware. If no safe route is suitable, add or use a test-only endpoint in the test environment; do not use a mutating endpoint as the main load target.

Prepare two test identities:

- A valid access token, to exercise user ID bucket selection
- Requests without a valid access token, to exercise IP bucket selection

For IP tests, connect directly or configure the trusted proxy list deliberately. Ensure both requests routed to different API instances still resolve to the same test identity.

### 4. Add automated Redis limiter tests

Create focused tests around the Redis backend and middleware using a disposable Redis service. Cover:

- A fresh bucket allows up to capacity requests
- The next request is rejected with `429`
- Response headers reflect limit, remaining tokens, and retry delay
- Tokens refill at the configured rate and never exceed capacity
- Bucket keys expire after inactivity and are isolated by prefix
- Two limiter clients connected to the same Redis consume one shared bucket
- Concurrent calls do not allow more requests than the available tokens, excluding refill during the test interval
- Redis failure maps to `503` for closed mode and pass-through for open mode

Use small capacities and refill periods in tests to keep execution time short. Avoid relying on real time where a controllable clock or narrowly scoped integration test can make the result deterministic.

### 5. Add cross-instance integration test

Run two actual app processes (or containers) against the same disposable Redis instance. The test driver should alternate requests between ports 8001 and 8002 while preserving the same token or client IP.

Expected sequence for capacity `N` with no meaningful refill during the burst:

1. First `N` requests combined across both instances succeed.
2. The next request to either instance returns `429`.
3. After the refill interval, requests are allowed according to the configured refill rate.

Repeat with concurrent requests distributed across both ports. Record each response status and headers. Validate the combined result, rather than evaluating each instance independently.

### 6. Verify Redis failure and recovery

Use a controlled Redis stop, network disconnect, or test proxy to simulate an outage. Verify both startup and request behavior:

- Closed mode: startup health check fails if Redis is unavailable; runtime Redis errors return `503` with `Retry-After: 1`.
- Open mode: the app starts with Redis unavailable and limited API requests pass through during the outage.
- Recovery: once Redis is reachable, both API instances resume consuming the shared bucket without restart.

Run outage checks only against isolated test services.

### 7. Measure performance and inspect state

Run a short burst and then a sustained load test through both API instances. Capture:

- Requests per second and concurrency
- Success, `429`, `503`, and unexpected status counts
- API and Redis latency distributions
- Redis connection use and errors
- Per-instance request counts

Inspect only the test key prefix to confirm keys are created, refreshed, and expired as expected. Do not use `FLUSHDB` on a shared Redis instance.

## Suggested validation order

1. Correct Lua key passing and run focused Redis limiter tests.
2. Start Redis and one API instance; validate headers, rejection, and refill.
3. Start the second API instance; alternate requests and validate one combined allowance.
4. Run concurrent requests across both instances.
5. Exercise closed-mode and open-mode Redis outage behavior.
6. Run sustained load, inspect metrics and keys, and record results.

## Acceptance criteria

- Both instances point to the same Redis service and use matching policy settings.
- A user or IP receives one shared allowance across instances, not one allowance per instance.
- Lua operations remain atomic under simultaneous requests.
- Success and rejection responses include the expected rate-limit headers; rejected responses include a positive `Retry-After`.
- Refill and idle expiry follow configured settings.
- Closed and open failure modes match their documented behavior and recover after Redis returns.
- Load test results include both API and Redis latency/error observations, with no unexplained over-consumption.

## Operational notes

Use a dedicated Redis instance or isolated database/prefix for tests. Keep test credentials and Redis URLs out of version control. Treat fail-open traffic during an outage as an explicit availability choice and report it separately from normal limiter success. Before production rollout, verify Redis availability, connection sizing, alerting, and the trusted proxy CIDRs used to derive client IPs.

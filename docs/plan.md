# Multi-Instance Rate Limiter Testing Plan

## Goal

Verify that the Redis-backed token bucket applies one shared limit across multiple FastAPI processes or containers, behaves correctly at the configured refill rate, and fails according to the configured Redis failure policy.

## Current implementation notes

- The API selects Redis when `RATE_LIMIT_BACKEND=redis`; otherwise each process has its own in-memory limiter. Multi-instance checks must explicitly use Redis.
- The Redis limiter hashes user/IP bucket identities and runs refill, consumption, and expiry in a Lua script.
- Requests under `API_V1_PREFIX` are limited. A valid bearer access token is keyed by user ID; requests without a usable token are keyed by client IP.
- `429` responses include `Retry-After`, `X-RateLimit-Limit`, and `X-RateLimit-Remaining`. Redis errors return `503` in closed mode and pass through in open mode.
- **Pre-test code check:** `app/core/redis_rate_limiter.py` currently comments out `keys=[redis_key]` in the registered Lua script call. Restore/pass the key before running Redis tests; the script expects `KEYS[1]` and cannot operate correctly without it.
- **Pre-test infrastructure check:** `docker-compose.yml` currently has only Pyroscope and Grafana enabled; it does not start Redis or the API. Provide a reachable Redis instance and two API instances using the same Redis URL and rate-limit settings before the distributed test.

## 1. Prepare an isolated test environment

1. Use a non-production environment and a dedicated Redis database or instance. Do not point tests at production Redis.
2. Start Redis and verify it accepts connections (for example, with `redis-cli ping`). Start two API instances, `api-1` and `api-2`, on separate ports or behind a load balancer.
3. Give both instances identical values for:
   - `RATE_LIMIT_BACKEND=redis`
   - `RATE_LIMIT_REDIS_URL`
   - `RATE_LIMIT_CAPACITY`
   - `RATE_LIMIT_REFILL_TOKENS`
   - `RATE_LIMIT_REFILL_PERIOD_SECONDS`
   - `RATE_LIMIT_REDIS_KEY_PREFIX`
   - `RATE_LIMIT_REDIS_FAILURE_MODE`
4. Choose a small test policy, such as capacity `5`, refill `1` token every `10` seconds, and a short test-only idle TTL. Ensure the idle TTL remains valid under the app’s settings validation. Record the exact values used.
5. Confirm both instances are healthy and can reach Redis. Use an API path under the configured prefix that does not change data, such as a suitable GET endpoint. Keep the same client identity for all requests in a bucket test.
6. Clear only the test key prefix in the dedicated Redis instance before each independent run, or use a fresh test prefix. Never run a broad Redis `FLUSHDB` against a shared instance.

## 2. Baseline and single-instance behavior

1. Send requests below capacity to one instance. Expect `200` (or the endpoint’s normal success code), with `X-RateLimit-Limit` matching capacity and `X-RateLimit-Remaining` decreasing.
2. Continue until the bucket is empty. Expect the next request to return `429`, `X-RateLimit-Remaining: 0`, and a positive `Retry-After`.
3. Wait for the indicated refill interval, then retry. Expect requests to become available at the configured refill rate, up to capacity.
4. Wait long enough to refill fully and confirm the bucket does not exceed capacity.
5. Repeat with a valid bearer token and verify the limit is shared by that user identity, regardless of request source IP. Repeat without a valid token and verify the IP identity is used.

## 3. Cross-instance sharing (primary test)

1. Start with a fresh bucket for one identity.
2. Alternate requests between `api-1` and `api-2` until the configured capacity is consumed.
3. Confirm the combined total allowed across both instances is capacity, and the next request to either instance returns `429`.
4. Repeat with concurrent requests split across both instances. The total successful requests must not exceed the available tokens (allowing for tokens that legitimately refill during a long run).
5. Check response headers from both instances and confirm they describe the same shared bucket state.

**Pass condition:** traffic cannot obtain a separate full allowance from each instance; both instances enforce the same Redis-backed token bucket.

## 4. Atomicity and concurrency

1. Start with a fresh bucket containing a known number of tokens.
2. Launch more simultaneous requests across both instances than the available token count.
3. Count successful and rejected responses. No more requests than the available tokens should be allowed, excluding documented refill during the request burst.
4. Repeat several times with a clean test key to expose race conditions.

## 5. Identity and proxy checks

1. From a direct connection, verify the client IP bucket follows the peer address.
2. If production uses a reverse proxy, configure only the real proxy CIDRs in `RATE_LIMIT_TRUSTED_PROXIES`; test that a trusted proxy’s forwarded client address selects the expected bucket.
3. Send a forged `X-Forwarded-For` value through an untrusted peer and verify it does not let the caller rotate bucket identities.
4. Verify that malformed/expired bearer tokens fall back to IP identity rather than bypassing limiting.

## 6. Redis outage and recovery

Run these checks only in the isolated test environment.

1. **Closed mode:** set `RATE_LIMIT_REDIS_FAILURE_MODE=closed`, interrupt Redis connectivity, and make a limited API request. Expect `503` with `Retry-After: 1`. Restore Redis and verify requests work again.
2. **Open mode:** set `RATE_LIMIT_REDIS_FAILURE_MODE=open`, interrupt Redis connectivity, and make a request. Expect the request to continue to the endpoint. Confirm logs expose the Redis failure so the bypass is visible to operators.
3. Verify startup behavior in both modes: closed mode should prevent the app from starting without Redis; open mode should start with a warning and allow requests while Redis is unavailable.
4. Restore Redis and confirm both instances recover without restart, then verify the shared limit is enforced again.

## 7. Expiry and key isolation

1. Inspect only the dedicated test prefix in Redis. Confirm limiter keys use the configured prefix and a digest rather than raw user/IP identity.
2. Confirm an idle bucket key expires after its effective TTL and that active use refreshes its expiry.
3. Confirm changing the prefix isolates test buckets and that one instance’s configuration mismatch is detected during setup rather than mistaken for a limiter defect.

## 8. Load and operational checks

1. Increase request concurrency and duration gradually while sending traffic through both instances.
2. Record allowed/rejected counts, API latency, Redis command latency, Redis connection usage, CPU, and error rates.
3. Check that limiter latency and Redis connection counts remain within the project’s chosen service objectives and configured connection limits.
4. Run a sustained test long enough to include refill behavior, and a short burst test to check atomic capacity enforcement.
5. Avoid treating a load run as a pass if Redis errors are hidden by fail-open behavior; report allowed requests during an outage separately.

## 9. Results to record

For each run, record:

- Date/time, commit, environment, and API instance count
- Redis version and topology
- Rate-limit settings and test identity type (user or IP)
- Request rate, concurrency, duration, and per-instance routing
- Counts of success, `429`, `503`, and other responses
- Header examples and observed refill timing
- Redis/API latency and any errors or restarts
- Pass/fail result and follow-up issue for each section

## Completion criteria

The test phase is complete when the Redis key argument is passed to the Lua script, both API instances use the same dedicated Redis backend, combined allowance stays within the configured token bucket policy, concurrent requests do not over-consume available tokens, headers and refill behavior match expectations, and both configured outage modes behave as specified.

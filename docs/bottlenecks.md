# Bottlenecks and Failure Points

This document lists the main bottlenecks and operational risks in the current rate-limiting path:

```text
Client → Nginx → FastAPI instances → Redis
```

## Bottlenecks

| Area | Bottleneck or risk | What to monitor |
|---|---|---|
| Redis request path | Every limited API request waits for a Redis Lua operation. Redis latency directly adds to API latency. | Redis command latency, API latency, Redis errors and timeouts |
| Redis availability | Redis is a shared dependency for all API instances. With closed failure mode, Redis errors make limited requests return `503`. | Redis health, restarts, connection failures, `503` count |
| Hot bucket | All requests from one user or IP update the same Redis key. A very busy identity can make one key a hotspot even if the rest of Redis is lightly loaded. | Per-key traffic, Redis CPU, high request latency for that identity |
| Redis capacity and connections | Each API instance has its own Redis connection pool. Total configured connections grow with instance count; too many clients can exhaust Redis connection capacity. | Connected clients, pool errors, configured connections per instance |
| Nginx capacity and availability | Nginx is a single entry point. If it stops, clients cannot reach either healthy API instance through the load balancer. Nginx can also become a throughput or connection bottleneck. | Nginx health, active connections, request rate, `502`/`504` responses |
| Nginx health detection | This setup uses passive upstream failure handling. It reacts when requests fail; it does not actively poll each API health endpoint to remove an unhealthy instance in advance. | Upstream failures, retry counts, time until traffic avoids a failed instance |
| Client IP behind a proxy | Requests from Nginx appear to come from Nginx unless the API trusts the proxy and uses forwarded IP headers. Unrelated unauthenticated clients may therefore share one IP bucket. | Bucket identities and trusted-proxy configuration |
| Rate-limit behavior during outages | Fail-open keeps the API available but bypasses limiting while Redis is down. Fail-closed preserves enforcement but rejects requests with `503`. | Outage duration, requests allowed while open, rejected requests while closed |
| Key growth and eviction | Keys expire after inactivity, but a high number of distinct identities still creates Redis memory pressure. Redis eviction can remove bucket state and restore a client’s allowance. | Key count, memory use, expiry behavior, eviction metrics |
| API-side processing | Rate limiting protects endpoints, but allowed requests still consume API, database, and other dependency capacity. The limiter does not cap concurrent work after admission. | API CPU, worker saturation, database pool wait time, endpoint latency |

## Priority checks

Before a production rollout, verify:

1. Redis availability, latency, memory policy, and connection capacity.
2. Nginx availability and behavior when either API instance fails.
3. That IP-based buckets represent real clients behind the deployed proxy chain.
4. The intended fail-open or fail-closed behavior during Redis outages.
5. API and database capacity under traffic that passes the limiter.

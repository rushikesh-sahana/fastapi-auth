# Rate Limiter Design: From Basics to Advanced

## Contents

1. [What is a rate limiter?](#1-what-is-a-rate-limiter)
2. [Questions to ask first](#2-questions-to-ask-first)
3. [Where to put it](#3-where-to-put-it)
4. [The algorithms](#4-the-algorithms)
5. [Scenarios](#5-scenarios)
6. [What the client receives](#6-what-the-client-receives)
7. [How to answer in an interview](#7-how-to-answer-in-an-interview)
8. [Practice](#practice)

## 1. What is a rate limiter?

It controls how many requests a client can make in a given time, for example "100 requests per minute per user". Extra requests are rejected, usually with `HTTP 429 Too Many Requests`.

It is used to:

- Stop abuse (such as password guessing)
- Protect servers from overload
- Share capacity fairly
- Control cost

## 2. Questions to ask first

- **Limit by what?** User ID, IP address, API key or endpoint.
- **What scale?** One server or many, 1,000 or 1 million requests per second.
- **What happens on excess?** Reject, queue or slow down.
- **How accurate must it be?** A small overshoot is often acceptable.

## 3. Where to put it

```text
Client → API Gateway (rate limiter) → App Servers → Database
                  ↕
                Redis
```

Client-side limits are easy to bypass, so enforce on the server. An API gateway handles general limits, and the application handles business rules like "3 OTPs per 10 minutes".

## 4. The algorithms

### A. Fixed Window Counter

Count requests in each clock minute and reset at the next one.

- **Good:** Very simple and uses little memory.
- **Problem:** With a limit of 100, a user can send 100 at 10:00:59 and 100 at 10:01:00, so 200 pass in about a second.

### B. Sliding Window Log

Store the timestamp of each request. On a new request, remove those older than 60 seconds and count the rest.

- **Good:** Accurate.
- **Problem:** Uses a lot of memory, because every timestamp is stored.

### C. Sliding Window Counter

Keep only two counters and estimate:

```text
estimate = previous × overlap + current
```

Suppose the previous minute had 80 requests, the current one has 30, and we are 25% into it. The estimate is `80 × 0.75 + 30 = 90`, so with a limit of 100 the request is allowed.

- **Good:** Low memory and smooths the boundary problem.
- **Problem:** It is an approximation.

### D. Token Bucket

A bucket holds up to N tokens and refills at a fixed rate. Each request takes one token, and an empty bucket means rejection.

With capacity 10 and refill 1 per second, a user can send 10 at once, then about 1 per second.

- **Good:** Allows short bursts and is memory efficient.
- **Problem:** You have to tune two values.

### E. Leaky Bucket

Requests enter a queue and are processed at a constant rate. If the queue is full, they are dropped.

- **Good:** Gives a smooth output, useful when calling a fragile downstream service.
- **Problem:** Bursts have to wait.

> **Tip:** In an interview, token bucket is a sensible default.

## 5. Scenarios

### Scenario 1: Single server

Keep a hash map in memory: `userId → {tokens, lastRefillTime}`. You don't need a background timer; calculate the refill when a request arrives:

```text
tokens = min(capacity, tokens + elapsed_seconds × refill_rate)
if tokens >= 1: tokens -= 1, allow
else: reject
```

### Scenario 2: Multiple servers

If each of 5 servers counts separately, a user may get 5 times the limit. Store the counters in a shared store such as Redis.

### Scenario 3: Race condition

Two servers read "1 token left" at the same moment and both allow the request. The fix is to make read and update atomic, using a Redis Lua script (or `INCR` for fixed window).

### Scenario 4: Redis goes down

| Strategy | Behaviour | Benefit | Suits |
|---|---|---|---|
| Fail open | Allow requests | Keeps the service available | General APIs |
| Fail closed | Reject requests | Keeps it protected | Login, OTP and payments |

Use replicas, and optionally a local in-memory limit as a backup.

### Scenario 5: Millions of users

Shard Redis by user ID, so each user's counter lives on one shard. Set a TTL on keys so inactive users are removed.

### Scenario 6: One very hot key

One client sending huge traffic can overload a shard. Block it locally or at the edge for a few seconds, or let each server take tokens from Redis in small batches.

### Scenario 7: Multiple regions

| Approach | Trade-off |
|---|---|
| Single global counter | Accurate but slow |
| Per-region limits (say 50 in India and 50 in the US) | Fast but less flexible |
| Local counting with background sync | Allows some overshoot |

### Scenario 8: Several limits together

A request may need to pass all of these: 10 per second, 1,000 per hour, and a higher quota for premium users. Keep these rules in configuration and cache them on each server.

## 6. What the client receives

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
```

A good client waits, then retries with exponential backoff and random jitter, so that everyone doesn't retry at once.

## 7. How to answer in an interview

1. Clarify requirements.
2. Estimate scale (10 million active users × about 100 bytes is roughly 1 GB, before Redis overhead).
3. Draw the high-level design.
4. Choose an algorithm and explain why.
5. Handle distribution, race conditions and failures.
6. Mention monitoring: rejected requests, limiter latency and Redis health.

## Practice

Design a limiter allowing **3 OTP requests per phone number in 10 minutes**. Which algorithm would you choose, and why?

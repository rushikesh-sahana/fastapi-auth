#!/usr/bin/env bash
set -euo pipefail

COMPOSE_FILE="docker-compose.ratelimit-test.yml"
BASE_URL="${BASE_URL:-https://fastapi-auth.localhost:8443}"
RATE_LIMIT_PREFIX=""
RUN_ID="$(date +%s)-$$"
TMP_HEADERS="$(mktemp)"
TMP_DIR="$(mktemp -d)"
API1_STOPPED=0

compose() {
  docker compose -f "$COMPOSE_FILE" "$@"
}

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  exit 1
}

pass() {
  printf 'PASS: %s\n' "$*"
}

clear_test_keys() {
  compose exec -T redis redis-cli --scan --pattern "${RATE_LIMIT_PREFIX}:*" |
    while IFS= read -r key; do
      [[ -n "$key" ]] && compose exec -T redis redis-cli DEL "$key" >/dev/null
    done
}

cleanup() {
  rm -f "$TMP_HEADERS"
  rm -rf "$TMP_DIR"
  if [[ "$API1_STOPPED" -eq 1 ]]; then
    compose start api-1 >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

cd "$(dirname "$0")/.."

for dependency in docker curl awk grep sed sort wc tr seq tail; do
  command -v "$dependency" >/dev/null 2>&1 || fail "Required command not found: $dependency"
done

RATE_LIMIT_PREFIX="$(compose exec -T api-1 printenv RATE_LIMIT_REDIS_KEY_PREFIX | tr -d '\r')"
[[ "$RATE_LIMIT_PREFIX" == "fastapi-auth:ratelimit-test"* ]] || \
  fail "Refusing to clear keys outside the dedicated test prefix: $RATE_LIMIT_PREFIX"

for service in db redis api-1 api-2 nginx; do
  compose ps --status running --services | grep -Fxq "$service" || \
    fail "Compose service '$service' is not running; start the test stack first"
done

curl -fsS "$BASE_URL/health" >/dev/null || fail "Nginx health endpoint is unavailable"
curl -fsS "http://localhost:8001/health" >/dev/null || fail "api-1 health endpoint is unavailable"
curl -fsS "http://localhost:8002/health" >/dev/null || fail "api-2 health endpoint is unavailable"
compose exec -T redis redis-cli ping | grep -Fxq PONG || fail "Redis health check failed"
compose exec -T db pg_isready -U postgres -d auth_db >/dev/null || fail "Postgres health check failed"
pass "Redis, Postgres, Nginx, and both API instances are reachable"

CAPACITY="$(compose exec -T api-1 printenv RATE_LIMIT_CAPACITY | tr -d '\r')"
REFILL_TOKENS="$(compose exec -T api-1 printenv RATE_LIMIT_REFILL_TOKENS | tr -d '\r')"
REFILL_PERIOD="$(compose exec -T api-1 printenv RATE_LIMIT_REFILL_PERIOD_SECONDS | tr -d '\r')"
[[ "$CAPACITY" =~ ^[1-9][0-9]*$ ]] || fail "Invalid RATE_LIMIT_CAPACITY: $CAPACITY"
[[ "$REFILL_TOKENS" =~ ^[1-9][0-9]*$ ]] || fail "Invalid RATE_LIMIT_REFILL_TOKENS: $REFILL_TOKENS"
[[ "$REFILL_PERIOD" =~ ^[1-9][0-9]*$ ]] || fail "Invalid RATE_LIMIT_REFILL_PERIOD_SECONDS: $REFILL_PERIOD"

printf 'Using capacity=%s, refill=%s token(s) per %s second(s), prefix=%s\n' \
  "$CAPACITY" "$REFILL_TOKENS" "$REFILL_PERIOD" "$RATE_LIMIT_PREFIX"

# Delete only test limiter keys under the dedicated test prefix.
clear_test_keys
pass "Cleared prior keys under the dedicated test prefix"

# Confirm Nginx sends requests to both API upstreams using its access log.
for n in 1 2 3 4 5 6; do
  curl -fsS -o /dev/null "$BASE_URL/health?lbprobe=${RUN_ID}-${n}" || \
    fail "Nginx health request $n failed"
done
UPSTREAM_COUNT="$(compose logs --no-color nginx |
  grep -F "lbprobe=${RUN_ID}-" |
  sed -n 's/.*upstream=\([^ ]*\).*/\1/p' |
  sort -u | wc -l | tr -d ' ')"
[[ "$UPSTREAM_COUNT" -ge 2 ]] || fail "Nginx did not log traffic to two distinct API upstreams"
pass "Nginx round-robin requests reached both API instances"

# Stop api-1 and prove that Nginx retries through api-2 after an upstream failure.
API1_ID="$(compose ps -q api-1)"
API2_ID="$(compose ps -q api-2)"
API1_IP="$(docker inspect "$API1_ID" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')"
API2_IP="$(docker inspect "$API2_ID" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')"
compose stop api-1 >/dev/null
API1_STOPPED=1
for n in 1 2 3 4 5 6; do
  status="$(curl -sS -o /dev/null -w '%{http_code}' "$BASE_URL/health?failprobe=${RUN_ID}-${n}")" || \
    fail "Nginx request failed while api-1 was stopped"
  [[ "$status" == 200 ]] || fail "Expected failover HTTP 200, got $status"
done
FAILOVER_LOG="$(compose logs --no-color nginx | grep -F "failprobe=${RUN_ID}-" || true)"
printf '%s\n' "$FAILOVER_LOG" | grep -F "$API1_IP:8000" >/dev/null || \
  fail "Failover log did not show a request attempt to stopped api-1"
printf '%s\n' "$FAILOVER_LOG" | grep -F "$API2_IP:8000" >/dev/null || \
  fail "Failover log did not show requests reaching api-2"
compose start api-1 >/dev/null
API1_STOPPED=0
for attempt in $(seq 1 30); do
  if curl -fsS http://localhost:8001/health >/dev/null 2>&1; then
    break
  fi
  sleep 1
done
curl -fsS http://localhost:8001/health >/dev/null || fail "api-1 did not recover after restart"
pass "Nginx continued serving requests and api-1 recovered after restart"

# Leave exactly one token, then race two requests through the load balancer.
# Both calls use the same client IP bucket, while Nginx sends them to separate APIs.
sleep 6
clear_test_keys
for ((n = 1; n < CAPACITY; n++)); do
  status="$(curl -sS -o /dev/null -w '%{http_code}' \
    "$BASE_URL/api/v1/posts/1?racewarmup=${RUN_ID}-${n}")" || \
    fail "Race-test warmup request $n could not reach the API"
  [[ "$status" == 200 ]] || fail "Race-test warmup request $n should return 200, got $status"
done

RACE_URL_1="$BASE_URL/api/v1/posts/1?raceprobe=${RUN_ID}-1"
RACE_URL_2="$BASE_URL/api/v1/posts/1?raceprobe=${RUN_ID}-2"
curl -sS -o /dev/null -w '%{http_code}' "$RACE_URL_1" >"$TMP_DIR/race-1" &
RACE_PID_1=$!
curl -sS -o /dev/null -w '%{http_code}' "$RACE_URL_2" >"$TMP_DIR/race-2" &
RACE_PID_2=$!
wait "$RACE_PID_1" || fail "First concurrent request failed at the transport layer"
wait "$RACE_PID_2" || fail "Second concurrent request failed at the transport layer"
RACE_STATUS_1="$(cat "$TMP_DIR/race-1")"
RACE_STATUS_2="$(cat "$TMP_DIR/race-2")"
RACE_ALLOWED=0
RACE_REJECTED=0
[[ "$RACE_STATUS_1" == 200 ]] && RACE_ALLOWED=$((RACE_ALLOWED + 1))
[[ "$RACE_STATUS_2" == 200 ]] && RACE_ALLOWED=$((RACE_ALLOWED + 1))
[[ "$RACE_STATUS_1" == 429 ]] && RACE_REJECTED=$((RACE_REJECTED + 1))
[[ "$RACE_STATUS_2" == 429 ]] && RACE_REJECTED=$((RACE_REJECTED + 1))
[[ "$RACE_ALLOWED" -eq 1 && "$RACE_REJECTED" -eq 1 ]] || \
  fail "With one token left, expected one 200 and one 429; got $RACE_STATUS_1 and $RACE_STATUS_2"

RACE_LOG="$(compose logs --no-color nginx | grep -F "raceprobe=${RUN_ID}-" || true)"
RACE_UPSTREAM_COUNT="$(printf '%s\n' "$RACE_LOG" |
  sed -n 's/.*upstream=\([^ ]*\).*/\1/p' | sort -u | wc -l | tr -d ' ')"
[[ "$RACE_UPSTREAM_COUNT" -ge 2 ]] || \
  fail "Concurrent race requests did not reach two distinct API instances"
pass "One-token race across both API instances allowed exactly one request and rejected one"

# Start the ordinary burst check with a fresh test bucket after the race case.
clear_test_keys

# Use the same caller identity (the client IP seen by Nginx) for the full burst.
SUCCESS_COUNT=0
LIMIT_STATUS=""
for ((n = 1; n <= CAPACITY + 1; n++)); do
  status="$(curl -sS -D "$TMP_HEADERS" -o /dev/null -w '%{http_code}' \
    "$BASE_URL/api/v1/posts/1?ratelimitprobe=${RUN_ID}-${n}")" || \
    fail "Rate-limit request $n could not reach the API"
  if [[ "$n" -le "$CAPACITY" ]]; then
    [[ "$status" == 200 ]] || fail "Request $n should be allowed, got HTTP $status"
    SUCCESS_COUNT=$((SUCCESS_COUNT + 1))
  else
    [[ "$status" == 429 ]] || fail "Request after capacity should return 429, got HTTP $status"
    LIMIT_STATUS="$status"
    awk -v expected="$CAPACITY" '{ gsub("\\r", ""); if (tolower($1) == "x-ratelimit-limit:" && $2 == expected) found=1 } END { exit !found }' "$TMP_HEADERS" || \
      fail "429 response is missing the expected X-RateLimit-Limit header"
    awk '{ gsub("\\r", ""); if (tolower($1) == "x-ratelimit-remaining:" && $2 == "0") found=1 } END { exit !found }' "$TMP_HEADERS" || \
      fail "429 response is missing X-RateLimit-Remaining: 0"
    RETRY_AFTER="$(awk '{ gsub("\r", ""); if (tolower($1) == "retry-after:") print $2 }' "$TMP_HEADERS" | tail -n 1)"
    [[ "$RETRY_AFTER" =~ ^[1-9][0-9]*$ ]] || fail "429 response has invalid Retry-After: $RETRY_AFTER"
  fi
done
pass "Shared Redis bucket allowed $SUCCESS_COUNT requests, then returned $LIMIT_STATUS"

sleep "$RETRY_AFTER"
status="$(curl -sS -o /dev/null -w '%{http_code}' \
  "$BASE_URL/api/v1/posts/1?ratelimitrefill=${RUN_ID}")" || \
  fail "Refill request could not reach the API"
[[ "$status" == 200 ]] || fail "Expected a request to pass after Retry-After=$RETRY_AFTER, got HTTP $status"
pass "A request succeeded after the Redis token refill interval"

KEY_COUNT="$(compose exec -T redis redis-cli --scan --pattern "${RATE_LIMIT_PREFIX}:*" | wc -l | tr -d ' ')"
[[ "$KEY_COUNT" -ge 1 ]] || fail "No Redis bucket key found under the test prefix"
pass "Redis contains a bucket key under the dedicated test prefix"
printf '\nAll load-balancer and Redis rate-limit checks passed.\n'

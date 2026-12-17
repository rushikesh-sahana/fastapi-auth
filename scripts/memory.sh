#!/bin/sh
# Show RSS (resident RAM) and VSZ (virtual memory) for the API server processes.
set -eu

if [ "$#" -gt 1 ]; then
  echo "Usage: $0 [PID]" >&2
  exit 2
fi

if [ "$#" -eq 1 ]; then
  pids=$1
else
  # Match common direct commands and `python -m uvicorn`/Gunicorn invocations.
  pids=$(pgrep -f '[g]unicorn|[u]vicorn' || true)
fi

if [ -z "$pids" ]; then
  echo "No Uvicorn/Gunicorn process found. Start the app first, or pass its PID: $0 <PID>" >&2
  exit 1
fi

printf '%-8s %-12s %-12s %s\n' PID RSS_KB VSZ_KB COMMAND
for pid in $pids; do
  if ! kill -0 "$pid" 2>/dev/null; then
    continue
  fi
  ps -p "$pid" -o pid=,rss=,vsz=,args= | awk '{ pid=$1; rss=$2; vsz=$3; $1=$2=$3=""; sub(/^ +/, ""); printf "%-8s %-12s %-12s %s\n", pid, rss, vsz, $0 }'
done

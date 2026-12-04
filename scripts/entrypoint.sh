#!/bin/sh
set -e
echo "Running database migrations..."
alembic upgrade head
echo "Starting application..."
exec gunicorn app.main:app \
  --worker-class uvicorn.workers.UvicornWorker \
  --workers "${WEB_CONCURRENCY:-4}" \
  --bind 0.0.0.0:8000 \
  --access-logfile -

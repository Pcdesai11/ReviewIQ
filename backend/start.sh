#!/bin/sh
set -eu

redis-server --save "" --appendonly no --bind 127.0.0.1 --daemonize yes --port 6379
python -m app.workers.runner &
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8080}"

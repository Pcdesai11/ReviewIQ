FROM python:3.12-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends redis-server \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY start.sh .
RUN sed -i 's/\r$//' start.sh && chmod +x start.sh

ENV PORT=8080
EXPOSE 8080

CMD ["sh", "-c", "redis-server --save '' --appendonly no --bind 127.0.0.1 --daemonize yes --port 6379; python -m app.workers.runner & alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]

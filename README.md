# co-agent (edict-like backend MVP)

MVP vertical slice: **Postgres (SSOT) + SQLAlchemy + Alembic + Redis Streams + FastAPI**, aligned to edict patterns.

## Architecture (write it dead)
- DB (system-of-record): Postgres
- ORM: SQLAlchemy 2.x (async)
- Migrations: Alembic
- Eventing: Redis Streams (`XADD` on stream key) + optional PubSub
- Stream key: `coagent:events` (override via `STREAM_KEY`)

## Run
```bash
# optional config
cp .env.example .env

docker compose up -d --build
```

Apply migration:
```bash
docker compose exec backend alembic -c alembic.ini upgrade head
```

## Verify (Evidence Pack)
1) Health (db + redis + stream_key)
```bash
curl -s http://localhost:${BACKEND_PORT:-8000}/health
```

## WebSocket realtime (v0.2)
Terminal A (connect WS):
```bash
wscat -c ws://localhost:${BACKEND_PORT:-8000}/ws
```

Terminal B (create a task):
```bash
curl -s -X POST http://localhost:${BACKEND_PORT:-8000}/tasks \
  -H 'content-type: application/json' \
  -d '{"title":"hello"}'
```

Expected in Terminal A (example):
```json
{"topic":"task.created","payload":{"id":"...","title":"hello"},"ts":"2026-...Z"}
```

2) API create/get/list
```bash
ID=$(curl -s -X POST http://localhost:8000/tasks -H 'content-type: application/json' -d '{"title":"hello"}' | jq -r .id)
curl -s http://localhost:8000/tasks/$ID | jq
curl -s http://localhost:8000/tasks | jq
```

3) DB evidence (tasks table + JSONB fields)
```bash
docker compose exec postgres psql -U coagent -d coagent -c "\d tasks"
docker compose exec postgres psql -U coagent -d coagent -c "select id,state,flow_log,progress_log,todos from tasks limit 1;"
```

4) Redis Streams evidence (`XADD` happened)
```bash
docker compose exec redis redis-cli XLEN coagent:events
docker compose exec redis redis-cli XRANGE coagent:events - + COUNT 3
```

5) Alembic evidence
```bash
docker compose exec backend alembic -c alembic.ini current
```

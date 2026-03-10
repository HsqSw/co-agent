import asyncio
import json
import secrets
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .db import get_db
from .models.task import Task
from .schemas import TaskCreate, TaskOut
from .services.event_bus import EventBus

app = FastAPI(title="co-agent")


class ConnectionManager:
    def __init__(self) -> None:
        self._conns: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._conns.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._conns.discard(ws)

    async def broadcast_text(self, text_msg: str) -> None:
        # best-effort broadcast; drop broken conns
        async with self._lock:
            conns = list(self._conns)
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_text(text_msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            await self.disconnect(ws)


manager = ConnectionManager()


@app.on_event("startup")
async def _startup_pubsub_listener() -> None:
    # Start one background task to subscribe redis pubsub and forward to WS clients.
    asyncio.create_task(_pubsub_forward_loop())


async def _pubsub_forward_loop() -> None:
    bus = EventBus()
    pubsub = bus.redis.pubsub()
    await pubsub.subscribe("coagent:pubsub:task")

    async for msg in pubsub.listen():
        if msg.get("type") != "message":
            continue
        data = msg.get("data")
        if data is None:
            continue
        # data is a JSON string produced by EventBus.publish
        await manager.broadcast_text(str(data))


@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    bus = EventBus()
    pong = await bus.redis.ping()
    return {"ok": True, "db": True, "redis": pong, "stream_key": settings.stream_key}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await manager.connect(ws)
    try:
        while True:
            # keep connection open; ignore incoming messages
            await ws.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(ws)


@app.post("/tasks", response_model=TaskOut)
async def create_task(payload: TaskCreate, db: AsyncSession = Depends(get_db)):
    task_id = secrets.token_hex(16)
    task = Task(id=task_id, title=payload.title)
    db.add(task)
    await db.commit()
    await db.refresh(task)

    bus = EventBus()
    # event contract: topic + payload + ts
    evt = {
        "topic": "task.created",
        "payload": {"id": task.id, "title": task.title},
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    # Streams uses {topic,payload}; PubSub publishes full event JSON
    await bus.publish(evt["topic"], evt["payload"])
    # additionally broadcast with ts (PubSub message)
    await bus.redis.publish("coagent:pubsub:task", json.dumps(evt))

    return TaskOut(**task.__dict__)


@app.get("/tasks/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, db: AsyncSession = Depends(get_db)):
    task = await db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="task not found")
    return TaskOut(**task.__dict__)


@app.get("/tasks", response_model=list[TaskOut])
async def list_tasks(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Task))).scalars().all()
    return [TaskOut(**t.__dict__) for t in rows]

import secrets

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .db import get_db
from .models.task import Task
from .schemas import TaskCreate, TaskOut
from .services.event_bus import EventBus

app = FastAPI(title="co-agent")


@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    bus = EventBus()
    pong = await bus.redis.ping()
    return {"ok": True, "db": True, "redis": pong, "stream_key": settings.stream_key}


@app.post("/tasks", response_model=TaskOut)
async def create_task(payload: TaskCreate, db: AsyncSession = Depends(get_db)):
    task_id = secrets.token_hex(16)
    task = Task(id=task_id, title=payload.title)
    db.add(task)
    await db.commit()
    await db.refresh(task)

    bus = EventBus()
    await bus.publish("task.created", {"id": task.id, "title": task.title})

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

from pydantic import BaseModel


class TaskCreate(BaseModel):
    title: str


class TaskOut(BaseModel):
    id: str
    title: str
    state: str
    flow_log: list
    progress_log: list
    todos: list

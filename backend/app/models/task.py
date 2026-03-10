import enum

from sqlalchemy import Enum, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class TaskState(str, enum.Enum):
    planning = "planning"
    review = "review"
    implementation = "implementation"
    done = "done"
    blocked = "blocked"
    rejected = "rejected"


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    state: Mapped[TaskState] = mapped_column(
        Enum(TaskState, name="task_state"), nullable=False, default=TaskState.planning
    )

    # edict-like JSONB logs
    flow_log: Mapped[list] = mapped_column(JSONB, default=list)
    progress_log: Mapped[list] = mapped_column(JSONB, default=list)
    todos: Mapped[list] = mapped_column(JSONB, default=list)

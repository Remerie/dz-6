from datetime import datetime
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


PositiveId = Annotated[int, Field(gt=0)]
NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Status(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    ON_REVIEW = "on_review"
    DONE = "done"
    REJECTED = "rejected"


class TaskCreate(InputModel):
    title: NonEmptyText
    description: str
    priority: Priority = Priority.MEDIUM
    author_id: PositiveId
    initiator_department_id: PositiveId
    assignee_department_id: PositiveId
    assignee_id: PositiveId | None = None
    due_date: datetime | None = None


class Task(TaskCreate):
    id: PositiveId
    status: Status
    created_at: datetime
    updated_at: datetime


class TaskUpdate(InputModel):
    actor_id: PositiveId
    title: NonEmptyText | None = None
    description: str | None = None
    priority: Priority | None = None
    assignee_id: PositiveId | None = None
    due_date: datetime | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        changes = self.model_fields_set - {"actor_id"}
        if not changes:
            raise ValueError("Укажите хотя бы одно изменяемое поле")
        for field in changes & {"title", "description", "priority"}:
            if getattr(self, field) is None:
                raise ValueError(f"Поле {field} не может быть null")
        return self


class StatusUpdate(InputModel):
    actor_id: PositiveId
    status: Status
    comment: NonEmptyText | None = None


class TaskTransfer(InputModel):
    actor_id: PositiveId
    assignee_department_id: PositiveId


class CommentCreate(InputModel):
    author_id: PositiveId
    text: NonEmptyText


class Comment(CommentCreate):
    id: PositiveId
    task_id: PositiveId
    created_at: datetime

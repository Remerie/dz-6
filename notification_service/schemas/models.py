from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


PositiveId = Annotated[int, Field(gt=0)]


class NotificationEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_type: Literal["task_created", "status_changed", "deadline_near", "task_transferred"]
    task_id: PositiveId
    department_id: PositiveId
    recipient_id: PositiveId | None = None
    status: Literal["new", "in_progress", "on_review", "done", "rejected"] | None = None


class Notification(BaseModel):
    id: PositiveId
    recipient_id: PositiveId | None
    department_id: PositiveId
    text: str
    is_read: bool
    created_at: datetime

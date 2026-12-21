from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


PositiveId = Annotated[int, Field(gt=0)]
NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class AuditEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_type: NonEmptyText
    task_id: PositiveId
    user_id: PositiveId
    data_before: dict | None = None
    data_after: dict | None = None


class AuditRecord(AuditEvent):
    id: PositiveId
    created_at: datetime

from typing import Annotated

from fastapi import APIRouter, Query

from schemas.models import AuditEvent, AuditRecord
from services import audit_service as service


router = APIRouter()


@router.post("/events", response_model=AuditRecord, status_code=201)
def register_event(event: AuditEvent):
    return service.register_event(event)


@router.get("/audit", response_model=list[AuditRecord])
def get_audit(
    task_id: Annotated[int | None, Query(gt=0)] = None,
    actor: Annotated[int | None, Query(gt=0)] = None,
):
    return service.get_audit(task_id, actor)

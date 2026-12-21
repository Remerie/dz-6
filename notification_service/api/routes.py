from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from schemas.models import Notification, NotificationEvent, PositiveId
from services import notification_service as service


router = APIRouter()


@router.post("/events", response_model=Notification, status_code=201)
def receive_event(event: NotificationEvent):
    return service.handle_event(event)


@router.get("/notifications", response_model=list[Notification])
def get_notifications(department: Annotated[int, Query(gt=0)]):
    return service.get_notifications(department)


@router.post("/notifications/{notification_id}/read", response_model=Notification)
def mark_read(notification_id: PositiveId):
    notification = service.mark_read(notification_id)
    if notification is None:
        raise HTTPException(status_code=404, detail="Уведомление не найдено")
    return notification

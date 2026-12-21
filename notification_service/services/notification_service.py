import logging
from datetime import datetime, timezone

from repositories import repository


logger = logging.getLogger("uvicorn.error")


def handle_event(event):
    if event.event_type == "task_created":
        text = f"Создана новая задача №{event.task_id}"
    elif event.event_type == "status_changed":
        text = f"Изменён статус задачи №{event.task_id}"
        if event.status:
            text += f": {event.status}"
    elif event.event_type == "task_transferred":
        text = f"Задача №{event.task_id} передана в другой отдел"
    else:
        text = f"Приближается срок выполнения задачи №{event.task_id}"

    result = repository.add(
        event.department_id,
        event.recipient_id,
        text,
        datetime.now(timezone.utc).isoformat(),
    )
    logger.info("Уведомление отдела %s: %s", event.department_id, text)
    return result


def get_notifications(department_id):
    return repository.get_all(department_id)


def mark_read(notification_id):
    return repository.mark_read(notification_id)

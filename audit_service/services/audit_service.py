from datetime import datetime, timezone

from repositories import repository


def register_event(event):
    return repository.add(
        event.event_type,
        event.task_id,
        event.user_id,
        event.data_before,
        event.data_after,
        datetime.now(timezone.utc).isoformat(),
    )


def get_audit(task_id, actor):
    return repository.get_all(task_id, actor)

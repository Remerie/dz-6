import logging
import os
from datetime import datetime, timezone

import httpx

from repositories.repository import transaction


logger = logging.getLogger(__name__)
NOTIFICATION_URL = os.environ["NOTIFICATION_URL"]
AUDIT_URL = os.environ["AUDIT_URL"]

ALLOWED_TRANSITIONS = {
    "new": {"in_progress"},
    "in_progress": {"on_review", "rejected"},
    "on_review": {"done", "rejected"},
    "done": set(),
    "rejected": set(),
}


class ServiceError(Exception):
    def __init__(self, status_code, detail):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def now():
    return datetime.now(timezone.utc).isoformat()


def send_event(url, event):
    try:
        response = httpx.post(f"{url}/events", json=event, timeout=3.0, trust_env=False)
        response.raise_for_status()
    except httpx.HTTPError as error:
        logger.error("Ошибка отправки события в %s: %s", url, error)


def send_notification(event_type, task, to_author=False):
    department_id = task["initiator_department_id"] if to_author else task["assignee_department_id"]
    recipient_id = task["author_id"] if to_author else task["assignee_id"]
    send_event(NOTIFICATION_URL, {
        "event_type": event_type,
        "task_id": task["id"],
        "department_id": department_id,
        "recipient_id": recipient_id,
        "status": task["status"],
    })


def send_audit(event_type, task_id, actor_id, before, after):
    send_event(AUDIT_URL, {
        "event_type": event_type,
        "task_id": task_id,
        "user_id": actor_id,
        "data_before": before,
        "data_after": after,
    })


def require_task(repo, task_id):
    task = repo.get_by_id(task_id)
    if task is None:
        raise ServiceError(404, "Задача не найдена")
    return task


def require_employee(repo, employee_id):
    employee = repo.get_employee(employee_id)
    if employee is None or not employee["is_active"]:
        raise ServiceError(400, "Сотрудник не найден или неактивен")
    return employee


def require_department(repo, department_id):
    department = repo.get_department(department_id)
    if department is None:
        raise ServiceError(400, "Подразделение не найдено")
    return department


def require_assignee(repo, assignee_id, department_id):
    if assignee_id is not None:
        employee = require_employee(repo, assignee_id)
        if employee["department_id"] != department_id:
            raise ServiceError(400, "Исполнитель не относится к отделу-исполнителю")


def require_participant(repo, task, actor_id):
    employee = require_employee(repo, actor_id)
    if employee["department_id"] not in (
        task["initiator_department_id"], task["assignee_department_id"]
    ):
        raise ServiceError(403, "Сотрудник не относится к участвующим отделам")
    return employee


def require_open(task):
    if task["status"] in {"done", "rejected"}:
        raise ServiceError(400, "Задача уже закрыта или отклонена")


def create_task(payload):
    data = payload.model_dump(mode="json")
    with transaction(write=True) as repo:
        author = require_employee(repo, data["author_id"])
        require_department(repo, data["initiator_department_id"])
        require_department(repo, data["assignee_department_id"])
        if author["department_id"] != data["initiator_department_id"]:
            raise ServiceError(400, "Автор не относится к отделу-инициатору")
        require_assignee(repo, data["assignee_id"], data["assignee_department_id"])
        timestamp = now()
        data.update(status="new", created_at=timestamp, updated_at=timestamp)
        task = repo.add(data)

    send_notification("task_created", task)
    send_audit("task_created", task["id"], task["author_id"], None, task)
    return task


def get_task(task_id):
    with transaction() as repo:
        return require_task(repo, task_id)


def get_tasks(department, status, priority, assignee_id):
    with transaction() as repo:
        return repo.get_all(department, status, priority, assignee_id)


def update_task(task_id, payload):
    changes = payload.model_dump(mode="json", exclude={"actor_id"}, exclude_unset=True)
    with transaction(write=True) as repo:
        before = require_task(repo, task_id)
        require_open(before)
        require_participant(repo, before, payload.actor_id)
        if "assignee_id" in changes:
            require_assignee(repo, changes["assignee_id"], before["assignee_department_id"])
        changes["updated_at"] = now()
        after = repo.update(task_id, changes)

    send_audit("task_updated", task_id, payload.actor_id, before, after)
    return after


def change_status(task_id, payload):
    new_status = payload.status.value
    with transaction(write=True) as repo:
        before = require_task(repo, task_id)
        actor = require_participant(repo, before, payload.actor_id)
        if new_status not in ALLOWED_TRANSITIONS[before["status"]]:
            raise ServiceError(400, "Недопустимый переход статуса")
        if new_status in {"in_progress", "on_review"}:
            if actor["department_id"] != before["assignee_department_id"]:
                raise ServiceError(403, "Действие доступно отделу-исполнителю")
        if new_status == "done":
            department = require_department(repo, before["initiator_department_id"])
            if payload.actor_id not in {before["author_id"], department["manager_id"]}:
                raise ServiceError(403, "Закрыть задачу может автор или руководитель отдела-инициатора")
        if new_status == "rejected" and not payload.comment:
            raise ServiceError(400, "Для отклонения необходим комментарий")

        timestamp = now()
        after = repo.update(task_id, {"status": new_status, "updated_at": timestamp})
        comment = None
        if payload.comment:
            comment = repo.add_comment(task_id, payload.actor_id, payload.comment, timestamp)

    send_notification("status_changed", after, to_author=new_status in {"in_progress", "on_review"})
    send_audit("status_changed", task_id, payload.actor_id, before, after)
    if comment is not None:
        send_audit("comment_added", task_id, payload.actor_id, None, comment)
    return after


def transfer_task(task_id, payload):
    with transaction(write=True) as repo:
        before = require_task(repo, task_id)
        require_open(before)
        require_participant(repo, before, payload.actor_id)
        require_department(repo, payload.assignee_department_id)
        if before["assignee_department_id"] == payload.assignee_department_id:
            raise ServiceError(400, "Выберите другой отдел")
        after = repo.update(task_id, {
            "assignee_department_id": payload.assignee_department_id,
            "assignee_id": None,
            "status": "new",
            "updated_at": now(),
        })

    send_notification("task_transferred", after)
    send_audit("task_transferred", task_id, payload.actor_id, before, after)
    return after


def add_comment(task_id, payload):
    with transaction(write=True) as repo:
        task = require_task(repo, task_id)
        require_open(task)
        require_participant(repo, task, payload.author_id)
        timestamp = now()
        comment = repo.add_comment(task_id, payload.author_id, payload.text, timestamp)
        repo.update(task_id, {"updated_at": timestamp})
    send_audit("comment_added", task_id, payload.author_id, None, comment)
    return comment


def get_comments(task_id):
    with transaction() as repo:
        require_task(repo, task_id)
        return repo.get_comments(task_id)

from typing import Annotated

from fastapi import APIRouter, Query

from schemas.models import (
    Comment, CommentCreate, PositiveId, Priority, Status, StatusUpdate,
    Task, TaskCreate, TaskTransfer, TaskUpdate,
)
from services import task_service as service


router = APIRouter()


@router.post("/tasks", response_model=Task, status_code=201)
def create_task(payload: TaskCreate):
    return service.create_task(payload)


@router.get("/tasks", response_model=list[Task])
def get_tasks(
    department: Annotated[int | None, Query(gt=0)] = None,
    status: Status | None = None,
    priority: Priority | None = None,
    assignee_id: Annotated[int | None, Query(gt=0)] = None,
):
    return service.get_tasks(department, status, priority, assignee_id)


@router.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: PositiveId):
    return service.get_task(task_id)


@router.patch("/tasks/{task_id}", response_model=Task)
def update_task(task_id: PositiveId, payload: TaskUpdate):
    return service.update_task(task_id, payload)


@router.patch("/tasks/{task_id}/status", response_model=Task)
def change_status(task_id: PositiveId, payload: StatusUpdate):
    return service.change_status(task_id, payload)


@router.post("/tasks/{task_id}/transfer", response_model=Task)
def transfer_task(task_id: PositiveId, payload: TaskTransfer):
    return service.transfer_task(task_id, payload)


@router.post("/tasks/{task_id}/comments", response_model=Comment, status_code=201)
def add_comment(task_id: PositiveId, payload: CommentCreate):
    return service.add_comment(task_id, payload)


@router.get("/tasks/{task_id}/comments", response_model=list[Comment])
def get_comments(task_id: PositiveId):
    return service.get_comments(task_id)

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from app.api.deps import CurrentUser, DbSession, WriterUser
from app.schemas.common import Page, PageParams
from app.schemas.task import TaskCreate, TaskFilters, TaskRead, TaskUpdate
from app.services import tasks as task_service

router = APIRouter(prefix="/tasks", tags=["tasks"])

_NOT_FOUND = {404: {"description": "No such task for this user"}}


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(data: TaskCreate, request: Request, db: DbSession, user: WriterUser) -> TaskRead:
    return TaskRead.model_validate(task_service.create_task(db, user, data, request))


@router.get("", response_model=Page[TaskRead], summary="List your tasks")
def list_tasks(
    db: DbSession,
    user: CurrentUser,
    filters: Annotated[TaskFilters, Query()],
    page: Annotated[PageParams, Query()],
) -> Page[TaskRead]:
    return task_service.list_tasks(db, user, filters, page)


@router.get("/{task_id}", response_model=TaskRead, responses=_NOT_FOUND)
def get_task(task_id: uuid.UUID, db: DbSession, user: CurrentUser) -> TaskRead:
    return TaskRead.model_validate(task_service.get_owned_task(db, user, task_id))


@router.patch("/{task_id}", response_model=TaskRead, responses=_NOT_FOUND)
def update_task(
    task_id: uuid.UUID, data: TaskUpdate, request: Request, db: DbSession, user: WriterUser
) -> TaskRead:
    return TaskRead.model_validate(task_service.update_task(db, user, task_id, data, request))


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_NOT_FOUND)
def delete_task(task_id: uuid.UUID, request: Request, db: DbSession, user: WriterUser) -> Response:
    task_service.delete_task(db, user, task_id, request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

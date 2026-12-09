import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import CurrentUser, DbSession, WriterUser, get_tool_providers
from app.core.config import get_settings
from app.core.rate_limit import execute_limiter, plan_limiter
from app.llm.base import LLMClient
from app.llm.factory import get_llm
from app.schemas.common import Page, PageParams
from app.schemas.workflow import (
    WorkflowCreate,
    WorkflowEventRead,
    WorkflowFilters,
    WorkflowRead,
    WorkflowSummary,
)
from app.services import execution as execution_service
from app.services import planning as planning_service
from app.services import workflows as workflow_service
from app.tools.base import Providers
from app.tools.registry import get_registry

router = APIRouter(prefix="/workflows", tags=["workflows"])

_NOT_FOUND = {404: {"description": "No such workflow for this user"}}


@router.post(
    "/{workflow_id}/execute",
    response_model=WorkflowRead,
    responses={**_NOT_FOUND, 409: {"description": "Workflow cannot execute"}},
)
def execute_workflow(
    workflow_id: uuid.UUID,
    db: DbSession,
    user: WriterUser,
    providers: Providers = Depends(get_tool_providers),
    llm: LLMClient | None = Depends(get_llm),
) -> WorkflowRead:
    execute_limiter.hit(str(user.id))
    execution_service.start_workflow(db, user, workflow_id, providers, llm)
    return WorkflowRead.model_validate(
        workflow_service.get_owned_workflow(db, user, workflow_id, with_steps=True)
    )


@router.post(
    "/{workflow_id}/recover",
    response_model=WorkflowRead,
    responses={**_NOT_FOUND, 409: {"description": "Workflow has no resumable checkpoint"}},
    summary="Resume a running workflow from its latest PostgreSQL checkpoint",
)
def recover_workflow(
    workflow_id: uuid.UUID,
    db: DbSession,
    user: WriterUser,
    providers: Providers = Depends(get_tool_providers),
    llm: LLMClient | None = Depends(get_llm),
) -> WorkflowRead:
    execution_service.resume_workflow(db, user, workflow_id, providers, llm)
    return WorkflowRead.model_validate(
        workflow_service.get_owned_workflow(db, user, workflow_id, with_steps=True)
    )


@router.post(
    "",
    response_model=WorkflowRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a workflow from a natural-language request (status: draft)",
)
def create_workflow(
    data: WorkflowCreate, request: Request, db: DbSession, user: WriterUser
) -> WorkflowRead:
    return WorkflowRead.model_validate(workflow_service.create_workflow(db, user, data, request))


@router.get("", response_model=Page[WorkflowSummary], summary="List your workflows")
def list_workflows(
    db: DbSession,
    user: CurrentUser,
    filters: Annotated[WorkflowFilters, Query()],
    page: Annotated[PageParams, Query()],
) -> Page[WorkflowSummary]:
    return workflow_service.list_workflows(db, user, filters, page)


@router.get("/{workflow_id}", response_model=WorkflowRead, responses=_NOT_FOUND)
def get_workflow(workflow_id: uuid.UUID, db: DbSession, user: CurrentUser) -> WorkflowRead:
    return WorkflowRead.model_validate(
        workflow_service.get_owned_workflow(db, user, workflow_id, with_steps=True)
    )


@router.get(
    "/{workflow_id}/events",
    response_model=list[WorkflowEventRead],
    responses=_NOT_FOUND,
    summary="Workflow timeline, oldest first; pass after_id to fetch only newer events",
)
def list_events(
    workflow_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    after_id: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[WorkflowEventRead]:
    events = workflow_service.list_events(db, user, workflow_id, after_id=after_id, limit=limit)
    return [WorkflowEventRead.model_validate(e) for e in events]


@router.post(
    "/{workflow_id}/cancel",
    response_model=WorkflowRead,
    responses={**_NOT_FOUND, 409: {"description": "Workflow already finished"}},
)
def cancel_workflow(
    workflow_id: uuid.UUID, request: Request, db: DbSession, user: WriterUser
) -> WorkflowRead:
    return WorkflowRead.model_validate(
        workflow_service.cancel_workflow(db, user, workflow_id, request)
    )


@router.post(
    "/{workflow_id}/plan",
    response_model=WorkflowRead,
    summary="Have the planner agent propose an execution plan (nothing is executed)",
    responses={
        **_NOT_FOUND,
        409: {"description": "Workflow is not a draft, is already being planned, or has run"},
        422: {"description": "The model declined the request"},
        429: {"description": "Too many plan requests"},
        502: {"description": "The model was unavailable or produced no valid plan"},
        503: {"description": "No language model is configured"},
    },
)
def plan_workflow(
    workflow_id: uuid.UUID,
    request: Request,
    db: DbSession,
    user: WriterUser,
    llm: LLMClient | None = Depends(get_llm),
    providers: Providers = Depends(get_tool_providers),
) -> WorkflowRead:
    plan_limiter.hit(str(user.id))  # every call here can spend money
    workflow = planning_service.plan_workflow(
        db,
        user,
        workflow_id,
        llm=llm,
        registry=get_registry(),
        providers=providers,
        max_tokens=get_settings().llm_max_output_tokens,
        request=request,
    )
    return WorkflowRead.model_validate(workflow)

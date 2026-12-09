from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.workflows import TEMPLATES, WorkflowTemplate

router = APIRouter(prefix="/workflow-templates", tags=["workflows"])


@router.get("", response_model=list[WorkflowTemplate], summary="Starter templates")
def list_templates(user: CurrentUser) -> list[WorkflowTemplate]:
    return TEMPLATES

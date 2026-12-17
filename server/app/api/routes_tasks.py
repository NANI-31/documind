from fastapi import APIRouter, Depends, Query
from app.api.deps import find_tenant_record_or_404, get_current_user, get_database
from app.schemas.document import TaskStatusOut
from app.services.task_service import serialize_task

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskStatusOut])
async def list_tasks(
    limit: int = Query(default=25, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """List recent background AI tasks for the current organization."""
    rows = (
        await db["aiTasks"]
        .find({"organizationId": current_user["organizationId"]})
        .sort("createdAt", -1)
        .limit(limit)
        .to_list(length=limit)
    )
    return [serialize_task(row) for row in rows]


@router.get("/{task_id}", response_model=TaskStatusOut)
async def get_task_status(
    task_id: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Fetch the status and progress of a single tenant-scoped background task."""
    task_doc = await find_tenant_record_or_404(
        db,
        "aiTasks",
        task_id,
        current_user["organizationId"],
        label="task",
    )
    return serialize_task(task_doc)

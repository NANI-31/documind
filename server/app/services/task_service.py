from datetime import datetime, timezone
from bson import ObjectId
from app.core.constants import TaskStatus
from app.schemas.document import TaskStatusOut


def serialize_task(task_doc: dict) -> TaskStatusOut:
    """Convert a MongoDB aiTasks document into the TaskStatusOut schema."""
    return TaskStatusOut(
        id=str(task_doc["_id"]),
        organization_id=task_doc["organizationId"],
        document_id=task_doc["documentId"],
        task_type=task_doc["taskType"],
        status=TaskStatus(task_doc["status"]),
        progress=int(task_doc.get("progress", 0)),
        error_message=task_doc.get("errorMessage"),
        latency_ms=task_doc.get("latencyMs"),
        created_at=task_doc["createdAt"],
        updated_at=task_doc["updatedAt"],
    )


async def create_ai_task(db, organization_id: str, document_id: str, task_type: str = "ingest") -> dict:
    """Create a new queued background task record in MongoDB."""
    now = datetime.now(timezone.utc)
    task_doc = {
        "_id": ObjectId(),
        "organizationId": organization_id,
        "documentId": document_id,
        "taskType": task_type,
        "status": TaskStatus.QUEUED.value,
        "progress": 0,
        "errorMessage": None,
        "latencyMs": None,
        "createdAt": now,
        "updatedAt": now,
    }
    await db["aiTasks"].insert_one(task_doc)
    return task_doc


async def update_ai_task(
    db,
    task_id: str,
    organization_id: str,
    status: TaskStatus,
    progress: int,
    error_message: str | None = None,
    latency_ms: int | None = None,
):
    """Update status, progress percentage, error details, and latency for a task."""
    if not ObjectId.is_valid(task_id):
        return

    update_fields = {
        "status": status.value,
        "progress": max(0, min(100, progress)),
        "updatedAt": datetime.now(timezone.utc),
    }
    if error_message is not None:
        update_fields["errorMessage"] = error_message
    if latency_ms is not None:
        update_fields["latencyMs"] = latency_ms

    await db["aiTasks"].update_one(
        {"_id": ObjectId(task_id), "organizationId": organization_id},
        {"$set": update_fields},
    )

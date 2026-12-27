from fastapi import APIRouter, Depends, Query
from app.api.deps import get_database, require_roles
from app.core.constants import ROLE_ADMIN, ROLE_REVIEWER
from app.schemas.auth import AuditLogOut

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=list[AuditLogOut])
async def list_audit_logs(
    action: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: dict = Depends(require_roles(ROLE_ADMIN, ROLE_REVIEWER)),
    db=Depends(get_database),
):
    """List recent immutable audit log events for the current organization."""
    query = {"organizationId": current_user["organizationId"]}
    if action:
        query["action"] = action

    rows = await db["auditLogs"].find(query).sort("timestamp", -1).limit(limit).to_list(length=limit)

    return [
        AuditLogOut(
            id=str(row["_id"]),
            organization_id=row["organizationId"],
            actor_id=row["actorId"],
            action=row["action"],
            resource_type=row["resourceType"],
            resource_id=row["resourceId"],
            metadata=row.get("metadata", {}),
            timestamp=row["timestamp"],
        )
        for row in rows
    ]

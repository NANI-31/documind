from datetime import datetime, timezone
from bson import ObjectId


async def record_audit_log(
    db,
    organization_id: str,
    actor_id: str,
    action: str,
    resource_type: str,
    resource_id: str,
    metadata: dict | None = None,
) -> str:
    """Insert an immutable organization audit event into MongoDB."""
    doc = {
        "_id": ObjectId(),
        "organizationId": organization_id,
        "actorId": actor_id,
        "action": action,
        "resourceType": resource_type,
        "resourceId": resource_id,
        "metadata": metadata or {},
        "timestamp": datetime.now(timezone.utc),
    }
    await db["auditLogs"].insert_one(doc)
    return str(doc["_id"])

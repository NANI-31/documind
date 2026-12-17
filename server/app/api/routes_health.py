from fastapi import APIRouter
from app.core.config import settings
from app.core.db import get_db_instance
from app.core.storage import get_storage_mode

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    """Return service status, MongoDB connectivity, and active storage backend."""
    db = get_db_instance()
    database_status = "unconfigured"

    if db is not None:
        try:
            await db.command("ping")
            database_status = "connected"
        except Exception:
            database_status = "error"
    elif settings.db_uri:
        database_status = "disconnected"

    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.environment,
        "database_configured": bool(settings.db_uri),
        "database_status": database_status,
        "storage_mode": get_storage_mode(),
    }

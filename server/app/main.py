import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes_audit import router as audit_router
from app.api.routes_auth import router as auth_router
from app.api.routes_documents import router as documents_router
from app.api.routes_findings import router as findings_router
from app.api.routes_health import router as health_router
from app.api.routes_qa import router as qa_router
from app.api.routes_tasks import router as tasks_router
from app.core.config import settings
from app.core.db import close_mongo_connection, connect_to_mongo

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Connect to MongoDB Atlas on startup and close the client on shutdown."""
    try:
        await connect_to_mongo()
    except Exception as exc:
        logger.warning("MongoDB startup connection warning: %s", exc)
    yield
    await close_mongo_connection()


app = FastAPI(
    title="DocuMind API",
    version="0.2.0",
    description="Unified FastAPI backend for multi-tenant document intelligence.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(findings_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
app.include_router(qa_router, prefix="/api/v1")
app.include_router(audit_router, prefix="/api/v1")

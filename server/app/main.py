from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes_audit import router as audit_router
from app.api.routes_auth import router as auth_router
from app.api.routes_documents import router as documents_router
from app.api.routes_findings import router as findings_router
from app.api.routes_health import router as health_router
from app.api.routes_qa import router as qa_router
from app.api.routes_tasks import router as tasks_router
from app.core.config import get_cors_origins
from app.core.db import close_mongo_connection, connect_to_mongo

app = FastAPI(
    title="DocuMind API",
    version="0.2.0",
    description="Unified FastAPI backend for multi-tenant document intelligence.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup():
    """Connect to MongoDB Atlas when the FastAPI app boots."""
    try:
        await connect_to_mongo()
    except Exception as exc:
        print(f"MongoDB startup connection warning: {exc}")


@app.on_event("shutdown")
async def on_shutdown():
    """Close the MongoDB client when the FastAPI app stops."""
    await close_mongo_connection()


app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(findings_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
app.include_router(qa_router, prefix="/api/v1")
app.include_router(audit_router, prefix="/api/v1")

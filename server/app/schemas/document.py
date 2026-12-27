from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

DocTypeLiteral = Literal["contract", "invoice", "policy", "report", "other"]
DocumentStatusLiteral = Literal["uploaded", "processing", "ready", "failed"]
TaskStatusLiteral = Literal["queued", "running", "completed", "failed"]


class DocumentOut(BaseModel):
    id: str
    organization_id: str
    uploaded_by: str
    filename: str
    mime_type: str
    size_bytes: int
    storage_key: str
    doc_type: DocTypeLiteral
    version: int
    parent_doc_id: str | None = None
    page_count: int | None = None
    summary: str | None = None
    status: DocumentStatusLiteral
    created_at: datetime
    updated_at: datetime


class TaskStatusOut(BaseModel):
    id: str
    organization_id: str
    document_id: str
    task_type: str
    status: TaskStatusLiteral
    progress: int
    error_message: str | None = None
    latency_ms: int | None = None
    created_at: datetime
    updated_at: datetime


class UploadDocumentResponse(BaseModel):
    document: DocumentOut
    task: TaskStatusOut


class DocumentDetailOut(BaseModel):
    document: DocumentOut
    latest_task: TaskStatusOut | None = None


class DownloadUrlOut(BaseModel):
    download_url: str
    filename: str
    mime_type: str
    expires_in_seconds: int
    storage_mode: str


class ChunkOut(BaseModel):
    id: str
    document_id: str
    chunk_index: int
    page_number: int
    section_heading: str | None = None
    text: str
    token_count: int


class SemanticSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    document_ids: list[str] | None = None
    limit: int = Field(default=6, ge=1, le=20)


class SemanticSearchHitOut(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int
    page_number: int
    section_heading: str | None = None
    text: str
    score: float


class FindingDiffItemOut(BaseModel):
    field_key: str
    change_type: str
    base_value: str | None = None
    target_value: str | None = None
    base_risk: str | None = None
    target_risk: str | None = None
    base_page: int | None = None
    target_page: int | None = None


class DocumentCompareOut(BaseModel):
    base_document: DocumentOut
    target_document: DocumentOut
    summary_counts: dict[str, int]
    diffs: list[FindingDiffItemOut]

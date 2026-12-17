from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class QaRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    document_ids: list[str] | None = None
    conversation_id: str | None = None
    top_k: int = Field(default=5, ge=1, le=10)
    lambda_mult: float = Field(default=0.65, ge=0.1, le=1.0)


class CitationRef(BaseModel):
    document_id: str
    filename: str
    chunk_id: str
    page_number: int = Field(..., ge=1)
    quote: str
    score: float


class RetrievalTraceOut(BaseModel):
    candidate_count: int
    selected_count: int
    top_k: int
    lambda_mult: float
    min_score_threshold: float
    top_score: float
    grounded: bool
    latency_ms: int = 0


class QaResponse(BaseModel):
    answer: str
    grounded: bool
    citations: list[CitationRef] = Field(default_factory=list)
    latency_ms: int


class ConversationMessageOut(BaseModel):
    role: str
    content: str
    citations: list[CitationRef] = Field(default_factory=list)
    retrieval_trace: dict[str, Any] | None = None
    created_at: datetime


class ConversationOut(BaseModel):
    id: str
    organization_id: str
    user_id: str
    document_ids: list[str] = Field(default_factory=list)
    title: str
    messages: list[ConversationMessageOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

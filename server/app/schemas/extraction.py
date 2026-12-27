from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

DocTypeLiteral = Literal["contract", "invoice", "policy", "report", "other"]
ReviewStatusLiteral = Literal["pending", "approved", "edited", "rejected"]


class ExtractedFinding(BaseModel):
    field_key: str = Field(..., min_length=2, max_length=80)
    extracted_value: str = Field(..., min_length=1, max_length=500)
    risk_level: Literal["low", "medium", "high"] = "low"
    confidence: float = Field(..., ge=0.0, le=1.0)
    evidence_quote: str = Field(..., min_length=5, max_length=500)
    page_number: int = Field(..., ge=1)
    chunk_id: str = Field(..., min_length=1)


class DocumentExtractionResult(BaseModel):
    document_id: str
    classified_type: DocTypeLiteral
    summary: str = Field(..., max_length=600)
    findings: list[ExtractedFinding] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class FindingOut(BaseModel):
    id: str
    organization_id: str
    document_id: str
    field_key: str
    extracted_value: str
    risk_level: Literal["low", "medium", "high"]
    confidence: float
    evidence_quote: str
    page_number: int
    chunk_id: str
    review_status: ReviewStatusLiteral
    reviewed_by: str | None = None
    review_notes: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ExtractDocumentResponse(BaseModel):
    document_id: str
    classified_type: DocTypeLiteral
    summary: str
    findings_count: int
    warnings: list[str] = Field(default_factory=list)
    findings: list[FindingOut] = Field(default_factory=list)


class ReviewFindingRequest(BaseModel):
    review_status: Literal["approved", "edited", "rejected"]
    edited_value: str | None = Field(default=None, max_length=500)
    review_notes: str | None = Field(default=None, max_length=500)

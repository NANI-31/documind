from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.api.deps import find_tenant_record_or_404, get_current_user, get_database, require_roles
from app.core.constants import (
    DOC_TYPE_OTHER,
    REVIEW_STATUS_EDITED,
    ROLE_ADMIN,
    ROLE_REVIEWER,
)
from app.extraction.extractor import extract_from_chunks
from app.schemas.extraction import ExtractDocumentResponse, FindingOut, ReviewFindingRequest
from app.services.audit_service import record_audit_log
from app.services.finding_service import replace_document_findings, serialize_finding

router = APIRouter(tags=["findings"])


@router.post("/documents/{document_id}/extract", response_model=ExtractDocumentResponse)
async def extract_document_findings(
    document_id: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Run structured finding extraction on a document's stored chunks and save results."""
    org_id = current_user["organizationId"]
    doc = await find_tenant_record_or_404(db, "documents", document_id, org_id, label="document")

    chunks = await (
        db["documentChunks"]
        .find({"organizationId": org_id, "documentId": document_id})
        .sort("chunkIndex", 1)
        .limit(50)
        .to_list(length=50)
    )
    if not chunks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document must be ingested into chunks before running extraction.",
        )

    doc_type = doc.get("docType", DOC_TYPE_OTHER)
    extraction = await extract_from_chunks(
        document_id=document_id,
        filename=doc["filename"],
        doc_type=doc_type,
        chunks=chunks,
    )

    inserted_docs = await replace_document_findings(
        db,
        organization_id=org_id,
        document_id=document_id,
        extraction=extraction,
    )

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_id=current_user["id"],
        action="finding.extracted",
        resource_type="document",
        resource_id=document_id,
        metadata={
            "findingsCount": len(inserted_docs),
            "warningsCount": len(extraction.warnings),
        },
    )

    return ExtractDocumentResponse(
        document_id=document_id,
        classified_type=extraction.classified_type,
        summary=extraction.summary,
        findings_count=len(inserted_docs),
        warnings=extraction.warnings,
        findings=[serialize_finding(item) for item in inserted_docs],
    )


@router.get("/documents/{document_id}/findings", response_model=list[FindingOut])
async def list_document_findings(
    document_id: str,
    review_status: Literal["pending", "approved", "edited", "rejected"] | None = Query(default=None),
    risk_level: Literal["low", "medium", "high"] | None = Query(default=None),
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """List extracted findings for a specific document with optional status/risk filters."""
    org_id = current_user["organizationId"]
    await find_tenant_record_or_404(db, "documents", document_id, org_id, label="document")

    query = {"organizationId": org_id, "documentId": document_id}
    if review_status is not None:
        query["reviewStatus"] = review_status
    if risk_level is not None:
        query["riskLevel"] = risk_level

    rows = await db["findings"].find(query).sort("pageNumber", 1).limit(100).to_list(length=100)
    return [serialize_finding(row) for row in rows]


@router.get("/findings", response_model=list[FindingOut])
async def list_organization_findings(
    review_status: Literal["pending", "approved", "edited", "rejected"] | None = Query(default=None),
    risk_level: Literal["low", "medium", "high"] | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """List extracted findings across the entire organization with optional filters."""
    query = {"organizationId": current_user["organizationId"]}
    if review_status is not None:
        query["reviewStatus"] = review_status
    if risk_level is not None:
        query["riskLevel"] = risk_level

    rows = await db["findings"].find(query).sort("createdAt", -1).limit(limit).to_list(length=limit)
    return [serialize_finding(row) for row in rows]


@router.patch("/findings/{finding_id}/review", response_model=FindingOut)
async def review_finding(
    finding_id: str,
    payload: ReviewFindingRequest,
    current_user: dict = Depends(require_roles(ROLE_ADMIN, ROLE_REVIEWER)),
    db=Depends(get_database),
):
    """Approve, edit, or reject an extracted finding and write an audit log entry."""
    org_id = current_user["organizationId"]
    finding = await find_tenant_record_or_404(db, "findings", finding_id, org_id, label="finding")

    if payload.review_status == REVIEW_STATUS_EDITED:
        if not payload.edited_value or not payload.edited_value.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="edited_value is required when review_status is 'edited'.",
            )

    now = datetime.now(timezone.utc)
    previous_status = finding["reviewStatus"]
    next_value = (
        payload.edited_value.strip()
        if payload.review_status == REVIEW_STATUS_EDITED and payload.edited_value
        else finding["extractedValue"]
    )
    notes = payload.review_notes.strip() if payload.review_notes else None

    update_fields = {
        "reviewStatus": payload.review_status,
        "extractedValue": next_value,
        "reviewNotes": notes,
        "reviewedBy": current_user["id"],
        "reviewedAt": now,
        "updatedAt": now,
    }
    await db["findings"].update_one(
        {"_id": finding["_id"], "organizationId": org_id},
        {"$set": update_fields},
    )
    finding.update(update_fields)

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_id=current_user["id"],
        action="finding.reviewed",
        resource_type="finding",
        resource_id=finding_id,
        metadata={
            "documentId": finding["documentId"],
            "fieldKey": finding["fieldKey"],
            "previousStatus": previous_status,
            "newStatus": payload.review_status,
        },
    )

    return serialize_finding(finding)

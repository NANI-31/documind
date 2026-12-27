from datetime import datetime, timezone
from bson import ObjectId
from app.core.constants import REVIEW_STATUS_PENDING
from app.schemas.extraction import DocumentExtractionResult, FindingOut


def serialize_finding(doc: dict) -> FindingOut:
    """Convert a MongoDB finding document into the API FindingOut schema."""
    return FindingOut(
        id=str(doc["_id"]),
        organization_id=doc["organizationId"],
        document_id=doc["documentId"],
        field_key=doc["fieldKey"],
        extracted_value=doc["extractedValue"],
        risk_level=doc["riskLevel"],
        confidence=float(doc["confidence"]),
        evidence_quote=doc["evidenceQuote"],
        page_number=int(doc["pageNumber"]),
        chunk_id=doc["chunkId"],
        review_status=doc["reviewStatus"],
        reviewed_by=doc.get("reviewedBy"),
        review_notes=doc.get("reviewNotes"),
        reviewed_at=doc.get("reviewedAt"),
        created_at=doc["createdAt"],
        updated_at=doc["updatedAt"],
    )


async def replace_document_findings(
    db,
    organization_id: str,
    document_id: str,
    extraction: DocumentExtractionResult,
) -> list[dict]:
    """Delete old findings for a document, save new extracted ones, and update summary."""
    await db["findings"].delete_many(
        {"organizationId": organization_id, "documentId": document_id}
    )

    now = datetime.now(timezone.utc)
    inserted = []
    for item in extraction.findings:
        doc = {
            "_id": ObjectId(),
            "organizationId": organization_id,
            "documentId": document_id,
            "fieldKey": item.field_key,
            "extractedValue": item.extracted_value,
            "riskLevel": item.risk_level,
            "confidence": item.confidence,
            "evidenceQuote": item.evidence_quote,
            "pageNumber": item.page_number,
            "chunkId": item.chunk_id,
            "reviewStatus": REVIEW_STATUS_PENDING,
            "reviewedBy": None,
            "reviewNotes": None,
            "reviewedAt": None,
            "createdAt": now,
            "updatedAt": now,
        }
        inserted.append(doc)

    if inserted:
        await db["findings"].insert_many(inserted)

    await db["documents"].update_one(
        {"_id": ObjectId(document_id), "organizationId": organization_id},
        {"$set": {"summary": extraction.summary, "updatedAt": now}},
    )
    return inserted

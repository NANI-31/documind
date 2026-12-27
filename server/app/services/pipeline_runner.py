import asyncio
import time
from datetime import datetime, timezone
from bson import ObjectId
from app.core.constants import (
    DOC_STATUS_FAILED,
    DOC_STATUS_PROCESSING,
    DOC_STATUS_READY,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_FAILED,
    TASK_STATUS_RUNNING,
)
from app.core.embeddings import embed_texts
from app.core.storage import download_file
from app.ingestion.chunker import chunk_parsed_pages
from app.ingestion.classifier import classify_document_text
from app.ingestion.parser import parse_document_bytes
from app.retrieval.atlas_store import upsert_document_chunks
from app.services.audit_service import record_audit_log
from app.services.task_service import update_ai_task


async def run_ingestion_pipeline(
    db,
    document_id: str,
    task_id: str,
    organization_id: str,
    storage_key: str,
    mime_type: str,
    filename: str,
    actor_id: str,
):
    """Run async background ingestion: download, parse, classify, chunk, embed, and store vectors."""
    started = time.time()
    doc_oid = ObjectId(document_id)

    try:
        await db["documents"].update_one(
            {"_id": doc_oid, "organizationId": organization_id},
            {"$set": {"status": DOC_STATUS_PROCESSING, "updatedAt": datetime.now(timezone.utc)}},
        )
        await update_ai_task(db, task_id, organization_id, TASK_STATUS_RUNNING, 15)

        file_bytes = await asyncio.to_thread(download_file, storage_key)
        await update_ai_task(db, task_id, organization_id, TASK_STATUS_RUNNING, 30)

        pages = await asyncio.to_thread(
            parse_document_bytes,
            file_bytes,
            mime_type=mime_type,
            filename=filename,
        )
        if not pages:
            raise ValueError("No extractable text found in document (it may be a scanned image PDF).")

        await update_ai_task(db, task_id, organization_id, TASK_STATUS_RUNNING, 50)

        combined_text = "\n".join(page["text"] for page in pages[:5])
        doc_type = await asyncio.to_thread(classify_document_text, combined_text, filename=filename)

        chunks = await asyncio.to_thread(chunk_parsed_pages, pages)
        if not chunks:
            raise ValueError("Document yielded zero text chunks after splitting.")

        await update_ai_task(db, task_id, organization_id, TASK_STATUS_RUNNING, 70)

        vectors = await embed_texts([chunk["text"] for chunk in chunks])
        await update_ai_task(db, task_id, organization_id, TASK_STATUS_RUNNING, 90)

        chunk_count = await upsert_document_chunks(
            db,
            organization_id=organization_id,
            document_id=document_id,
            chunks=chunks,
            vectors=vectors,
        )

        latency_ms = int((time.time() - started) * 1000)
        page_count = max(page["page_number"] for page in pages)

        await db["documents"].update_one(
            {"_id": doc_oid, "organizationId": organization_id},
            {
                "$set": {
                    "status": DOC_STATUS_READY,
                    "docType": doc_type,
                    "pageCount": page_count,
                    "updatedAt": datetime.now(timezone.utc),
                }
            },
        )
        await update_ai_task(db, task_id, organization_id, TASK_STATUS_COMPLETED, 100, latency_ms=latency_ms)
        await record_audit_log(
            db,
            organization_id=organization_id,
            actor_id=actor_id,
            action="document.ingested",
            resource_type="document",
            resource_id=document_id,
            metadata={
                "docType": doc_type,
                "pageCount": page_count,
                "chunkCount": chunk_count,
                "latencyMs": latency_ms,
            },
        )
    except Exception as exc:
        print(f"Ingestion failed for document {document_id}: {exc}")
        latency_ms = int((time.time() - started) * 1000)
        error_msg = str(exc)[:300] or "Document ingestion failed."

        await db["documents"].update_one(
            {"_id": doc_oid, "organizationId": organization_id},
            {"$set": {"status": DOC_STATUS_FAILED, "updatedAt": datetime.now(timezone.utc)}},
        )
        await update_ai_task(
            db,
            task_id,
            organization_id,
            TASK_STATUS_FAILED,
            100,
            error_message=error_msg,
            latency_ms=latency_ms,
        )
        await record_audit_log(
            db,
            organization_id=organization_id,
            actor_id=actor_id,
            action="document.ingestion_failed",
            resource_type="document",
            resource_id=document_id,
            metadata={"error": error_msg},
        )

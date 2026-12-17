import asyncio
import logging
import time
from datetime import datetime, timezone
from bson import ObjectId
from app.core.constants import DocumentStatus, TaskStatus
from app.core.embeddings import embed_texts
from app.core.storage import download_file
from app.ingestion.chunker import chunk_parsed_pages
from app.ingestion.classifier import classify_document_text
from app.ingestion.parser import parse_document_bytes
from app.retrieval.atlas_store import upsert_document_chunks
from app.services.audit_service import record_audit_log
from app.services.task_service import update_ai_task

logger = logging.getLogger(__name__)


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
    """Run background ingestion: download, parse, classify, chunk, embed, and store vectors."""
    started = time.time()
    doc_oid = ObjectId(document_id)

    try:
        await db["documents"].update_one(
            {"_id": doc_oid, "organizationId": organization_id},
            {"$set": {"status": DocumentStatus.PROCESSING.value, "updatedAt": datetime.now(timezone.utc)}},
        )
        await update_ai_task(db, task_id, organization_id, TaskStatus.RUNNING, 15)

        file_bytes = await asyncio.to_thread(download_file, storage_key)
        await update_ai_task(db, task_id, organization_id, TaskStatus.RUNNING, 30)

        pages = parse_document_bytes(file_bytes, mime_type=mime_type, filename=filename)
        if not pages:
            raise ValueError("No extractable text found in document (it may be a scanned image PDF).")

        await update_ai_task(db, task_id, organization_id, TaskStatus.RUNNING, 50)

        combined_text = "\n".join(page["text"] for page in pages[:5])
        doc_type = classify_document_text(combined_text, filename=filename)

        chunks = chunk_parsed_pages(pages)
        if not chunks:
            raise ValueError("Document yielded zero text chunks after splitting.")

        await update_ai_task(db, task_id, organization_id, TaskStatus.RUNNING, 70)

        vectors = await embed_texts([chunk["text"] for chunk in chunks])
        await update_ai_task(db, task_id, organization_id, TaskStatus.RUNNING, 90)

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
                    "status": DocumentStatus.READY.value,
                    "docType": doc_type.value,
                    "pageCount": page_count,
                    "updatedAt": datetime.now(timezone.utc),
                }
            },
        )
        await update_ai_task(db, task_id, organization_id, TaskStatus.COMPLETED, 100, latency_ms=latency_ms)
        await record_audit_log(
            db,
            organization_id=organization_id,
            actor_id=actor_id,
            action="document.ingested",
            resource_type="document",
            resource_id=document_id,
            metadata={
                "docType": doc_type.value,
                "pageCount": page_count,
                "chunkCount": chunk_count,
                "latencyMs": latency_ms,
            },
        )
    except Exception as exc:
        logger.exception("Ingestion failed for document %s", document_id)
        latency_ms = int((time.time() - started) * 1000)
        error_msg = str(exc)[:300] or "Document ingestion failed."

        await db["documents"].update_one(
            {"_id": doc_oid, "organizationId": organization_id},
            {"$set": {"status": DocumentStatus.FAILED.value, "updatedAt": datetime.now(timezone.utc)}},
        )
        await update_ai_task(
            db,
            task_id,
            organization_id,
            TaskStatus.FAILED,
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

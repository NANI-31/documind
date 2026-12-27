import asyncio
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from bson import ObjectId
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from app.api.deps import find_tenant_record_or_404, get_current_user, get_database, require_roles
from app.core.constants import (
    DOC_STATUS_UPLOADED,
    DOC_TYPE_OTHER,
    ROLE_ADMIN,
    ROLE_REVIEWER,
    VALID_DOC_STATUSES,
)
from app.core.embeddings import embed_query
from app.core.storage import delete_file, download_file, get_download_url, get_storage_mode, upload_file
from app.retrieval.atlas_store import vector_search
from app.schemas.document import (
    ChunkOut,
    DocumentCompareOut,
    DocumentDetailOut,
    DocumentOut,
    DownloadUrlOut,
    FindingDiffItemOut,
    SemanticSearchHitOut,
    SemanticSearchRequest,
    TaskStatusOut,
    UploadDocumentResponse,
)
from app.services.audit_service import record_audit_log
from app.services.pipeline_runner import run_ingestion_pipeline
from app.services.task_service import create_ai_task, serialize_task

router = APIRouter(prefix="/documents", tags=["documents"])

EXT_TO_MIME = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_MIMES = {
    "application/pdf",
    "application/x-pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
DEFAULT_MAX_FILE_SIZE_MB = 15


def _sanitize_filename(raw_name: str | None) -> str:
    """Strip unsafe characters from an uploaded filename."""
    base = Path(raw_name or "document.pdf").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "document.pdf"


def _validate_magic_bytes(ext: str, data: bytes) -> bool:
    """Verify the file header matches PDF (%PDF) or DOCX (PK zip)."""
    if ext == ".pdf":
        return data.lstrip().startswith(b"%PDF")
    if ext == ".docx":
        return data.startswith(b"PK")
    return False


def serialize_document(doc: dict) -> DocumentOut:
    """Convert a MongoDB document record into the API DocumentOut schema."""
    return DocumentOut(
        id=str(doc["_id"]),
        organization_id=doc["organizationId"],
        uploaded_by=doc["uploadedBy"],
        filename=doc["filename"],
        mime_type=doc["mimeType"],
        size_bytes=int(doc["sizeBytes"]),
        storage_key=doc["storageKey"],
        doc_type=doc.get("docType", DOC_TYPE_OTHER),
        version=int(doc.get("version", 1)),
        parent_doc_id=doc.get("parentDocId"),
        page_count=doc.get("pageCount"),
        summary=doc.get("summary"),
        status=doc["status"],
        created_at=doc["createdAt"],
        updated_at=doc["updatedAt"],
    )


@router.post("/upload", response_model=UploadDocumentResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    parent_doc_id: str | None = Form(default=None),
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Validate and store an uploaded PDF/DOCX file, then trigger background ingestion."""
    org_id = current_user["organizationId"]
    safe_name = _sanitize_filename(file.filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in EXT_TO_MIME:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file extension. Only .pdf and .docx files are allowed.",
        )

    reported_mime = (file.content_type or "").split(";")[0].strip().lower()
    if reported_mime and reported_mime not in ALLOWED_MIMES and reported_mime != "application/octet-stream":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported MIME type. Only PDF and DOCX files are allowed.",
        )

    data = await file.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    org_doc = await db["organizations"].find_one({"_id": ObjectId(org_id)})
    max_mb = (
        int(org_doc.get("settings", {}).get("maxFileSizeMb", DEFAULT_MAX_FILE_SIZE_MB))
        if org_doc
        else DEFAULT_MAX_FILE_SIZE_MB
    )
    if len(data) > max_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_mb} MB.",
        )

    if not _validate_magic_bytes(ext, data):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File contents do not match a valid {ext.upper()} document.",
        )

    sha256_hash = hashlib.sha256(data).hexdigest()
    duplicate = await db["documents"].find_one({"organizationId": org_id, "sha256Hash": sha256_hash})
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate document: this exact file already exists in your organization.",
        )

    version = 1
    normalized_parent_id = None
    if parent_doc_id:
        parent_doc = await find_tenant_record_or_404(
            db, "documents", parent_doc_id, org_id, label="parent document"
        )
        normalized_parent_id = str(parent_doc["_id"])
        version = int(parent_doc.get("version", 1)) + 1

    doc_oid = ObjectId()
    doc_id = str(doc_oid)
    canonical_mime = EXT_TO_MIME[ext]
    storage_key = f"orgs/{org_id}/docs/{doc_id}/v{version}/{safe_name}"

    await asyncio.to_thread(upload_file, storage_key, data, canonical_mime)

    now = datetime.now(timezone.utc)
    document_record = {
        "_id": doc_oid,
        "organizationId": org_id,
        "uploadedBy": current_user["id"],
        "filename": safe_name,
        "mimeType": canonical_mime,
        "sizeBytes": len(data),
        "storageKey": storage_key,
        "sha256Hash": sha256_hash,
        "docType": DOC_TYPE_OTHER,
        "version": version,
        "parentDocId": normalized_parent_id,
        "pageCount": None,
        "status": DOC_STATUS_UPLOADED,
        "createdAt": now,
        "updatedAt": now,
    }
    await db["documents"].insert_one(document_record)

    task_doc = await create_ai_task(db, organization_id=org_id, document_id=doc_id, task_type="ingest")

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_id=current_user["id"],
        action="document.uploaded",
        resource_type="document",
        resource_id=doc_id,
        metadata={
            "filename": safe_name,
            "sizeBytes": len(data),
            "version": version,
            "storageMode": get_storage_mode(),
        },
    )

    background_tasks.add_task(
        run_ingestion_pipeline,
        db,
        document_id=doc_id,
        task_id=str(task_doc["_id"]),
        organization_id=org_id,
        storage_key=storage_key,
        mime_type=canonical_mime,
        filename=safe_name,
        actor_id=current_user["id"],
    )

    return UploadDocumentResponse(
        document=serialize_document(document_record),
        task=serialize_task(task_doc),
    )


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    doc_status: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """List documents owned by the current organization with optional status and filename search."""
    query = {"organizationId": current_user["organizationId"]}
    if doc_status is not None and doc_status in VALID_DOC_STATUSES:
        query["status"] = doc_status
    if search and search.strip():
        query["filename"] = {"$regex": re.escape(search.strip()), "$options": "i"}

    rows = await db["documents"].find(query).sort("createdAt", -1).limit(limit).to_list(length=limit)
    return [serialize_document(row) for row in rows]


@router.post("/search", response_model=list[SemanticSearchHitOut])
async def semantic_search_documents(
    payload: SemanticSearchRequest,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Embed a query and run tenant-scoped vector search across document chunks."""
    org_id = current_user["organizationId"]
    query_vector = await embed_query(payload.query)
    hits = await vector_search(
        db,
        organization_id=org_id,
        query_vector=query_vector,
        limit=payload.limit,
        document_ids=payload.document_ids,
    )

    doc_names = {}
    for hit in hits:
        doc_id = hit["document_id"]
        if doc_id not in doc_names and ObjectId.is_valid(doc_id):
            doc_row = await db["documents"].find_one(
                {"_id": ObjectId(doc_id), "organizationId": org_id}
            )
            doc_names[doc_id] = doc_row["filename"] if doc_row else "Document"

    return [
        SemanticSearchHitOut(
            chunk_id=hit["chunk_id"],
            document_id=hit["document_id"],
            filename=doc_names.get(hit["document_id"], "Document"),
            chunk_index=hit["chunk_index"],
            page_number=hit["page_number"],
            section_heading=hit["section_heading"],
            text=hit["text"],
            score=round(hit["score"], 4),
        )
        for hit in hits
    ]


@router.get("/compare", response_model=DocumentCompareOut)
async def compare_documents(
    base_id: str = Query(..., min_length=1),
    target_id: str = Query(..., min_length=1),
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Compare extracted findings between a base document and a target document version."""
    org_id = current_user["organizationId"]
    base_doc = await find_tenant_record_or_404(db, "documents", base_id, org_id, label="base document")
    target_doc = await find_tenant_record_or_404(
        db, "documents", target_id, org_id, label="target document"
    )

    base_findings = await (
        db["findings"]
        .find({"organizationId": org_id, "documentId": str(base_doc["_id"])})
        .limit(100)
        .to_list(length=100)
    )
    target_findings = await (
        db["findings"]
        .find({"organizationId": org_id, "documentId": str(target_doc["_id"])})
        .limit(100)
        .to_list(length=100)
    )

    base_map = {item["fieldKey"]: item for item in base_findings}
    target_map = {item["fieldKey"]: item for item in target_findings}
    all_keys = sorted(set(base_map.keys()) | set(target_map.keys()))

    counts = {"changed": 0, "added": 0, "removed": 0, "unchanged": 0}
    diffs = []

    for key in all_keys:
        b = base_map.get(key)
        t = target_map.get(key)
        if b and not t:
            change_type = "removed"
        elif t and not b:
            change_type = "added"
        elif b["extractedValue"].strip() != t["extractedValue"].strip() or b["riskLevel"] != t["riskLevel"]:
            change_type = "changed"
        else:
            change_type = "unchanged"

        counts[change_type] += 1
        diffs.append(
            FindingDiffItemOut(
                field_key=key,
                change_type=change_type,
                base_value=b["extractedValue"] if b else None,
                target_value=t["extractedValue"] if t else None,
                base_risk=b["riskLevel"] if b else None,
                target_risk=t["riskLevel"] if t else None,
                base_page=int(b["pageNumber"]) if b else None,
                target_page=int(t["pageNumber"]) if t else None,
            )
        )

    return DocumentCompareOut(
        base_document=serialize_document(base_doc),
        target_document=serialize_document(target_doc),
        summary_counts=counts,
        diffs=diffs,
    )


@router.get("/{document_id}", response_model=DocumentDetailOut)
async def get_document(
    document_id: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Fetch document metadata and its latest background ingestion task."""
    org_id = current_user["organizationId"]
    doc = await find_tenant_record_or_404(db, "documents", document_id, org_id, label="document")

    tasks = await (
        db["aiTasks"]
        .find({"organizationId": org_id, "documentId": str(doc["_id"])})
        .sort("createdAt", -1)
        .limit(1)
        .to_list(length=1)
    )
    latest_task = serialize_task(tasks[0]) if tasks else None
    return DocumentDetailOut(document=serialize_document(doc), latest_task=latest_task)


@router.post("/{document_id}/reingest", response_model=TaskStatusOut, status_code=status.HTTP_202_ACCEPTED)
async def reingest_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Queue a fresh background ingestion run for an existing document."""
    org_id = current_user["organizationId"]
    doc = await find_tenant_record_or_404(db, "documents", document_id, org_id, label="document")

    task_doc = await create_ai_task(db, organization_id=org_id, document_id=document_id, task_type="ingest")

    background_tasks.add_task(
        run_ingestion_pipeline,
        db,
        document_id=document_id,
        task_id=str(task_doc["_id"]),
        organization_id=org_id,
        storage_key=doc["storageKey"],
        mime_type=doc["mimeType"],
        filename=doc["filename"],
        actor_id=current_user["id"],
    )

    return serialize_task(task_doc)


@router.get("/{document_id}/chunks", response_model=list[ChunkOut])
async def list_document_chunks(
    document_id: str,
    limit: int = Query(default=100, ge=1, le=250),
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Return ordered text chunks stored for a document."""
    org_id = current_user["organizationId"]
    await find_tenant_record_or_404(db, "documents", document_id, org_id, label="document")

    rows = await (
        db["documentChunks"]
        .find({"organizationId": org_id, "documentId": document_id})
        .sort("chunkIndex", 1)
        .limit(limit)
        .to_list(length=limit)
    )
    return [
        ChunkOut(
            id=str(row["_id"]),
            document_id=row["documentId"],
            chunk_index=int(row["chunkIndex"]),
            page_number=int(row["pageNumber"]),
            section_heading=row.get("sectionHeading"),
            text=row["text"],
            token_count=int(row.get("tokenCount", 0)),
        )
        for row in rows
    ]


@router.get("/{document_id}/download", response_model=DownloadUrlOut)
async def get_download_url_route(
    document_id: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Return a pre-signed R2 download URL or local raw endpoint for a document."""
    org_id = current_user["organizationId"]
    doc = await find_tenant_record_or_404(db, "documents", document_id, org_id, label="document")
    expires_in = 300
    storage_mode = get_storage_mode()

    if storage_mode == "r2":
        url = await asyncio.to_thread(get_download_url, doc["storageKey"], doc["filename"], expires_in)
    else:
        url = f"/api/v1/documents/{document_id}/raw"

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_id=current_user["id"],
        action="document.downloaded",
        resource_type="document",
        resource_id=document_id,
        metadata={"filename": doc["filename"]},
    )

    return DownloadUrlOut(
        download_url=url,
        filename=doc["filename"],
        mime_type=doc["mimeType"],
        expires_in_seconds=expires_in,
        storage_mode=storage_mode,
    )


@router.get("/{document_id}/raw")
async def stream_raw_document(
    document_id: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Stream the raw stored document file bytes directly as an attachment."""
    org_id = current_user["organizationId"]
    doc = await find_tenant_record_or_404(db, "documents", document_id, org_id, label="document")
    file_bytes = await asyncio.to_thread(download_file, doc["storageKey"])
    return Response(
        content=file_bytes,
        media_type=doc["mimeType"],
        headers={"Content-Disposition": f'attachment; filename="{doc["filename"]}"'},
    )


@router.delete("/{document_id}", status_code=status.HTTP_200_OK)
async def delete_document(
    document_id: str,
    current_user: dict = Depends(require_roles(ROLE_ADMIN, ROLE_REVIEWER)),
    db=Depends(get_database),
):
    """Delete a document from storage along with its chunks, tasks, and findings."""
    org_id = current_user["organizationId"]
    doc = await find_tenant_record_or_404(db, "documents", document_id, org_id, label="document")

    await asyncio.to_thread(delete_file, doc["storageKey"])
    await db["documents"].delete_one({"_id": doc["_id"], "organizationId": org_id})
    await db["aiTasks"].delete_many({"documentId": document_id, "organizationId": org_id})
    await db["documentChunks"].delete_many({"documentId": document_id, "organizationId": org_id})
    await db["findings"].delete_many({"documentId": document_id, "organizationId": org_id})

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_id=current_user["id"],
        action="document.deleted",
        resource_type="document",
        resource_id=document_id,
        metadata={"filename": doc["filename"]},
    )

    return {"status": "deleted", "id": document_id}

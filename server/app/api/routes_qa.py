import json
import time
from datetime import datetime, timezone
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from app.api.deps import find_tenant_record_or_404, get_current_user, get_database, parse_object_id
from app.core.embeddings import embed_query
from app.core.llm_client import stream_chat
from app.extraction.prompt_guard import wrap_evidence_blocks
from app.extraction.prompts import GROUNDED_QA_SYSTEM_PROMPT, build_qa_user_prompt
from app.retrieval.atlas_store import vector_search
from app.retrieval.mmr import mmr_rerank
from app.schemas.qa import (
    CitationRef,
    ConversationMessageOut,
    ConversationOut,
    QaRequest,
    RetrievalTraceOut,
)
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["qa"])

MIN_SCORE_THRESHOLD = 0.20
REFUSAL_TEXT = (
    "I could not find sufficiently grounded evidence in your selected organization documents "
    "to answer that question reliably. Try uploading relevant documents or rephrasing your query."
)


def _sse_frame(event: str, data) -> str:
    """Format a Server-Sent Events (SSE) event frame."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _serialize_conversation(doc: dict) -> ConversationOut:
    """Convert a MongoDB conversation document into the ConversationOut schema."""
    return ConversationOut(
        id=str(doc["_id"]),
        organization_id=doc["organizationId"],
        user_id=doc["userId"],
        document_ids=doc.get("documentIds", []),
        title=doc.get("title", "Document Q&A"),
        messages=[
            ConversationMessageOut(
                role=msg["role"],
                content=msg["content"],
                citations=[CitationRef(**c) for c in msg.get("citations", [])],
                retrieval_trace=msg.get("retrievalTrace"),
                created_at=msg["createdAt"],
            )
            for msg in doc.get("messages", [])
        ],
        created_at=doc["createdAt"],
        updated_at=doc["updatedAt"],
    )


async def _persist_qa_turn(
    db,
    conversation_oid: ObjectId,
    is_new_conversation: bool,
    organization_id: str,
    user_id: str,
    document_ids: list[str],
    query: str,
    answer: str,
    citations: list[dict],
    retrieval_trace: dict,
):
    """Save the user question, assistant answer, citations, and audit event in MongoDB."""
    now = datetime.now(timezone.utc)
    user_msg = {
        "role": "user",
        "content": query,
        "citations": [],
        "retrievalTrace": None,
        "createdAt": now,
    }
    assistant_msg = {
        "role": "assistant",
        "content": answer,
        "citations": citations,
        "retrievalTrace": retrieval_trace,
        "createdAt": now,
    }

    if is_new_conversation:
        conv_doc = {
            "_id": conversation_oid,
            "organizationId": organization_id,
            "userId": user_id,
            "documentIds": document_ids,
            "title": query[:72],
            "messages": [user_msg, assistant_msg],
            "createdAt": now,
            "updatedAt": now,
        }
        await db["conversations"].insert_one(conv_doc)
    else:
        existing = await db["conversations"].find_one(
            {"_id": conversation_oid, "organizationId": organization_id, "userId": user_id}
        )
        prior_messages = list(existing.get("messages", [])) if existing else []
        prior_messages.extend([user_msg, assistant_msg])
        await db["conversations"].update_one(
            {"_id": conversation_oid, "organizationId": organization_id, "userId": user_id},
            {"$set": {"messages": prior_messages, "updatedAt": now}},
        )

    await record_audit_log(
        db,
        organization_id=organization_id,
        actor_id=user_id,
        action="qa.asked",
        resource_type="conversation",
        resource_id=str(conversation_oid),
        metadata={
            "grounded": retrieval_trace.get("grounded"),
            "citationCount": len(citations),
            "latencyMs": retrieval_trace.get("latency_ms"),
        },
    )


@router.post("/qa/stream")
async def stream_qa(
    payload: QaRequest,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Run vector search + MMR re-ranking and stream grounded Q&A tokens over SSE."""
    started = time.time()
    org_id = current_user["organizationId"]
    user_id = current_user["id"]

    doc_names = {}
    scoped_doc_ids = []
    if payload.document_ids:
        for raw_doc_id in payload.document_ids:
            doc = await find_tenant_record_or_404(
                db, "documents", raw_doc_id, org_id, label="document"
            )
            doc_id = str(doc["_id"])
            scoped_doc_ids.append(doc_id)
            doc_names[doc_id] = doc["filename"]

    is_new_conversation = True
    conversation_oid = ObjectId()
    if payload.conversation_id:
        conv_oid = parse_object_id(payload.conversation_id, label="conversation")
        existing_conv = await db["conversations"].find_one(
            {"_id": conv_oid, "organizationId": org_id, "userId": user_id}
        )
        if not existing_conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        conversation_oid = conv_oid
        is_new_conversation = False

    query_vector = await embed_query(payload.query)
    candidate_limit = max(payload.top_k * 3, 12)
    candidates = await vector_search(
        db,
        organization_id=org_id,
        query_vector=query_vector,
        limit=candidate_limit,
        document_ids=scoped_doc_ids or None,
    )

    reranked = mmr_rerank(
        query_vector=query_vector,
        candidates=candidates,
        top_k=payload.top_k,
        lambda_mult=payload.lambda_mult,
    )

    top_score = max((c["score"] for c in reranked), default=0.0)
    grounded = bool(reranked and top_score >= MIN_SCORE_THRESHOLD)

    citations = []
    evidence_payload = []
    if grounded:
        for item in reranked:
            doc_id = item["document_id"]
            if doc_id not in doc_names and ObjectId.is_valid(doc_id):
                doc_row = await db["documents"].find_one(
                    {"_id": ObjectId(doc_id), "organizationId": org_id}
                )
                doc_names[doc_id] = doc_row["filename"] if doc_row else "Document"

            filename = doc_names.get(doc_id, "Document")
            quote = item["text"][:260].strip()
            citations.append(
                CitationRef(
                    document_id=doc_id,
                    filename=filename,
                    chunk_id=item["chunk_id"],
                    page_number=item["page_number"],
                    quote=quote,
                    score=round(item["score"], 4),
                )
            )
            evidence_payload.append(
                {
                    "chunk_id": item["chunk_id"],
                    "document_id": doc_id,
                    "filename": filename,
                    "page_number": item["page_number"],
                    "text": item["text"],
                }
            )

    trace = RetrievalTraceOut(
        candidate_count=len(candidates),
        selected_count=len(citations),
        top_k=payload.top_k,
        lambda_mult=payload.lambda_mult,
        min_score_threshold=MIN_SCORE_THRESHOLD,
        top_score=round(top_score, 4),
        grounded=grounded,
        latency_ms=0,
    )

    async def event_generator():
        """Yield SSE metadata, citations, streamed tokens, and completion frames."""
        conversation_id = str(conversation_oid)
        citations_dicts = [c.model_dump() for c in citations]

        yield _sse_frame(
            "meta",
            {
                "conversation_id": conversation_id,
                "grounded": grounded,
                "retrieval_trace": trace.model_dump(),
            },
        )
        yield _sse_frame("citations", citations_dicts)

        if not grounded:
            for word in REFUSAL_TEXT.split(" "):
                yield _sse_frame("token", {"token": f"{word} "})

            latency_ms = int((time.time() - started) * 1000)
            final_trace = trace.model_copy(update={"latency_ms": latency_ms}).model_dump()
            await _persist_qa_turn(
                db,
                conversation_oid=conversation_oid,
                is_new_conversation=is_new_conversation,
                organization_id=org_id,
                user_id=user_id,
                document_ids=scoped_doc_ids,
                query=payload.query,
                answer=REFUSAL_TEXT,
                citations=[],
                retrieval_trace=final_trace,
            )
            yield _sse_frame(
                "done",
                {
                    "conversation_id": conversation_id,
                    "grounded": False,
                    "latency_ms": latency_ms,
                    "retrieval_trace": final_trace,
                },
            )
            return

        evidence_xml = wrap_evidence_blocks(evidence_payload)
        user_prompt = build_qa_user_prompt(question=payload.query, evidence_xml=evidence_xml)
        collected_tokens = []

        try:
            async for token in stream_chat(
                system_prompt=GROUNDED_QA_SYSTEM_PROMPT,
                user_prompt=user_prompt,
            ):
                collected_tokens.append(token)
                yield _sse_frame("token", {"token": token})
        except Exception as exc:
            yield _sse_frame("error", {"detail": str(exc)[:240] or "LLM streaming failed."})
            return

        full_answer = "".join(collected_tokens).strip() or REFUSAL_TEXT
        latency_ms = int((time.time() - started) * 1000)
        final_trace = trace.model_copy(update={"latency_ms": latency_ms}).model_dump()

        await _persist_qa_turn(
            db,
            conversation_oid=conversation_oid,
            is_new_conversation=is_new_conversation,
            organization_id=org_id,
            user_id=user_id,
            document_ids=scoped_doc_ids,
            query=payload.query,
            answer=full_answer,
            citations=citations_dicts,
            retrieval_trace=final_trace,
        )

        yield _sse_frame(
            "done",
            {
                "conversation_id": conversation_id,
                "grounded": True,
                "latency_ms": latency_ms,
                "retrieval_trace": final_trace,
            },
        )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(
    document_id: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """List saved Q&A conversations belonging to the current user and organization."""
    query = {
        "organizationId": current_user["organizationId"],
        "userId": current_user["id"],
    }
    if document_id:
        query["documentIds"] = document_id

    rows = await db["conversations"].find(query).sort("updatedAt", -1).limit(limit).to_list(length=limit)
    return [_serialize_conversation(row) for row in rows]


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
async def get_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Fetch a single saved conversation by ID for the current user."""
    conv_oid = parse_object_id(conversation_id, label="conversation")
    doc = await db["conversations"].find_one(
        {
            "_id": conv_oid,
            "organizationId": current_user["organizationId"],
            "userId": current_user["id"],
        }
    )
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return _serialize_conversation(doc)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_200_OK)
async def delete_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Delete a saved Q&A conversation belonging to the current user."""
    conv_oid = parse_object_id(conversation_id, label="conversation")
    res = await db["conversations"].delete_one(
        {
            "_id": conv_oid,
            "organizationId": current_user["organizationId"],
            "userId": current_user["id"],
        }
    )
    if res.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return {"status": "deleted", "id": conversation_id}

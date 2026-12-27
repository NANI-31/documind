from datetime import datetime, timezone
from bson import ObjectId
from app.core.config import ATLAS_VECTOR_INDEX_NAME


async def upsert_document_chunks(
    db,
    organization_id: str,
    document_id: str,
    chunks: list[dict],
    vectors: list[list[float]],
) -> int:
    """Replace all stored chunks and embeddings for a document in MongoDB."""
    if len(chunks) != len(vectors):
        raise ValueError("Chunk count and embedding vector count must match.")

    await db["documentChunks"].delete_many(
        {"organizationId": organization_id, "documentId": document_id}
    )

    if not chunks:
        return 0

    now = datetime.now(timezone.utc)
    records = []
    for chunk, vector in zip(chunks, vectors):
        oid = ObjectId()
        records.append(
            {
                "_id": oid,
                "organizationId": organization_id,
                "documentId": document_id,
                "chunkIndex": chunk["chunk_index"],
                "pageNumber": chunk["page_number"],
                "sectionHeading": chunk.get("section_heading"),
                "text": chunk["text"],
                "tokenCount": chunk["token_count"],
                "vectorId": str(oid),
                "embedding": vector,
                "createdAt": now,
            }
        )

    await db["documentChunks"].insert_many(records)
    return len(records)


async def vector_search(
    db,
    organization_id: str,
    query_vector: list[float],
    limit: int = 12,
    document_ids=None,
) -> list[dict]:
    """Query MongoDB Atlas Vector Search with strict organizationId pre-filtering."""
    collection = db["documentChunks"]

    pre_filter = {"organizationId": {"$eq": organization_id}}
    if document_ids:
        pre_filter = {
            "$and": [
                {"organizationId": {"$eq": organization_id}},
                {"documentId": {"$in": document_ids}},
            ]
        }

    pipeline = [
        {
            "$vectorSearch": {
                "index": ATLAS_VECTOR_INDEX_NAME,
                "path": "embedding",
                "queryVector": query_vector,
                "numCandidates": max(limit * 8, 40),
                "limit": limit,
                "filter": pre_filter,
            }
        },
        {
            "$project": {
                "_id": 1,
                "documentId": 1,
                "chunkIndex": 1,
                "pageNumber": 1,
                "sectionHeading": 1,
                "text": 1,
                "embedding": 1,
                "score": {"$meta": "vectorSearchScore"},
            }
        },
    ]

    cursor = await collection.aggregate(pipeline)
    rows = await cursor.to_list(length=limit)

    results = []
    for row in rows:
        results.append(
            {
                "chunk_id": str(row["_id"]),
                "document_id": row["documentId"],
                "chunk_index": int(row["chunkIndex"]),
                "page_number": int(row["pageNumber"]),
                "section_heading": row.get("sectionHeading"),
                "text": row["text"],
                "score": float(row.get("score", 0.0)),
                "embedding": row.get("embedding") or [],
            }
        )
    return results

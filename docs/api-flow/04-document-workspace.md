# 04 — Document Workspace Page (`/documents/:documentId`)

The Document Workspace (`DocumentWorkspacePage.jsx`) coordinates **3 Redux slices at once** (`documents`, `findings`, `qa`), runs **4 API calls in parallel on mount**, streams grounded Q&A tokens over SSE (`useRagStream.js`), and runs `Instructor + Pydantic v2` extraction with human review.

---

## Page Sections & API Matrix

| Area / Tab | Trigger / Action | Method & Endpoint | Redux Slice / Hook | State Updated |
| :--- | :--- | :--- | :--- | :--- |
| **Page Load (1/4)** | `useEffect` on `documentId` | `GET /api/v1/documents/{id}` | `documentsSlice` (`fetchDocumentDetail`) | `documents.currentDocument`, `tasksByDocId`, syncs `findings.summary` |
| **Page Load (2/4)** | `useEffect` on `documentId` | `GET /api/v1/documents/{id}/chunks` | `documentsSlice` (`fetchDocumentChunks`) | `documents.chunks`, `selectedChunksDocId` (Left Chunk Pane) |
| **Page Load (3/4)** | `useEffect` on `documentId` | `GET /api/v1/documents/{id}/findings` | `findingsSlice` (`fetchDocumentFindings`) | `findings.items`, `findings.loading` (Right Tab 2 badge & cards) |
| **Page Load (4/4)** | `useEffect` on `documentId` | `GET /api/v1/conversations?document_id={id}` | `qaSlice` (`fetchConversations`) | `qa.conversations` (Saved Conversations card below chat) |
| **Header Action** | Click **Download Original** | `GET /api/v1/documents/{id}/download` (+ `.../raw`) | `documentsSlice` (`downloadDocument`) | Opens presigned R2 URL or downloads file Blob |
| **Right Tab 1 (`RagChatPanel`)** | Submit question / preset chip | `POST /api/v1/qa/stream` (`SSE`) | `useRagStream` -> `qaSlice` stream reducers | `qa.messages`, `activeConversationId`, `isStreaming`, `error` |
| **Right Tab 1 (`Saved Conversations`)** | Click trash icon on chat row | `DELETE /api/v1/conversations/{conv_id}` | `qaSlice` (`deleteConversation`) | Removes from `qa.conversations`; clears active chat if active |
| **Right Tab 2 (`FindingsTable`)** | Click **Extract Findings / Re-extract** | `POST /api/v1/documents/{id}/extract` | `findingsSlice` (`extractDocumentFindings`) | `findings.items`, `summary`, `warnings`, `extracting` |
| **Right Tab 2 -> Modal (`HumanReviewModal`)** | Click **Review** -> **Save Review** | `PATCH /api/v1/findings/{finding_id}/review` | `findingsSlice` (`reviewFinding`) | Updates matching finding inside `findings.items` |

---

## Initial Page Load Sequence (`useEffect` in [`DocumentWorkspacePage.jsx`](../../client/src/pages/DocumentWorkspacePage.jsx#L43-L61))

```rust
Mount /documents/:documentId
  ├── Synchronous resets: clearFindingsState(), clearCurrentDocument(), resetActiveChat()
  ├── Parallel Call 1: fetchDocumentDetail(documentId)   -> GET /documents/{id}
  ├── Parallel Call 2: fetchDocumentChunks(documentId)   -> GET /documents/{id}/chunks
  ├── Parallel Call 3: fetchDocumentFindings(documentId) -> GET /documents/{id}/findings
  └── Parallel Call 4: fetchConversations(documentId)    -> GET /conversations?document_id={id}
```

### 1. Load Document Detail — `GET /api/v1/documents/{document_id}`

- **File References**: [`DocumentWorkspacePage.jsx`](../../client/src/pages/DocumentWorkspacePage.jsx#L47-L61), [`documentsSlice.js`](../../client/src/store/slices/documentsSlice.js#L70-L80), [`routes_documents.py`](../../server/app/api/routes_documents.py#L345-L362), [`document.py`](../../server/app/schemas/document.py#L42-L44).
- **Database Collections**: `documents` + latest record from `aiTasks`.

#### What Client Sends

```rust
GET /api/v1/documents/67a1f100c3d4e5f607080950 HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### What Server Returns (`200 OK` `DocumentDetailOut`)

```json
{
  "document": {
    "id": "67a1f100c3d4e5f607080950",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "uploaded_by": "67a1f0b2c3d4e5f607080910",
    "filename": "acme_master_services_agreement.pdf",
    "mime_type": "application/pdf",
    "size_bytes": 184320,
    "storage_key": "orgs/67a1f0b2c3d4e5f607080901/docs/67a1f100c3d4e5f607080950/v1/acme_master_services_agreement.pdf",
    "doc_type": "contract",
    "version": 1,
    "parent_doc_id": null,
    "page_count": 3,
    "summary": "Master Services Agreement establishing 99.9% SLA uptime and 60-day termination notice.",
    "status": "ready",
    "created_at": "2026-12-15T10:15:30.120000Z",
    "updated_at": "2026-12-15T10:18:10.000000Z"
  },
  "latest_task": {
    "id": "67a1f100c3d4e5f607080951",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "document_id": "67a1f100c3d4e5f607080950",
    "task_type": "ingest",
    "status": "completed",
    "progress": 100,
    "error_message": null,
    "latency_ms": 2140,
    "created_at": "2026-12-15T10:15:30.150000Z",
    "updated_at": "2026-12-15T10:15:32.290000Z"
  }
}
```

#### State Update (`documentsSlice.js` + `findingsSlice.js`)

- `documents.detailLoading`: `true` -> `false`, `documents.currentDocument = payload.document`, `documents.tasksByDocId[doc.id] = payload.latest_task`.
- Second `useEffect` dispatches `setDocumentSummary(docDetail.summary)` into `state.findings.summary`.

---

### 2. Load Workspace Chunks — `GET /api/v1/documents/{document_id}/chunks`

- **Identical payload/response** to [`03-documents.md`](./03-documents.md#5-list-document-chunks--get-apiv1documentsdocument_idchunks); populates Left Pane cards + `Pg N` filter buttons. Clicking a `[Page N]` citation in chat sets local `activeChunkId` and scrolls `chunkRefs.current[citation.chunk_id]` smoothly into center view.

---

### 3. Load Document Findings — `GET /api/v1/documents/{document_id}/findings`

- **File References**: [`findingsSlice.js`](../../client/src/store/slices/findingsSlice.js#L4-L14), [`routes_findings.py`](../../server/app/api/routes_findings.py#L77-L95), [`finding_service.py`](../../server/app/services/finding_service.py#L7-L26).
- **Database Collection**: `findings` filtered by `organizationId` + `documentId`, sorted by `pageNumber` asc (`limit=100`).

#### What Client Sends

```rust
GET /api/v1/documents/67a1f100c3d4e5f607080950/findings HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### What Server Returns (`200 OK` `list[FindingOut]`)

```json
[
  {
    "id": "67a1f300c3d4e5f607080991",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "document_id": "67a1f100c3d4e5f607080950",
    "field_key": "termination_notice",
    "extracted_value": "60 days prior written notice",
    "risk_level": "medium",
    "confidence": 0.96,
    "evidence_quote": "Either party may terminate this Agreement upon sixty (60) days prior written notice.",
    "page_number": 2,
    "chunk_id": "67a1f110c3d4e5f607080964",
    "review_status": "pending",
    "reviewed_by": null,
    "review_notes": null,
    "reviewed_at": null,
    "created_at": "2026-12-15T10:18:10.000000Z",
    "updated_at": "2026-12-15T10:18:10.000000Z"
  }
]
```

#### State Update (`findingsSlice.js`)

- `fetchDocumentFindings.pending`: `findings.loading = true`, `findings.error = null`
- `fetchDocumentFindings.fulfilled`: `findings.loading = false`, `findings.items = action.payload`

---

### 4. Load Saved Conversations — `GET /api/v1/conversations`

- **File References**: [`qaSlice.js`](../../client/src/store/slices/qaSlice.js#L4-L15), [`routes_qa.py`](../../server/app/api/routes_qa.py#L321-L337), [`qa.py`](../../server/app/schemas/qa.py#L41-L57).
- **Database Collection**: `conversations` filtered by `organizationId` + `userId` + `documentIds`, sorted by `updatedAt` desc (`limit=25`).

#### What Client Sends

```rust
GET /api/v1/conversations?document_id=67a1f100c3d4e5f607080950 HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### What Server Returns (`200 OK` `list[ConversationOut]`)

```json
[
  {
    "id": "67a1f400c3d4e5f6070809a1",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "user_id": "67a1f0b2c3d4e5f607080910",
    "document_ids": ["67a1f100c3d4e5f607080950"],
    "title": "What is the termination notice period?",
    "messages": [
      {
        "role": "user",
        "content": "What is the termination notice period?",
        "citations": [],
        "retrieval_trace": null,
        "created_at": "2026-12-15T10:20:05.000000Z"
      },
      {
        "role": "assistant",
        "content": "Either party may terminate upon **60 days** prior written notice [Page 2].",
        "citations": [
          {
            "document_id": "67a1f100c3d4e5f607080950",
            "filename": "acme_master_services_agreement.pdf",
            "chunk_id": "67a1f110c3d4e5f607080964",
            "page_number": 2,
            "quote": "Either party may terminate this Agreement upon sixty (60) days prior written notice.",
            "score": 0.8412
          }
        ],
        "retrieval_trace": {
          "candidate_count": 15,
          "selected_count": 5,
          "top_k": 5,
          "lambda_mult": 0.65,
          "min_score_threshold": 0.2,
          "top_score": 0.8412,
          "grounded": true,
          "latency_ms": 1380
        },
        "created_at": "2026-12-15T10:20:05.000000Z"
      }
    ],
    "created_at": "2026-12-15T10:20:05.000000Z",
    "updated_at": "2026-12-15T10:20:05.000000Z"
  }
]
```

#### State Update (`qaSlice.js`)

- `fetchConversations.fulfilled`: `state.qa.conversations = action.payload`. Clicking a saved title dispatches `selectConversation(conv)` (`activeConversationId = conv.id`, `messages = conv.messages`).

---

## Right Tab 1 — Grounded Q&A (MMR + SSE) & Conversations

### 5. Stream Grounded Q&A — `POST /api/v1/qa/stream`

- **File References**:
  - UI & Hook: [`RagChatPanel.jsx`](../../client/src/components/qa/RagChatPanel.jsx), [`useRagStream.js`](../../client/src/hooks/useRagStream.js#L14-L75)
  - SSE Parser & Redux: [`sseClient.js`](../../client/src/lib/sseClient.js#L25-L106), [`qaSlice.js`](../../client/src/store/slices/qaSlice.js#L43-L115)
  - Server Route & AI Pipeline: [`routes_qa.py`](../../server/app/api/routes_qa.py#L125-L318), [`embeddings.py`](../../server/app/core/embeddings.py), [`atlas_store.py`](../../server/app/retrieval/atlas_store.py#L45-L99), [`mmr.py`](../../server/app/retrieval/mmr.py#L13-L67), [`prompt_guard.py`](../../server/app/extraction/prompt_guard.py#L12-L34), [`prompts.py`](../../server/app/extraction/prompts.py), [`llm_client.py`](../../server/app/core/llm_client.py#L25-L39), [`qa.py`](../../server/app/schemas/qa.py#L6-L31)
- **Database Collections**: `documents` (validate IDs), `conversations` (verify/insert/append messages), `documentChunks` (`$vectorSearch`), `auditLogs` (insert `qa.asked`).

#### End-to-End Streaming Flow

```rust
User sends question -> useRagStream creates AbortController & dispatches startStreamTurn()
   -> fetch POST /api/v1/qa/stream (401 auto-refreshes via shared refreshAccessToken)
   -> FastAPI embed_query(query) -> vector_search(limit=15) -> mmr_rerank(top_k=5, lambda=0.65)
   ├── Emit event: meta       -> qaSlice.setStreamMeta()
   ├── Emit event: citations  -> qaSlice.attachStreamCitations()
   ├── Branch A (top_score < 0.20): streams REFUSAL_TEXT word-by-word, saves turn
   └── Branch B (grounded == true): wrap_evidence_blocks() -> stream_chat() yields LLM tokens
         -> Emit event: token (N times) -> qaSlice.appendStreamToken()
   -> Persist user & assistant turn in conversations + qa.asked in auditLogs
   -> Emit event: done -> qaSlice.finishStreamTurn() -> dispatch(fetchConversations(documentId))
```

#### What Client Sends

```rust
POST /api/v1/qa/stream HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
Content-Type: application/json
Accept: text/event-stream
```

```json
{
  "query": "What is the termination notice period?",
  "document_ids": ["67a1f100c3d4e5f607080950"],
  "conversation_id": null,
  "top_k": 5,
  "lambda_mult": 0.65
}
```

#### What Server Returns (`200 OK`, `text/event-stream`)

```rust
event: meta
data: {"conversation_id": "67a1f400c3d4e5f6070809a1", "grounded": true, "retrieval_trace": {"candidate_count": 15, "selected_count": 5, "top_k": 5, "lambda_mult": 0.65, "min_score_threshold": 0.2, "top_score": 0.8412, "grounded": true, "latency_ms": 0}}

event: citations
data: [{"document_id": "67a1f100c3d4e5f607080950", "filename": "acme_master_services_agreement.pdf", "chunk_id": "67a1f110c3d4e5f607080964", "page_number": 2, "quote": "Either party may terminate this Agreement upon sixty (60) days prior written notice.", "score": 0.8412}]

event: token
data: {"token": "Either party may terminate "}

event: token
data: {"token": "upon **60 days** prior written notice [Page 2]."}

event: done
data: {"conversation_id": "67a1f400c3d4e5f6070809a1", "grounded": true, "latency_ms": 1380, "retrieval_trace": {"candidate_count": 15, "selected_count": 5, "top_k": 5, "lambda_mult": 0.65, "min_score_threshold": 0.2, "top_score": 0.8412, "grounded": true, "latency_ms": 1380}}
```

*(If `LLM` fails mid-stream, server emits `event: error` with `{"detail": "..."}`.)*

#### State Management Lifecycle (`qaSlice.js`)

| Event / Action | Redux `state.qa` Changes |
| :--- | :--- |
| **`startStreamTurn`** | `isStreaming = true`, `error = null`, pushes `{ role: 'user', content: question }` + empty `{ role: 'assistant', content: '' }` |
| **`setStreamMeta`** | Sets `activeConversationId` and attaches `retrieval_trace` (`latency_ms: 0`) to last assistant message |
| **`attachStreamCitations`** | Sets `lastMessage.citations` (renders clickable `[Page N]` chips & `RetrievedChunkCard` items) |
| **`appendStreamToken`** | Appends `data.token` into `lastMessage.content` (rendered via `FormattedAnswer`) |
| **`finishStreamTurn`** | `isStreaming = false`, updates final `retrieval_trace` (`latency_ms: 1380`), then triggers `fetchConversations(documentId)` |
| **`stopStreaming()` (Abort) / `failStreamTurn`** | Aborts `fetch` via `AbortController`; sets `isStreaming = false` (or `error` + fallback message) |

---

### 6. Delete Conversation — `DELETE /api/v1/conversations/{conversation_id}`

- **File References**: [`DocumentWorkspacePage.jsx`](../../client/src/pages/DocumentWorkspacePage.jsx#L240-L246), [`qaSlice.js`](../../client/src/store/slices/qaSlice.js#L17-L27), [`routes_qa.py`](../../server/app/api/routes_qa.py#L361-L380).
- **Database Collection**: `conversations` (`delete_one` scoped by `_id`, `organizationId`, `userId`).

#### What Client Sends & Server Returns (`200 OK`)

```rust
DELETE /api/v1/conversations/67a1f400c3d4e5f6070809a1 HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

```json
{
  "status": "deleted",
  "id": "67a1f400c3d4e5f6070809a1"
}
```

- **State Update**: Removes conversation from `state.qa.conversations`; if `activeConversationId === deletedId`, resets `activeConversationId = null` and `messages = []`.

---

## Right Tab 2 — Structured Findings & Human Review

### 7. Extract Structured Findings — `POST /api/v1/documents/{document_id}/extract`

- **When Called**: Clicking **Extract Findings** (or **Re-extract**) in [`FindingsTable.jsx`](../../client/src/components/findings/FindingsTable.jsx#L52-L64).
- **File References**:
  - Redux & UI: [`findingsSlice.js`](../../client/src/store/slices/findingsSlice.js#L16-L26), [`FindingsTable.jsx`](../../client/src/components/findings/FindingsTable.jsx)
  - Server Route, AI & Persistence: [`routes_findings.py`](../../server/app/api/routes_findings.py#L15-L74), [`extractor.py`](../../server/app/extraction/extractor.py#L25-L133), [`prompt_guard.py`](../../server/app/extraction/prompt_guard.py), [`finding_service.py`](../../server/app/services/finding_service.py#L28-L69), [`extraction.py`](../../server/app/schemas/extraction.py)
- **Database Collections**: Reads up to `50` `documentChunks`, replaces `findings`, updates `documents.summary`, writes `finding.extracted` to `auditLogs`.

#### What Client Sends

```rust
POST /api/v1/documents/67a1f100c3d4e5f607080950/extract HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### What Server Receives & Validates

- Reads up to `50` ordered chunks (`400 Bad Request` if document has 0 chunks).
- Sends the first `14` chunks wrapped in `<document_evidence>` XML to `instructor.from_openai(AsyncOpenAI)` (`max_retries=2`, `temperature=0.0`).
- `validate_and_ground_extraction()` checks every `chunk_id` exists in the document's chunks; if hallucinated, remaps by `pageNumber` (or first chunk) and appends a warning string.

#### What Server Returns (`200 OK` `ExtractDocumentResponse`)

```json
{
  "document_id": "67a1f100c3d4e5f607080950",
  "classified_type": "contract",
  "summary": "Master Services Agreement establishing 99.9% SLA uptime and 60-day termination notice.",
  "findings_count": 1,
  "warnings": [],
  "findings": [
    {
      "id": "67a1f300c3d4e5f607080991",
      "organization_id": "67a1f0b2c3d4e5f607080901",
      "document_id": "67a1f100c3d4e5f607080950",
      "field_key": "termination_notice",
      "extracted_value": "60 days prior written notice",
      "risk_level": "medium",
      "confidence": 0.96,
      "evidence_quote": "Either party may terminate this Agreement upon sixty (60) days prior written notice.",
      "page_number": 2,
      "chunk_id": "67a1f110c3d4e5f607080964",
      "review_status": "pending",
      "reviewed_by": null,
      "review_notes": null,
      "reviewed_at": null,
      "created_at": "2026-12-15T10:18:10.000000Z",
      "updated_at": "2026-12-15T10:18:10.000000Z"
    }
  ]
}
```

#### State Update (`findingsSlice.js`)

| Stage | Redux `state.findings` Changes |
| :--- | :--- |
| **`extractDocumentFindings.pending`** | `extracting = true`, `error = null` |
| **`extractDocumentFindings.fulfilled`** | `extracting = false`, `items = payload.findings`, `summary = payload.summary`, `warnings = payload.warnings` |
| **`extractDocumentFindings.rejected`** | `extracting = false`, `error = detail` |

---

### 8. Human-in-the-Loop Finding Review — `PATCH /api/v1/findings/{finding_id}/review`

- **When Called**: Admin or Reviewer opens [`HumanReviewModal.jsx`](../../client/src/components/findings/HumanReviewModal.jsx#L24-L49), chooses **Approve**, **Edit**, or **Reject**, and clicks **Save Review**.
- **File References**:
  - Client Modal & Redux: [`HumanReviewModal.jsx`](../../client/src/components/findings/HumanReviewModal.jsx), [`findingsSlice.js`](../../client/src/store/slices/findingsSlice.js#L28-L41) (`reviewFinding`)
  - Server Route & Schema: [`routes_findings.py`](../../server/app/api/routes_findings.py#L114-L170), [`extraction.py`](../../server/app/schemas/extraction.py#L53-L56), [`audit_service.py`](../../server/app/services/audit_service.py)
- **Role Guard**: `require_roles(Role.ADMIN, Role.REVIEWER)` (`member` gets `403`).
- **Database Collections**: Updates `findings` (`reviewStatus`, `extractedValue`, `reviewNotes`, `reviewedBy`, `reviewedAt`, `updatedAt`) + writes `finding.reviewed` to `auditLogs`.

#### What Client Sends

```rust
PATCH /api/v1/findings/67a1f300c3d4e5f607080991/review HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
Content-Type: application/json
```

```json
{
  "review_status": "edited",
  "edited_value": "60 calendar days written notice",
  "review_notes": "Clarified calendar vs business days per Section 4."
}
```

#### What Server Returns (`200 OK` `FindingOut`)

```json
{
  "id": "67a1f300c3d4e5f607080991",
  "organization_id": "67a1f0b2c3d4e5f607080901",
  "document_id": "67a1f100c3d4e5f607080950",
  "field_key": "termination_notice",
  "extracted_value": "60 calendar days written notice",
  "risk_level": "medium",
  "confidence": 0.96,
  "evidence_quote": "Either party may terminate this Agreement upon sixty (60) days prior written notice.",
  "page_number": 2,
  "chunk_id": "67a1f110c3d4e5f607080964",
  "review_status": "edited",
  "reviewed_by": "67a1f0b2c3d4e5f607080922",
  "review_notes": "Clarified calendar vs business days per Section 4.",
  "reviewed_at": "2026-12-15T10:30:12.000000Z",
  "created_at": "2026-12-15T10:18:10.000000Z",
  "updated_at": "2026-12-15T10:30:12.000000Z"
}
```

**Error (`400 Bad Request` if `review_status == "edited"` and `edited_value` is blank)**:

```json
{
  "detail": "edited_value is required when review_status is 'edited'."
}
```

#### State Update (`findingsSlice.js` + `HumanReviewModal.jsx`)

| Stage | State Changes |
| :--- | :--- |
| **`reviewFinding.pending`** | `findings.reviewing = true`, `findings.error = null` |
| **`reviewFinding.fulfilled`** | `findings.reviewing = false`, replaces matching item in `findings.items` -> modal calls `onClose()` |
| **`reviewFinding.rejected`** | `findings.reviewing = false`, `findings.error = detail`; modal shows local `validationError` |

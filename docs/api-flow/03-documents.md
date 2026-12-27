# 03 — Documents Page (`/documents`)

The Documents page (`DocumentsPage.jsx`) is organized into **3 URL-synced tabs** (`?tab=library`, `?tab=search`, `?tab=upload`), **1 slide-over drawer** (`ChunksDrawer`), and **background task polling** (`useTaskPolling`). Most calls flow through Redux `state.documents` (`documentsSlice.js`).

---

## Page Tab & Component Map

| Tab / Feature | Action | Method & Endpoint | Client Trigger | State Updated |
| :--- | :--- | :--- | :--- | :--- |
| **Tab 1: Document Library** (`/documents`) | Load / search / filter list | `GET /api/v1/documents` | `fetchDocuments({ status, search })` | `documents.items`, `documents.status`, `documents.error` |
| **Tab 1 -> Row: Index** *(non-ready docs)* | Re-run ingestion pipeline | `POST /api/v1/documents/{id}/reingest` | `reingestDocument(doc.id)` | `documents.tasksByDocId[doc.id]`, item `status = 'processing'` |
| **Tab 1 -> Row: Download** | Get pre-signed URL / Blob | `GET /api/v1/documents/{id}/download` + `.../raw` | `downloadDocument(doc.id)` | Opens R2 URL or downloads file Blob |
| **Tab 1 -> Row: Delete** *(Admin / Reviewer)* | Delete file & all derived data | `DELETE /api/v1/documents/{id}` | `deleteDocument(doc.id)` | Removes from `documents.items`, `tasksByDocId`, `chunks` |
| **Slide-Over: ChunksDrawer** | Inspect document chunks | `GET /api/v1/documents/{id}/chunks` | `fetchDocumentChunks(doc.id)` | Local `drawerDoc` + `documents.chunks`, `chunksLoading` |
| **Tab 2: Semantic Search** (`/documents?tab=search`) | Vector search across org docs | `POST /api/v1/documents/search` | `semanticSearchDocuments({ query, limit })` | `documents.searchHits`, `documents.searching`, `error` |
| **Tab 3: Upload Document** (`/documents?tab=upload`) | Upload PDF / DOCX file | `POST /api/v1/documents/upload` | `uploadDocument({ file, onProgress })` | Local progress/msg + `documents.items`, `tasksByDocId`, `uploading` |
| **Background Polling** *(Active across tabs)* | Poll `queued` / `running` tasks | `GET /api/v1/tasks/{task_id}` | `useTaskPolling` -> `pollTaskStatus(taskId)` | `documents.tasksByDocId`, item `status` -> refreshes list |

---

## Tab 1 — Document Library (`/documents`)

### 1. List Organization Documents — `GET /api/v1/documents`

- **When Called**: On mount and `200ms` (debounced) whenever `search` or `statusFilter` changes; also triggered automatically when `useTaskPolling` sees a task finish or after upload.
- **File References**:
  - Client UI: [`DocumentsPage.jsx`](../../client/src/pages/DocumentsPage.jsx#L56-L61)
  - Redux Thunk: [`documentsSlice.js`](../../client/src/store/slices/documentsSlice.js#L5-L18) (`fetchDocuments`)
  - Server Route & Schema: [`routes_documents.py`](../../server/app/api/routes_documents.py#L220-L236), [`document.py`](../../server/app/schemas/document.py#L6-L21)
- **Database Collection**: `documents` (filtered by `organizationId`, optional `status`, case-insensitive regex `filename`, sorted by `createdAt` desc, max `50`).

#### What Client Sends

```rust
GET /api/v1/documents?status=ready&search=acme HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

*(Note: `documentsSlice.js` omits `status` and `search` query params when empty.)*

#### What Server Returns (`200 OK` `list[DocumentOut]`)

```json
[
  {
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
    "summary": "Master Services Agreement between Acme Cloud Inc. and Northstar Financial...",
    "status": "ready",
    "created_at": "2026-12-15T10:15:30.120000Z",
    "updated_at": "2026-12-15T10:15:38.450000Z"
  }
]
```

#### State Management Lifecycle (`documentsSlice.js`)

| Stage | Redux `state.documents` Changes |
| :--- | :--- |
| **`fetchDocuments.pending`** | `status = "loading"`, `error = null` |
| **`fetchDocuments.fulfilled`** | `status = "succeeded"`, `items = action.payload` |
| **`fetchDocuments.rejected`** | `status = "failed"`, `error = action.payload` |

---

### 2. Re-Ingest / Index Non-Ready Document — `POST /api/v1/documents/{document_id}/reingest`

- **When Called**: Clicking **Index** on a row whose status is not `ready` (e.g., `uploaded` or `failed`).
- **File References**:
  - Client UI & Thunk: [`DocumentTable.jsx`](../../client/src/components/documents/DocumentTable.jsx#L129-L137), [`documentsSlice.js`](../../client/src/store/slices/documentsSlice.js#L58-L68) (`reingestDocument`)
  - Server Route & Pipeline: [`routes_documents.py`](../../server/app/api/routes_documents.py#L365-L391), [`task_service.py`](../../server/app/services/task_service.py#L24-L40), [`pipeline_runner.py`](../../server/app/services/pipeline_runner.py#L19-L135)
- **Database Collections**: Inserts `aiTasks` (`status="queued"`), then `BackgroundTasks` re-downloads from R2, parses, classifies, chunks, embeds, replaces `documentChunks`, updates `documents`, and writes `auditLogs`.

#### What Client Sends

```rust
POST /api/v1/documents/67a1f100c3d4e5f607080950/reingest HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### What Server Returns (`202 Accepted` `TaskStatusOut`)

```json
{
  "id": "67a1f220c3d4e5f607080988",
  "organization_id": "67a1f0b2c3d4e5f607080901",
  "document_id": "67a1f100c3d4e5f607080950",
  "task_type": "ingest",
  "status": "queued",
  "progress": 0,
  "error_message": null,
  "latency_ms": null,
  "created_at": "2026-12-15T10:25:00.000000Z",
  "updated_at": "2026-12-15T10:25:00.000000Z"
}
```

#### State Update (`documentsSlice.js`)

- `reingestDocument.fulfilled`: sets `tasksByDocId[task.document_id] = task` and sets matching item's `status = "processing"` -> `useTaskPolling` immediately begins polling `GET /tasks/{task_id}`.

---

### 3. Download Original File — `GET /api/v1/documents/{document_id}/download` (+ `.../raw`)

- **When Called**: Clicking **Download** on any row in [`DocumentTable.jsx`](../../client/src/components/documents/DocumentTable.jsx#L140-L148).
- **File References**:
  - Redux Thunk: [`documentsSlice.js`](../../client/src/store/slices/documentsSlice.js#L118-L146) (`downloadDocument`)
  - Server Routes & Storage: [`routes_documents.py`](../../server/app/api/routes_documents.py#L422-L472), [`storage.py`](../../server/app/core/storage.py#L64-L85), [`audit_service.py`](../../server/app/services/audit_service.py)
- **Database Collections**: Reads `documents`, logs `document.downloaded` in `auditLogs`.

#### End-to-End Flow

```rust
Click "Download" [DocumentTable.jsx] -> dispatch(downloadDocument(doc.id))
   -> GET /documents/{id}/download
   ├── If storage_mode == "r2": Server generates 300s Cloudflare R2 presigned URL -> Client opens URL in new tab
   └── If storage_mode == "local": Server returns "/api/v1/documents/{id}/raw" -> Client calls GET /documents/{id}/raw (responseType: 'blob') -> triggers browser save
```

#### What Server Returns (`200 OK` `DownloadUrlOut`)

```json
{
  "download_url": "https://<account>.r2.cloudflarestorage.com/documind/orgs/...pdf?X-Amz-Expires=300&X-Amz-Signature=...",
  "filename": "acme_master_services_agreement.pdf",
  "mime_type": "application/pdf",
  "expires_in_seconds": 300,
  "storage_mode": "r2"
}
```

*(When `storage_mode == "local"`, `GET /api/v1/documents/{id}/raw` returns raw binary bytes with `Content-Disposition: attachment; filename="acme_master_services_agreement.pdf"`.)*

- **State Update**: No Redux list changes; opens presigned URL or creates/revokes an object Blob URL.

---

### 4. Delete Document — `DELETE /api/v1/documents/{document_id}`

- **When Called**: Clicking the trash icon (visible only when `user.role` is `admin` or `reviewer`).
- **File References**:
  - Client UI & Thunk: [`DocumentTable.jsx`](../../client/src/components/documents/DocumentTable.jsx#L150-L162), [`documentsSlice.js`](../../client/src/store/slices/documentsSlice.js#L106-L116) (`deleteDocument`)
  - Server Route & Storage: [`routes_documents.py`](../../server/app/api/routes_documents.py#L475-L509), [`storage.py`](../../server/app/core/storage.py#L88-L96)
- **Role Guard**: `require_roles(Role.ADMIN, Role.REVIEWER)` (`member` gets `403`).
- **Database & Storage Mutations**: Deletes file from Cloudflare R2/local disk, deletes from `documents`, `aiTasks`, `documentChunks`, and `findings`, and writes `document.deleted` to `auditLogs`.

#### What Client Sends

```rust
DELETE /api/v1/documents/67a1f100c3d4e5f607080950 HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### What Server Returns

**Success (`200 OK`)**:

```json
{
  "status": "deleted",
  "id": "67a1f100c3d4e5f607080950"
}
```

**Error (`403 Forbidden` for `member`, or `404 Not Found` cross-tenant)**:

```json
{
  "detail": "Document not found."
}
```

#### State Update (`documentsSlice.js`)

- `deleteDocument.fulfilled`: Filters removed ID out of `state.items`, deletes `state.tasksByDocId[id]`, and resets `selectedChunksDocId = null` + `chunks = []` if that document's chunks were loaded.

---

## Slide-Over Drawer — Inspect Chunks (`ChunksDrawer.jsx`)

### 5. List Document Chunks — `GET /api/v1/documents/{document_id}/chunks`

- **When Called**: Clicking **Chunks** on any `ready` row opens [`ChunksDrawer.jsx`](../../client/src/components/documents/ChunksDrawer.jsx) immediately while dispatching `fetchDocumentChunks(doc.id)`.
- **File References**:
  - Client UI & Thunk: [`DocumentsPage.jsx`](../../client/src/pages/DocumentsPage.jsx#L69-L77), [`ChunksDrawer.jsx`](../../client/src/components/documents/ChunksDrawer.jsx), [`documentsSlice.js`](../../client/src/store/slices/documentsSlice.js#L82-L92)
  - Server Route & Schema: [`routes_documents.py`](../../server/app/api/routes_documents.py#L394-L419), [`document.py`](../../server/app/schemas/document.py#L54-L62)
- **Database Collection**: `documentChunks` filtered by `organizationId` + `documentId`, sorted by `chunkIndex` asc (default `limit=100`, max `250`).

#### What Client Sends

```rust
GET /api/v1/documents/67a1f100c3d4e5f607080950/chunks HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### What Server Returns (`200 OK` `list[ChunkOut]`)

```json
[
  {
    "id": "67a1f110c3d4e5f607080961",
    "document_id": "67a1f100c3d4e5f607080950",
    "chunk_index": 0,
    "page_number": 1,
    "section_heading": "1. Services and Uptime SLA",
    "text": "Acme Cloud Inc. guarantees 99.9% monthly uptime SLA across production APIs...",
    "token_count": 142
  }
]
```

#### State Lifecycle (`documentsSlice.js` + `DocumentsPage.jsx`)

| Stage | State Changes |
| :--- | :--- |
| **Click `Chunks`** | Local `drawerDoc = doc` (drawer slides open instantly); `chunksLoading = true` (clears stale chunks if switching doc) |
| **`fetchDocumentChunks.fulfilled`** | `chunksLoading = false`, `selectedChunksDocId = documentId`, `chunks = response.data` |
| **Typing in Drawer Search** | Pure client-side filtering of `chunks` by `text`, `page_number`, or `section_heading` (zero extra API calls) |
| **Close Drawer** | `setDrawerDoc(null)` + `dispatch(clearSelectedChunks())` (`selectedChunksDocId = null`, `chunks = []`) |

---

## Tab 2 — Semantic Search (`/documents?tab=search`)

### 6. Semantic Vector Search — `POST /api/v1/documents/search`

- **When Called**: Submitting the search bar in Tab 2 (`semanticQuery.trim().length >= 2`).
- **File References**:
  - Client UI & Thunk: [`DocumentsPage.jsx`](../../client/src/pages/DocumentsPage.jsx#L63-L67), [`documentsSlice.js`](../../client/src/store/slices/documentsSlice.js#L94-L104) (`semanticSearchDocuments`, `clearSearchHits`)
  - Server Route & Helpers: [`routes_documents.py`](../../server/app/api/routes_documents.py#L239-L273), [`embeddings.py`](../../server/app/core/embeddings.py#L107-L110), [`atlas_store.py`](../../server/app/retrieval/atlas_store.py#L45-L99), [`document.py`](../../server/app/schemas/document.py#L64-L79)

#### End-to-End Flow

```rust
User submits query in Tab 2 [DocumentsPage.jsx]
   -> dispatch(semanticSearchDocuments({ query, limit: 5 }))
   -> FastAPI SemanticSearchRequest validates query (2..500 chars)
   -> embed_query(query) calls OpenRouter openai/text-embedding-3-small -> 384-dim vector
   -> vector_search() runs MongoDB Atlas $vectorSearch ('vector_index') pre-filtered by organizationId
   -> Looks up document filenames and returns top 5 SemanticSearchHitOut items
   -> Redux updates state.documents.searchHits + Tab 2 badge count
```

#### What Client Sends

```rust
POST /api/v1/documents/search HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
Content-Type: application/json
```

```json
{
  "query": "What is the termination notice period?",
  "limit": 5
}
```

#### What Server Returns (`200 OK` `list[SemanticSearchHitOut]`)

```json
[
  {
    "chunk_id": "67a1f110c3d4e5f607080964",
    "document_id": "67a1f100c3d4e5f607080950",
    "filename": "acme_master_services_agreement.pdf",
    "chunk_index": 3,
    "page_number": 2,
    "section_heading": "4. Term and Termination",
    "text": "Either party may terminate this Agreement for convenience upon sixty (60) days prior written notice...",
    "score": 0.8412
  }
]
```

#### State Lifecycle (`documentsSlice.js`)

| Stage | Redux `state.documents` Changes |
| :--- | :--- |
| **`semanticSearchDocuments.pending`** | `searching = true`, `error = null` |
| **`semanticSearchDocuments.fulfilled`** | `searching = false`, `searchHits = action.payload` |
| **`semanticSearchDocuments.rejected`** | `searching = false`, `error = action.payload` |
| **`clearSearchHits()`** | `searchHits = []` |

---

## Tab 3 — Upload Document (`/documents?tab=upload`)

### 7. Upload PDF / DOCX & Trigger Ingestion — `POST /api/v1/documents/upload`

- **When Called**: Dropping or selecting a `.pdf` or `.docx` (`<= 15 MB`) in [`UploadDropzone.jsx`](../../client/src/components/documents/UploadDropzone.jsx#L18-L51).
- **File References**:
  - Client UI & Thunk: [`UploadDropzone.jsx`](../../client/src/components/documents/UploadDropzone.jsx), [`documentsSlice.js`](../../client/src/store/slices/documentsSlice.js#L20-L44) (`uploadDocument`)
  - Server Route & Pipeline: [`routes_documents.py`](../../server/app/api/routes_documents.py#L91-L217), [`storage.py`](../../server/app/core/storage.py#L51-L61), [`task_service.py`](../../server/app/services/task_service.py#L24-L40), [`pipeline_runner.py`](../../server/app/services/pipeline_runner.py), [`parser.py`](../../server/app/ingestion/parser.py), [`classifier.py`](../../server/app/ingestion/classifier.py), [`chunker.py`](../../server/app/ingestion/chunker.py), [`embeddings.py`](../../server/app/core/embeddings.py), [`atlas_store.py`](../../server/app/retrieval/atlas_store.py#L7-L42)

#### End-to-End Flow

```rust
User drops PDF/DOCX [UploadDropzone.jsx] -> client checks extension & 15 MB limit
   -> dispatch(uploadDocument({ file, onProgress })) [multipart/form-data]
   -> FastAPI validates extension, MIME, size <= maxFileSizeMb, magic bytes (%PDF / PK)
   -> Computes SHA-256 hash -> rejects per-org duplicate (409 Conflict)
   -> Uploads bytes to Cloudflare R2 (or local storage)
   -> Inserts documents (status='uploaded') + aiTasks (status='queued') + auditLogs ('document.uploaded')
   -> Queues run_ingestion_pipeline() in BackgroundTasks
   -> Immediately returns 202 Accepted { document, task }
   -> Client updates Redux items + tasksByDocId -> useTaskPolling tracks progress 15%->30%->50%->70%->90%->100%
```

#### What Client Sends (`multipart/form-data`)

```rust
POST /api/v1/documents/upload HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
Content-Type: multipart/form-data; boundary=----WebKitFormBoundary...

file=@acme_master_services_agreement.pdf
parent_doc_id=(optional, omitted unless uploading a v2+ version)
```

#### What Server Returns

**Success (`202 Accepted` `UploadDocumentResponse`)**:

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
    "doc_type": "other",
    "version": 1,
    "parent_doc_id": null,
    "page_count": null,
    "summary": null,
    "status": "uploaded",
    "created_at": "2026-12-15T10:15:30.120000Z",
    "updated_at": "2026-12-15T10:15:30.120000Z"
  },
  "task": {
    "id": "67a1f100c3d4e5f607080951",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "document_id": "67a1f100c3d4e5f607080950",
    "task_type": "ingest",
    "status": "queued",
    "progress": 0,
    "error_message": null,
    "latency_ms": null,
    "created_at": "2026-12-15T10:15:30.150000Z",
    "updated_at": "2026-12-15T10:15:30.150000Z"
  }
}
```

**Error Examples**:

| HTTP Status | Example JSON Body | Cause |
| :-: | :--- | :--- |
| **`400 Bad Request`** | `{ "detail": "File contents do not match a valid .PDF document." }` | Spoofed file extension / magic bytes fail |
| **`409 Conflict`** | `{ "detail": "Duplicate document: this exact file already exists in your organization." }` | Same `sha256Hash` already exists in org |
| **`413 Content Too Large`** | `{ "detail": "File exceeds maximum allowed size of 15 MB." }` | File larger than org `maxFileSizeMb` |

#### State Lifecycle (`UploadDropzone.jsx` + `documentsSlice.js`)

| Stage | State Changes |
| :--- | :--- |
| **`uploadDocument.pending`** | `documents.uploading = true`, `documents.error = null`; `onProgress` updates local `uploadPercent` (`0..100`) |
| **`uploadDocument.fulfilled`** | `documents.uploading = false`, prepends `document` to `documents.items`, sets `tasksByDocId[doc.id] = task`; `UploadDropzone` sets `successMsg` and calls `onSuccess` -> refreshes `fetchDocuments()` |
| **`uploadDocument.rejected`** | `documents.uploading = false`, `documents.error = detail` (rendered in red alert box) |

---

## Background Task Polling (`useTaskPolling.js`)

### 8. Poll Ingestion Progress — `GET /api/v1/tasks/{task_id}`

- **When Called**: Every `2000ms` automatically by [`useTaskPolling.js`](../../client/src/hooks/useTaskPolling.js#L6-L34) whenever any entry in `state.documents.tasksByDocId` has `status === 'queued'` or `'running'`.
- **File References**:
  - Hook & Thunk: [`useTaskPolling.js`](../../client/src/hooks/useTaskPolling.js), [`documentsSlice.js`](../../client/src/store/slices/documentsSlice.js#L46-L56) (`pollTaskStatus`)
  - Server Route & Service: [`routes_tasks.py`](../../server/app/api/routes_tasks.py#L26-L39), [`task_service.py`](../../server/app/services/task_service.py#L7-L69)

#### What Client Sends

```rust
GET /api/v1/tasks/67a1f100c3d4e5f607080951 HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### What Server Returns (`200 OK` `TaskStatusOut` — in-progress vs completed)

```json
{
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
```

#### State Update (`documentsSlice.js` + `useTaskPolling.js`)

- `pollTaskStatus.fulfilled`: updates `state.tasksByDocId[task.document_id] = task` and syncs the matching item in `state.items` (`running -> "processing"`, `completed -> "ready"`, `failed -> "failed"`).
- When `status` reaches `completed` or `failed`, `useTaskPolling` dispatches `fetchDocuments()` so `doc_type` and `page_count` appear in the table, and stops the polling interval.

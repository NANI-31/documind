# DocuMind Database Design (MongoDB Atlas)

Database name: **`documind`** (with `tlsCAFile=certifi.where()` for cross-platform TLS verification).

## 1. Collections & Compound Indexes (`server/app/core/db.py`)

| Collection | Purpose | Key Fields | Indexes |
| :--- | :--- | :--- | :--- |
| **`users`** | Accounts & RBAC roles | `name`, `email`, `passwordHash`, `role`, `organizationId`, `isActive`, `refreshTokenHash` | `{ email: 1 }` (unique), `{ organizationId: 1, role: 1 }` |
| **`organizations`** | Tenant boundaries & upload limits | `name`, `slug`, `settings` (`allowedMimeTypes`, `maxFileSizeMb`) | `{ slug: 1 }` (unique) |
| **`documents`** | Uploaded file metadata & versioning | `organizationId`, `uploadedBy`, `filename`, `mimeType`, `sizeBytes`, `storageKey`, `sha256Hash`, `docType`, `version`, `parentDocId`, `pageCount`, `summary`, `status` | `{ organizationId: 1, status: 1, createdAt: -1 }`, `{ organizationId: 1, parentDocId: 1, version: -1 }`, `{ organizationId: 1, sha256Hash: 1 }` |
| **`documentChunks`** | Page-aware chunks + `384`-dim embeddings | `organizationId`, `documentId`, `chunkIndex`, `pageNumber`, `sectionHeading`, `text`, `tokenCount`, `vectorId`, `embedding` | `{ organizationId: 1, documentId: 1, chunkIndex: 1 }` + Atlas Vector Index `vector_index` |
| **`aiTasks`** | Async ingestion progress tracking | `organizationId`, `documentId`, `taskType`, `status`, `progress`, `errorMessage`, `latencyMs` | `{ organizationId: 1, documentId: 1, status: 1 }` |
| **`findings`** | Structured clauses & human review state | `organizationId`, `documentId`, `fieldKey`, `extractedValue`, `riskLevel`, `confidence`, `evidenceQuote`, `pageNumber`, `chunkId`, `reviewStatus`, `reviewedBy`, `reviewNotes`, `reviewedAt` | `{ organizationId: 1, documentId: 1, reviewStatus: 1 }` |
| **`conversations`** | Grounded Q&A turns & retrieval traces | `organizationId`, `userId`, `documentIds`, `title`, `messages[]` | `{ organizationId: 1, userId: 1, updatedAt: -1 }` |
| **`auditLogs`** | Immutable compliance & review trail | `organizationId`, `actorId`, `action`, `resourceType`, `resourceId`, `metadata`, `timestamp` | `{ organizationId: 1, timestamp: -1 }` |

## 2. MongoDB Atlas Vector Search Index (`vector_index`)

Created on **`documind.documentChunks`** using **Bring your own embeddings**:

```json
{
  "fields": [
    {
      "type": "vector",
      "path": "embedding",
      "numDimensions": 384,
      "similarity": "cosine"
    },
    {
      "type": "filter",
      "path": "organizationId"
    },
    {
      "type": "filter",
      "path": "documentId"
    }
  ]
}
```

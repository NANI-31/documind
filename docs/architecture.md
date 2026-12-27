# DocuMind System Architecture

## 1. High-Level Topology (Vercel + Single Render FastAPI + MongoDB Atlas + Cloudflare R2)

```rust
React Frontend on Vercel (client/)
   │  REST + SSE (/api/v1/*) · Bearer JWT · 60s cold-start timeout
   ▼
Unified Python FastAPI Backend on Render (server/)
   ├── Auth & Security
   │     ├── PyJWT (HS256 access/refresh + SHA-256 refreshTokenHash rotation)
   │     ├── bcrypt password hashing
   │     └── RBAC (admin, reviewer, member) + organizationId tenant guard
   ├── Cloud Persistence & Storage
   │     ├── MongoDB Atlas (PyMongo AsyncMongoClient CRUD + 384-dim Vector Search on documentChunks)
   │     └── Cloudflare R2 (boto3 S3 client + 300s presigned download URLs)
   └── AI & RAG Pipeline
         ├── BackgroundTasks Ingestion (pypdf / python-docx -> LogisticRegression classifier -> 900/150 chunker)
         ├── Embeddings (OpenRouter openai/text-embedding-3-small, 384 dims)
         ├── Retrieval (Tenant pre-filtered $vectorSearch + MMR lambda=0.65 + score threshold >= 0.20)
         ├── Grounded SSE Q&A (XML <document_evidence> isolation + prompt-injection redaction)
         └── Structured Extraction (Instructor + Pydantic v2 + chunk_id grounding fallback + human review)
```

## 2. Multi-Tenant Isolation & Security Controls

1. **Tenant Scoping on Every Query**: Every collection (`users`, `documents`, `documentChunks`, `aiTasks`, `findings`, `conversations`, `auditLogs`) carries `organizationId`. API endpoints resolve `organizationId` strictly from the verified JWT subject in `deps.py`—never from client request bodies.
2. **Pre-Filter Vector Search**: Atlas `$vectorSearch` (`vector_index`) filters `organizationId` (and optional `documentId`) before Top-K scoring.
3. **Prompt-Injection Defense (`prompt_guard.py`)**: Uploaded text is stripped of adversarial override phrases and sandboxed inside `<document_evidence>` XML delimiters.
4. **Role-Based Access Control (RBAC)**:
   - `member`: upload documents, inspect chunks, search vectors, run grounded Q&A, view own conversations.
   - `reviewer`: all `member` capabilities + approve/edit/reject findings, delete documents, view `auditLogs` and org members.
   - `admin`: all `reviewer` capabilities + invite/manage organization member roles.

## 3. Cloud Deployment Guide (No Docker Required)

### Frontend on Vercel (`client/`)
- **Root Directory**: `client`
- **Build Command**: `pnpm run build`
- **Output Directory**: `dist`
- **Environment Variable**: `VITE_API_URL=https://<your-render-service>.onrender.com/api/v1`
- SPA routing is handled by `client/vercel.json`.

### Unified Backend on Render (`server/`)
- **Runtime**: Python 3
- **Root Directory**: `server`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment Variables**: `CORS_ORIGIN`, `MONGO_URI` (or `MONGODB_URI`), `JWT_ACCESS_SECRET`, `JWT_REFRESH_SECRET`, `R2_ENDPOINT`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` (plus optional `HF_TOKEN`).

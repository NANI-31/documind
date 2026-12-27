# DocuMind — Multi-Tenant Enterprise Document Intelligence Platform

DocuMind is a full-stack AI document intelligence SaaS built with **React 19 + Vite 8 + Tailwind CSS v4** (`client/`) and **Python FastAPI** (`server/`), backed by **MongoDB Atlas + Vector Search**, **Cloudflare R2**, **OpenRouter / OpenAI-compatible LLMs & 384-dim Embeddings**, **LangChain**, **Instructor + Pydantic v2**, and **Scikit-learn**.

---

## Core Capabilities

- **Multi-Tenant Auth & RBAC**: Organization signup, `bcrypt` password hashing, `PyJWT` access/refresh token rotation with SHA-256 reuse detection, `admin` / `reviewer` / `member` roles, and strict `organizationId` scoping across every API and database query.
- **Persistent Cloud Storage & Versioning**: `.pdf` and `.docx` validation (extension, MIME, size, magic bytes, SHA-256 per-org deduplication), versioned uploads (`v1`, `v2`), and `300s` pre-signed **Cloudflare R2** downloads (`boto3`).
- **Automated Ingestion & Vector Indexing**: FastAPI `BackgroundTasks` parses page-numbered text, classifies document type (`contract`, `invoice`, `policy`, `report`, `other`) via Scikit-learn `StandardScaler` + `LogisticRegression`, chunks pages with `RecursiveCharacterTextSplitter`, embeds `384`-dim vectors, and indexes into **MongoDB Atlas Vector Search (`vector_index`)**.
- **Grounded RAG Q&A (MMR + SSE)**: Maximal Marginal Relevance (`lambda_mult=0.65`) re-ranking, `<document_evidence>` XML prompt-injection sandboxing, low-similarity refusal (`< 0.20`), real-time SSE token streaming, clickable `[Page N]` chunk jumps, and expandable **Retrieval Trace** telemetry.
- **Structured Extraction & Human Review**: `Instructor` + `Pydantic v2` extraction with `chunk_id` grounding validation, risk classification (`high`/`medium`/`low`), human `Approve` / `Edit` / `Reject` modal, cross-version clause comparison (`/compare`), and immutable `auditLogs`.

---

## Repository Structure

```rust
1.documind/
├── client/                         # React 19 + Vite 8 + Tailwind v4 + Redux + Radix UI (Vercel)
│   ├── src/components/             # common (ErrorBoundary, WarmupBanner), documents, findings, qa, layout
│   ├── src/config/                 # constants.js, env.js
│   ├── src/hooks/                  # useTaskPolling.js, useRagStream.js
│   ├── src/lib/                    # apiClient.js (401 refresh + 60s timeout), sseClient.js, cn.js
│   ├── src/pages/                  # Login, RegisterOrg, Dashboard, Documents, DocumentWorkspace, CompareVersions, AuditLogs, NotFound
│   ├── src/store/                  # authSlice, documentsSlice, findingsSlice, qaSlice
│   └── vercel.json                 # SPA routing rewrite
├── server/                         # Unified FastAPI Backend + AI Service (Render)
│   ├── app/api/                    # deps, routes_health, routes_auth, routes_documents, routes_tasks, routes_qa, routes_findings, routes_audit
│   ├── app/core/                   # config, constants, db (PyMongo AsyncMongoClient + certifi), security, storage (R2/local), embeddings, llm_client
│   ├── app/ingestion/              # parser.py, chunker.py, classifier.py
│   ├── app/retrieval/              # atlas_store.py, mmr.py
│   ├── app/extraction/             # prompt_guard.py, prompts.py, extractor.py
│   ├── app/schemas/                # auth.py, document.py, qa.py, extraction.py
│   ├── app/services/               # audit_service.py, task_service.py, pipeline_runner.py, finding_service.py
│   ├── evaluation/                 # golden_qa.jsonl (20 items), corpus.py, run_ablation.py, run_ragas.py
│   └── requirements.txt            # Lean Render 512 MB RAM safe production deps
├── docs/                           # architecture.md, database-design.md, evaluation.md
├── samples/                        # acme_master_services_agreement.pdf (3-page sample contract)
└── plan.md                         # Design decisions, roadmap & checklists
```

---

## Evaluation Highlights (`docs/evaluation.md`)

Measured across **20 golden enterprise Q&A pairs** (`k=3`, OpenRouter `openai/text-embedding-3-small` at `384` dims):

| Retrieval Strategy | Recall@3 | Precision@3 | MRR | nDCG@3 | Page Coverage |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Baseline Unfiltered Global Search** | `0.9000` | `0.3333` | `0.8250` | `0.8478` | `0.9250` |
| **Tenant + DocType Metadata Pre-Filter** | `0.9667` | `0.6500` | `0.9167` | `0.9248` | `0.9750` |
| **Metadata Pre-Filter + MMR (`lambda=0.65`)** | `0.9667` | `0.6500` | `0.9000` | `0.9117` | **`1.0000`** |

---

## Local Development & Verification

```rust
# 1. Start Unified FastAPI Backend (inside server/)
cd server
uv venv --python 3.12
uv pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# 2. Start React Client (inside client/)
cd client
pnpm install
pnpm run dev

# 3. Run Automated Checks
pnpm --dir client run lint
pnpm --dir client run build
.\.venv\Scripts\python.exe -m evaluation.run_ablation --mode offline   # inside server/
.\.venv\Scripts\python.exe -m evaluation.run_ragas offline            # inside server/
```

For full architecture, security rules, and Vercel + Render deployment instructions, see [`docs/architecture.md`](docs/architecture.md) and [`docs/database-design.md`](docs/database-design.md).

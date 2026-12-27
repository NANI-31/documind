# DocuMind Server (`FastAPI` Backend)

This folder contains the unified Python **FastAPI** backend for DocuMind. Every module combines asynchronous I/O (`async def` endpoints, `pymongo.AsyncMongoClient`, `aembed_documents`/`aembed_query`, `stream_chat` via `astream()`, and `AsyncOpenAI`) with readable, fresher-friendly building blocks (`load_dotenv()`, `ChatPromptTemplate | ChatOpenAI | StrOutputParser`, `tiktoken`, `StandardScaler` + `LogisticRegression`, `instructor`, and `ragas.evaluate`).

---

## Folder Tree

```rust
server/
├── app/
│   ├── main.py                 # FastAPI entry point, CORS, startup/shutdown & router setup
│   ├── api/                    # HTTP endpoints & auth/tenant dependencies
│   ├── core/                   # Env config, constants, PyMongo, JWT security, R2 storage, LLM & embeddings
│   ├── ingestion/              # File text parsing, document classification & tiktoken chunking
│   ├── retrieval/              # MongoDB Atlas Vector Search & NumPy MMR re-ranking
│   ├── extraction/             # Prompt-injection guard, prompts & Instructor JSON extraction
│   ├── schemas/                # Pydantic request & response validation models
│   └── services/               # Background ingestion runner & MongoDB persistence helpers
├── evaluation/                 # Retrieval ablation & ragas.evaluate benchmark scripts
├── requirements.txt            # Production dependencies for Render
├── requirements-dev.txt        # Extra dev dependencies (ragas)
└── .env                        # Local environment secrets (not committed to git)
```

---

## File-by-File Guide

### 1. Root Files

| File | What It Does |
| :--- | :--- |
| `app/main.py` | Creates the FastAPI `app`, awaits `connect_to_mongo()` on startup and `close_mongo_connection()` on shutdown, configures CORS, and mounts all API routers under `/api/v1`. |
| `requirements.txt` | Lists production packages (`fastapi`, `uvicorn`, `python-dotenv`, `pymongo`, `boto3`, `PyJWT`, `bcrypt`, `pypdf`, `python-docx`, `tiktoken`, `langchain-core`, `langchain-openai`, `langchain-text-splitters`, `openai`, `instructor`, `scikit-learn`, `numpy`). |
| `requirements-dev.txt` | Lists dev-only evaluation dependencies (`ragas`). |
| `.env` | Stores local API keys and database URLs (`MONGO_URI`, JWT secrets, Cloudflare R2 keys, `LLM_API_KEY`). |

---

### 2. `app/core/` — Shared App Infrastructure

| File | What It Does |
| :--- | :--- |
| `config.py` | Calls `load_dotenv()` and reads environment variables with `os.getenv(...)` plus `get_cors_origins()`. |
| `constants.py` | Defines plain string constants (`ROLE_ADMIN`, `DOC_STATUS_READY`, `DOC_TYPE_CONTRACT`, etc.) used across routes and services. |
| `db.py` | Connects to MongoDB Atlas using `pymongo.AsyncMongoClient` + `certifi`, creates collection indexes in `ensure_indexes()`, and exposes `get_db_instance()` and `close_mongo_connection()`. |
| `security.py` | Hashes and verifies passwords with `bcrypt`, hashes refresh tokens with SHA-256, and creates/decodes JWT access and refresh tokens via `PyJWT`. |
| `storage.py` | Uploads, downloads, deletes, and creates `300s` pre-signed download URLs in **Cloudflare R2** (`boto3`), with automatic fallback to `storage/uploads/` when R2 keys are not set (called via `asyncio.to_thread()`). |
| `embeddings.py` | Asynchronously converts text chunks and queries into `384`-dimensional vectors using LangChain's `OpenAIEmbeddings` (`aembed_documents` / `aembed_query`) pointed at OpenRouter with `asyncio.sleep` `429` retry. |
| `llm_client.py` | Builds a `ChatPromptTemplate \| ChatOpenAI \| StrOutputParser` LCEL chain with `stream_chat()` (`astream()`) for live token streaming and `complete_chat()` (`ainvoke()`), with `asyncio.sleep` retry on `429` rate limits. |

---

### 3. `app/api/` — HTTP Routes & Auth Dependencies

| File | What It Does |
| :--- | :--- |
| `deps.py` | Shared FastAPI `Depends(...)` helpers: `get_database()`, `get_current_user()` (verifies Bearer JWT), `require_roles()` (admin/reviewer/member RBAC), `parse_object_id()`, and `find_tenant_record_or_404()` (prevents cross-org data leaks). |
| `routes_health.py` | `GET /api/v1/health` — checks MongoDB connection status and active storage mode (`r2` or `local`), used by Render health checks and the client warm-up banner. |
| `routes_auth.py` | Auth & team routes: `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/me`, and `/auth/members` management. |
| `routes_documents.py` | Document lifecycle routes: upload PDF/DOCX (`POST /documents/upload`), list/search (`GET /documents`, `POST /documents/search`), compare versions (`GET /documents/compare`), chunks (`GET /documents/{id}/chunks`), re-ingest, download/raw stream, and delete. |
| `routes_tasks.py` | `GET /tasks` and `GET /tasks/{task_id}` — lets the React client poll background ingestion progress (`0–100%`). |
| `routes_qa.py` | `POST /qa/stream` (grounded Q&A streaming live tokens over SSE `meta`, `citations`, `token`, and `done` frames with `< 0.20` refusal) plus `/conversations` history endpoints. |
| `routes_findings.py` | `POST /documents/{id}/extract` (runs structured extraction), `GET` finding lists, and `PATCH /findings/{id}/review` (approve/edit/reject by reviewers/admins). |
| `routes_audit.py` | `GET /api/v1/audit-logs` — returns immutable organization audit trail events for `admin` and `reviewer` roles. |

---

### 4. `app/ingestion/` — File Parsing, Classification & Chunking

| File | What It Does |
| :--- | :--- |
| `parser.py` | Reads uploaded `.pdf` (`pypdf`) and `.docx` (`python-docx`) bytes and returns page-numbered text dicts with detected section headings. |
| `classifier.py` | Extracts keyword counts per category and fits a Scikit-learn `Pipeline` (`StandardScaler` + `LogisticRegression`) to classify documents into `contract`, `invoice`, `policy`, `report`, or `other`. |
| `chunker.py` | Splits parsed pages into overlapping `900`-char / `150`-overlap chunks using `RecursiveCharacterTextSplitter` and counts exact tokens with `tiktoken`. |

---

### 5. `app/retrieval/` — Vector Storage & Re-Ranking

| File | What It Does |
| :--- | :--- |
| `atlas_store.py` | Inserts embedded chunks into MongoDB `documentChunks` and runs tenant pre-filtered `$vectorSearch` (`vector_index`). |
| `mmr.py` | Implements **Maximal Marginal Relevance (`mmr_rerank`)** using NumPy cosine similarity (`lambda_mult=0.65`) so duplicate passages don't crowd out other pages. |

---

### 6. `app/extraction/` — Prompt Safety & Structured Extraction

| File | What It Does |
| :--- | :--- |
| `prompt_guard.py` | Strips common prompt-injection phrases from uploaded document text and wraps every chunk in `<document_evidence>` XML tags. |
| `prompts.py` | Stores `GROUNDED_QA_SYSTEM_PROMPT` and builds user prompts with XML evidence (`build_qa_user_prompt`). |
| `extractor.py` | Uses `AsyncOpenAI` + `instructor.from_openai` + Pydantic `BaseModel` to extract typed findings (`field_key`, `extracted_value`, `risk_level`, `confidence`, `evidence_quote`, `page_number`, `chunk_id`) and validates every `chunk_id`. |

---

### 7. `app/schemas/` — Pydantic Request & Response Models

| File | What It Does |
| :--- | :--- |
| `auth.py` | Schemas for registration, login, token refresh, team member creation/roles, user/org outputs, and `AuditLogOut`. |
| `document.py` | Schemas for documents, `aiTasks`, upload/download responses, chunks, semantic search hits, and document version comparison (`DocumentCompareOut`). |
| `extraction.py` | Schemas for extracted findings (`ExtractedFinding`, `FindingOut`), extraction responses, and human review updates (`ReviewFindingRequest`). |
| `qa.py` | Schemas for Q&A requests (`QaRequest`), citations (`CitationRef`), retrieval trace telemetry (`RetrievalTraceOut`), and saved conversations. |

---

### 8. `app/services/` — Background Pipeline & Database Helpers

| File | What It Does |
| :--- | :--- |
| `pipeline_runner.py` | Background task executed after upload: downloads file bytes → parses pages → classifies doc type → chunks text → generates embeddings → saves vectors to MongoDB → updates document & task status + writes audit logs. |
| `task_service.py` | Creates, updates progress (`0–100%`), and serializes `aiTasks` documents in MongoDB. |
| `finding_service.py` | Replaces extracted findings in MongoDB `findings`, updates the document summary, and serializes finding records. |
| `audit_service.py` | Inserts immutable event records into `auditLogs` whenever users register, login, upload, download, delete, ask Q&A, or review findings. |

---

### 9. `evaluation/` — Retrieval & Grounding Benchmarks

| File | What It Does |
| :--- | :--- |
| `dataset/golden_qa.jsonl` | `20` curated enterprise Q&A pairs (including cross-tenant distractors and an out-of-scope refusal case) used to benchmark retrieval and grounding. |
| `corpus.py` | Plain Python `dict` sample document chunks matching `golden_qa.jsonl` for reproducible offline and live evaluation. |
| `run_ablation.py` | Compares Baseline Global Search vs. Tenant + DocType Pre-Filter vs. Pre-Filter + MMR (`--mode offline` uses NumPy bag-of-words; `--mode live` uses `OpenAIEmbeddings`). |
| `run_ragas.py` | Evaluates answers with `ragas.evaluate` (`faithfulness`, `answer_relevancy`, `context_precision`, `context_recall`) in `--mode live`, plus offline page-citation and extraction F1 checks. |

---

## Common Commands (Run Inside `server/`)

```rust
# 1. Start the FastAPI dev server
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# 2. Open interactive Swagger API docs in browser
# http://localhost:8000/docs

# 3. Run offline retrieval & grounding benchmarks
.\.venv\Scripts\python.exe -m evaluation.run_ablation --mode offline
.\.venv\Scripts\python.exe -m evaluation.run_ragas --mode offline
```

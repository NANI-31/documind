# DocuMind Server — Step-by-Step Code Reading Guide

This guide explains **the exact order** to read every file in `server/` so you can understand how the entire FastAPI + RAG + MongoDB Atlas backend works from startup to AI evaluation.

---

## How Everything Connects (Big Picture)

```rust
Client Request
   │
   ▼
app/main.py (CORS + lifespan DB connect + /api/v1 routers)
   │
   ├──► Auth & Guards: core/security.py ──► api/deps.py ──► routes_auth.py
   │
   ├──► Upload & Ingestion:
   │      routes_documents.py ──► core/storage.py (R2 / local)
   │             └──► services/pipeline_runner.py (BackgroundTasks)
   │                    ──► parser.py ──► classifier.py ──► chunker.py
   │                    ──► core/embeddings.py ──► retrieval/atlas_store.py
   │
   ├──► Grounded RAG Q&A (SSE):
   │      routes_qa.py ──► embeddings.py ──► atlas_store.py ($vectorSearch)
   │             ──► retrieval/mmr.py ──► prompt_guard.py ──► prompts.py
   │             ──► core/llm_client.py (Streaming tokens + [Page N])
   │
   ├──► Structured Extraction & Review:
   │      routes_findings.py ──► extraction/extractor.py (Instructor JSON)
   │             ──► services/finding_service.py ──► services/audit_service.py
   │
   └──► Evaluation (Dev / CI):
          golden_qa.jsonl + corpus.py ──► metrics.py ──► run_ablation.py / run_ragas.py
```

---

## Recommended Reading Order (8 Stages)

Follow these stages in order. Each stage builds directly on the previous one.

### Stage 1 — Environment, Dependencies & App Startup
*Goal: Understand what packages are installed, how `.env` settings are loaded, how MongoDB connects, and how FastAPI starts.*

| Order | File | What to Look For |
| :---: | :--- | :--- |
| 1 | `requirements.txt` & `requirements-dev.txt` | Production packages used on Render (`fastapi`, `motor`, `boto3`, `langchain-*`, `instructor`, `scikit-learn`) vs. dev-only `ragas`. |
| 2 | `.env` | Local keys (`MONGO_URI`, JWT secrets, R2 credentials, `LLM_API_KEY`) — never committed to git. |
| 3 | `app/core/config.py` | How `Settings` reads `.env` once into the global `settings` object (`db_uri`, `cors_origins_list`). |
| 4 | `app/core/constants.py` | Shared enums (`Role`, `DocumentStatus`, `TaskStatus`, `DocType`, `ReviewStatus`) used everywhere so status strings never typo. |
| 5 | `app/core/db.py` | `connect_to_mongo()`, `certifi` TLS setup for Atlas, and `ensure_indexes()` (using `1` / `-1`). |
| 6 | `app/main.py` | Creates `app = FastAPI(...)`, runs `lifespan` (connect/close MongoDB), configures CORS, and mounts all routers under `/api/v1`. |
| 7 | `app/api/routes_health.py` | Simplest route (`GET /api/v1/health`): pings MongoDB and checks active storage mode (`r2` or `local`). |

---

### Stage 2 — Authentication, JWT Tokens & Multi-Tenant Guards
*Goal: See how organizations sign up, how passwords/JWTs work, and how Org A is blocked from Org B's data.*

| Order | File | What to Look For |
| :---: | :--- | :--- |
| 8 | `app/core/security.py` | `bcrypt` password hashing, SHA-256 refresh token hashing, and `PyJWT` `create_access_token()` / `decode_token()`. |
| 9 | `app/schemas/auth.py` | Pydantic validation rules for register, login, refresh, member invites, and `AuditLogOut`. |
| 10 | `app/api/deps.py` | Core FastAPI dependencies: `get_database()`, `get_current_user()`, `require_roles()`, and `find_tenant_record_or_404()` (`organizationId` check). |
| 11 | `app/services/audit_service.py` | Helper `record_audit_log()` that writes immutable events into `auditLogs`. |
| 12 | `app/api/routes_auth.py` | Full auth flow: `/register`, `/login`, `/refresh` (token rotation), `/logout`, `/me`, and `/members` management. |
| 13 | `app/api/routes_audit.py` | `GET /api/v1/audit-logs` restricted to `admin` and `reviewer` roles via `require_roles(...)`. |

---

### Stage 3 — File Storage & Background Task Tracking
*Goal: Learn how files are saved to Cloudflare R2 (or local disk) and how the frontend polls ingestion progress.*

| Order | File | What to Look For |
| :---: | :--- | :--- |
| 14 | `app/core/storage.py` | Plain storage functions (`upload_file`, `download_file`, `get_download_url`, `delete_file`) using R2 `boto3` or `storage/uploads/` fallback. |
| 15 | `app/schemas/document.py` | Request/response shapes for documents, `aiTasks`, upload responses, semantic search hits, and version comparison (`DocumentCompareOut`). |
| 16 | `app/services/task_service.py` | `create_ai_task()`, `update_ai_task()` (updates progress `0–100%`), and `serialize_task()`. |
| 17 | `app/api/routes_tasks.py` | `GET /tasks` and `GET /tasks/{task_id}` endpoints polled by the React client after file upload. |

---

### Stage 4 — Document Parsing, Classification & Chunking
*Goal: Follow how raw PDF/DOCX bytes turn into clean, page-numbered text chunks.*

| Order | File | What to Look For |
| :---: | :--- | :--- |
| 18 | `app/ingestion/parser.py` | `parse_pdf_bytes()` (`pypdf`) and `parse_docx_bytes()` (`python-docx`) extracting page numbers, text, and headings. |
| 19 | `app/ingestion/classifier.py` | Lightweight Scikit-learn `TfidfVectorizer` + `LogisticRegression` pipeline classifying docs (`contract`, `invoice`, `policy`, `report`, `other`). |
| 20 | `app/ingestion/chunker.py` | `chunk_parsed_pages()` using `RecursiveCharacterTextSplitter` (`900` chars, `150` overlap) while keeping `page_number` and `token_count`. |

---

### Stage 5 — Embeddings, Vector Search & Ingestion Pipeline
*Goal: See how chunks become 384-dim vectors, get saved into MongoDB Atlas, and run inside `BackgroundTasks`.*

| Order | File | What to Look For |
| :---: | :--- | :--- |
| 21 | `app/core/embeddings.py` | `embed_texts()` and `embed_query()` calling OpenRouter `/embeddings` (`384` dims) with optional HF fallback. |
| 22 | `app/retrieval/atlas_store.py` | `upsert_document_chunks()` (saves chunks + vectors) and `vector_search()` (MongoDB `$vectorSearch` pre-filtered by `organizationId`). |
| 23 | `app/services/pipeline_runner.py` | Ties Stages 3–5 together in `run_ingestion_pipeline()`: download → parse → classify → chunk → embed → store → audit log. |
| 24 | `app/api/routes_documents.py` | Complete document API: `/upload`, `/search`, `/compare`, `/{id}`, `/{id}/reingest`, `/{id}/chunks`, `/{id}/download`, `/{id}/raw`, and `DELETE`. |

---

### Stage 6 — Grounded RAG Q&A & SSE Streaming
*Goal: Trace how user questions retrieve diverse chunks, block prompt injection, and stream cited answers token-by-token.*

| Order | File | What to Look For |
| :---: | :--- | :--- |
| 25 | `app/retrieval/mmr.py` | `mmr_rerank()` balancing relevance and diversity (`lambda_mult=0.65`) so duplicate chunks don't crowd out other pages. |
| 26 | `app/extraction/prompt_guard.py` | `sanitize_untrusted_text()` and `wrap_evidence_blocks()` putting untrusted document text inside `<document_evidence>` XML tags. |
| 27 | `app/extraction/prompts.py` | `GROUNDED_QA_SYSTEM_PROMPT` and `build_qa_user_prompt()` enforcing `[Page N]` citations and honest refusal. |
| 28 | `app/core/llm_client.py` | LangChain `ChatOpenAI` wrapper exposing `stream_chat()` (for SSE) and `complete_chat()` (for batch/eval). |
| 29 | `app/schemas/qa.py` | `QaRequest`, `CitationRef`, `RetrievalTraceOut`, and `ConversationOut` models. |
| 30 | `app/api/routes_qa.py` | `POST /qa/stream` (`meta`, `citations`, `token`, `done` SSE frames, `< 0.20` refusal threshold) and `/conversations` CRUD. |

---

### Stage 7 — Structured Extraction & Human-in-the-Loop Review
*Goal: Understand how AI extracts typed risk findings and how reviewers approve, edit, or reject them.*

| Order | File | What to Look For |
| :---: | :--- | :--- |
| 31 | `app/schemas/extraction.py` | `ExtractedFinding` (`risk_level`, `confidence`, `evidence_quote`, `chunk_id`), `FindingOut`, and `ReviewFindingRequest`. |
| 32 | `app/extraction/extractor.py` | `extract_from_chunks()` using `instructor` + `AsyncOpenAI` + `validate_and_ground_extraction()` to verify every `chunk_id`. |
| 33 | `app/services/finding_service.py` | `replace_document_findings()` saving extracted findings and document summary into MongoDB. |
| 34 | `app/api/routes_findings.py` | `POST /documents/{id}/extract`, `GET` finding queries, and `PATCH /findings/{id}/review` (reviewer/admin approval + audit log). |

---

### Stage 8 — Evaluation & Benchmarks (`evaluation/`)
*Goal: Learn how retrieval strategies and LLM faithfulness are measured objectively.*

| Order | File | What to Look For |
| :---: | :--- | :--- |
| 35 | `evaluation/dataset/golden_qa.jsonl` | `20` curated enterprise Q&A pairs, expected chunk IDs, expected pages, expected fields, and an out-of-scope refusal case (`q16`). |
| 36 | `evaluation/corpus.py` | In-memory chunks matching `golden_qa.jsonl`, including cross-tenant distractors (`org_beta`) and duplicate chunks. |
| 37 | `evaluation/metrics.py` | Deterministic IR & extraction math (`recall_at_k`, `precision_at_k`, `reciprocal_rank`, `ndcg_at_k`, `page_coverage`, `extraction_field_metrics`). |
| 38 | `evaluation/run_ablation.py` | Compares Baseline Global Search vs. Metadata Pre-Filter vs. Pre-Filter + MMR (`--mode offline` with TF-IDF, `--mode live` with embeddings). |
| 39 | `evaluation/run_ragas.py` | Runs real `ragas` metrics (`Faithfulness`, `AnswerRelevancy`, `ContextPrecision`, `ContextRecall`) in `--mode live`, plus offline citation/F1 checks. |

---

## Quick Verification Commands (Run Inside `server/`)

```rust
# 1. Start the FastAPI server and explore Swagger UI at http://localhost:8000/docs
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# 2. Run retrieval ablation benchmark (offline TF-IDF vs live embeddings)
.\.venv\Scripts\python.exe -m evaluation.run_ablation --mode offline
.\.venv\Scripts\python.exe -m evaluation.run_ablation --mode live

# 3. Run RAGAS answer & context evaluation (offline citation check vs live RAGAS)
.\.venv\Scripts\python.exe -m evaluation.run_ragas --mode offline --max-items 5
.\.venv\Scripts\python.exe -m evaluation.run_ragas --mode live --max-items 3
```

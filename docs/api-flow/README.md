# DocuMind API & State Management Reference (Organized by Page)

This folder documents **every HTTP and SSE API call** in DocuMind—what the React client sends, which files execute the call, what FastAPI validates and saves in MongoDB/R2, what the server returns (success + errors), and how Redux/local state updates across every website page.

---

## Folder Map

```rust
docs/api-flow/
├── README.md                    # Master index, global Redux store map & transport rules
├── 00-global-shell.md           # App boot, WarmupBanner, Logout & 401 JWT Refresh Interceptor
├── 01-login-and-register.md     # /login (LoginPage) & /register (RegisterOrgPage)
├── 02-dashboard.md              # /dashboard (DashboardPage: health, members list, create member)
├── 03-documents.md              # /documents (Library, Semantic Search, Upload, ChunksDrawer, Task Polling)
├── 04-document-workspace.md     # /documents/:documentId (Load, Grounded Q&A SSE, Findings & Review Modal)
├── 05-compare-and-audit.md      # /compare (CompareVersionsPage), /audit-logs (AuditLogsPage) & /* (404)
└── 06-unwired-backend-apis.md   # 4 backend endpoints available in Swagger (/docs) not yet wired in UI
```

---

## Page-by-Page Guide Index

| Guide File | Website Route(s) | React Entry Files | APIs Covered |
| :--- | :--- | :--- | :--- |
| [**00 — Global & Shell**](./00-global-shell.md) | App-wide (`App`, `AppShell`, `WarmupBanner`, interceptors) | [`App.jsx`](../../client/src/App.jsx), [`AppShell.jsx`](../../client/src/components/layout/AppShell.jsx), [`WarmupBanner.jsx`](../../client/src/components/common/WarmupBanner.jsx), [`apiClient.js`](../../client/src/lib/apiClient.js), [`sseClient.js`](../../client/src/lib/sseClient.js) | `GET /auth/me`, `GET /health`, `POST /auth/logout`, `POST /auth/refresh` |
| [**01 — Login & Register**](./01-login-and-register.md) | `/login`, `/register` | [`LoginPage.jsx`](../../client/src/pages/LoginPage.jsx), [`RegisterOrgPage.jsx`](../../client/src/pages/RegisterOrgPage.jsx), [`authSlice.js`](../../client/src/store/slices/authSlice.js) | `POST /auth/login`, `POST /auth/register` |
| [**02 — Dashboard**](./02-dashboard.md) | `/dashboard` | [`DashboardPage.jsx`](../../client/src/pages/DashboardPage.jsx) | `GET /health`, `GET /auth/members`, `POST /auth/members` |
| [**03 — Documents**](./03-documents.md) | `/documents` (`?tab=library`, `?tab=search`, `?tab=upload`) | [`DocumentsPage.jsx`](../../client/src/pages/DocumentsPage.jsx), [`DocumentTable.jsx`](../../client/src/components/documents/DocumentTable.jsx), [`UploadDropzone.jsx`](../../client/src/components/documents/UploadDropzone.jsx), [`ChunksDrawer.jsx`](../../client/src/components/documents/ChunksDrawer.jsx), [`useTaskPolling.js`](../../client/src/hooks/useTaskPolling.js) | `GET /documents`, `POST /documents/search`, `POST /documents/upload`, `POST /documents/{id}/reingest`, `GET /documents/{id}/chunks`, `GET /documents/{id}/download`, `GET /documents/{id}/raw`, `DELETE /documents/{id}`, `GET /tasks/{task_id}` |
| [**04 — Document Workspace**](./04-document-workspace.md) | `/documents/:documentId` | [`DocumentWorkspacePage.jsx`](../../client/src/pages/DocumentWorkspacePage.jsx), [`RagChatPanel.jsx`](../../client/src/components/qa/RagChatPanel.jsx), [`FindingsTable.jsx`](../../client/src/components/findings/FindingsTable.jsx), [`HumanReviewModal.jsx`](../../client/src/components/findings/HumanReviewModal.jsx), [`useRagStream.js`](../../client/src/hooks/useRagStream.js) | `GET /documents/{id}`, `GET /documents/{id}/chunks`, `GET /documents/{id}/findings`, `GET /conversations`, `GET /documents/{id}/download`, `GET /documents/{id}/raw`, `POST /qa/stream`, `DELETE /conversations/{id}`, `POST /documents/{id}/extract`, `PATCH /findings/{id}/review` |
| [**05 — Compare, Audit & 404**](./05-compare-and-audit.md) | `/compare`, `/audit-logs`, `/*` | [`CompareVersionsPage.jsx`](../../client/src/pages/CompareVersionsPage.jsx), [`AuditLogsPage.jsx`](../../client/src/pages/AuditLogsPage.jsx), [`NotFoundPage.jsx`](../../client/src/pages/NotFoundPage.jsx) | `GET /documents`, `GET /documents/compare`, `GET /audit-logs` |
| [**06 — Unwired Backend APIs**](./06-unwired-backend-apis.md) | Swagger UI (`/docs`) | [`routes_auth.py`](../../server/app/api/routes_auth.py), [`routes_tasks.py`](../../server/app/api/routes_tasks.py), [`routes_findings.py`](../../server/app/api/routes_findings.py), [`routes_qa.py`](../../server/app/api/routes_qa.py) | `PATCH /auth/members/{id}/role`, `GET /tasks`, `GET /findings`, `GET /conversations/{id}` |

---

## Global Transport & Security Contract

| Rule | Client Implementation | Server Enforcement |
| :--- | :--- | :--- |
| **Base API URL** | [`env.js`](../../client/src/config/env.js) reads `VITE_API_URL` (falls back to `/api/v1` proxied by [`vite.config.js`](../../client/vite.config.js) to `http://127.0.0.1:8000`) | [`main.py`](../../server/app/main.py#L43-L49) mounts all 7 routers under `/api/v1` with CORS |
| **HTTP Client** | [`apiClient.js`](../../client/src/lib/apiClient.js) uses Axios (`timeout: 60000` ms for Render cold starts) | FastAPI route handlers + Pydantic validation (`422` on schema mismatch) |
| **SSE Stream Client** | [`sseClient.js`](../../client/src/lib/sseClient.js) uses `fetch` + `ReadableStream` (`Accept: text/event-stream`) + `AbortController` | [`routes_qa.py`](../../server/app/api/routes_qa.py) returns `StreamingResponse(..., media_type="text/event-stream")` |
| **Tenant Scoping** | Client **never** sends `organizationId` in request bodies or queries | [`deps.py`](../../server/app/api/deps.py) extracts `org_id` from JWT `access_token` (`current_user["organizationId"]`) |
| **Session Persistence** | Stored in `localStorage["documind_session"]` (`{ user, organization, tokens }`) | Refresh tokens stored as SHA-256 hash (`refreshTokenHash`) in MongoDB `users` |

---

## Redux Store Structure (`client/src/store/index.js`)

```json
{
  "auth": {
    "user": { "id": "...", "name": "...", "email": "...", "role": "admin", "organization_id": "..." },
    "organization": { "id": "...", "name": "...", "slug": "..." },
    "accessToken": "eyJ...",
    "status": "idle | loading | authenticated | failed",
    "error": null
  },
  "documents": {
    "items": [],
    "currentDocument": null,
    "detailLoading": false,
    "tasksByDocId": {},
    "selectedChunksDocId": null,
    "chunks": [],
    "chunksLoading": false,
    "searchHits": [],
    "searching": false,
    "status": "idle | loading | succeeded | failed",
    "uploading": false,
    "error": null
  },
  "findings": {
    "items": [],
    "summary": "",
    "warnings": [],
    "loading": false,
    "extracting": false,
    "reviewing": false,
    "error": null
  },
  "qa": {
    "conversations": [],
    "activeConversationId": null,
    "messages": [],
    "isStreaming": false,
    "error": null
  }
}
```

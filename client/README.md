# DocuMind Client (`React 19` + `Vite 8` Frontend)

This folder contains the frontend SPA for DocuMind, built with **React 19**, **Vite 8**, **Tailwind CSS v4**, **Redux Toolkit**, **React Router**, **Radix UI**, and **Axios / ReadableStream SSE**. It is styled with a Razorpay-inspired light enterprise workspace + dark navy sidebar layout and deployed to **Vercel**.

---

## Folder Tree

```rust
client/
├── index.html                  # Root HTML shell, Inter & JetBrains Mono Google Fonts
├── package.json                # Dependencies and pnpm scripts (dev, build, lint, preview)
├── vite.config.js              # @ alias, Rolldown vendor chunk splitting & /api -> :8000 proxy
├── vercel.json                 # SPA fallback rewrite to /index.html on Vercel
├── .oxlintrc.json              # Oxlint React hooks & fast-refresh rules
├── public/                     # Static icons (favicon.svg, icons.svg)
└── src/
    ├── main.jsx                # React root, ErrorBoundary, Redux Provider, TooltipProvider, BrowserRouter
    ├── App.jsx                 # Lazy route loading, auth/session sync & ProtectedRoute + AppShell tree
    ├── index.css               # Tailwind v4 @theme fintech tokens & custom/stable scrollbar CSS
    ├── config/                 # env.js, constants.js (mirrors backend enums)
    ├── lib/                    # apiClient.js (Axios + 401 refresh lock), sseClient.js, cn.js
    ├── store/                  # Redux store + auth, documents, findings & qa slices
    ├── hooks/                  # useTaskPolling.js, useRagStream.js
    ├── components/
    │   ├── common/             # ErrorBoundary.jsx, WarmupBanner.jsx
    │   ├── layout/             # AppShell.jsx, ProtectedRoute.jsx
    │   ├── ui/                 # Button, Card, Badge, Select, Accordion, Tooltip
    │   ├── documents/          # UploadDropzone.jsx, DocumentTable.jsx, ChunksDrawer.jsx
    │   ├── findings/           # FindingsTable.jsx, HumanReviewModal.jsx
    │   └── qa/                 # RagChatPanel.jsx, RetrievedChunkCard.jsx
    └── pages/                  # Login, RegisterOrg, Dashboard, Documents, DocumentWorkspace, CompareVersions, AuditLogs, NotFound
```

---

## Recommended Reading Order (5 Stages)

Read `client/` in this order so each layer builds naturally on the previous one:

1. **App Entry & Routing**: `index.html` → `src/main.jsx` → `src/App.jsx` → `src/index.css` → `vite.config.js`
2. **Config & Networking**: `src/config/env.js` → `src/config/constants.js` → `src/lib/apiClient.js` → `src/lib/sseClient.js`
3. **Redux Store & Hooks**: `src/store/index.js` → `src/store/slices/*.js` → `src/hooks/useTaskPolling.js` → `src/hooks/useRagStream.js`
4. **Layout & UI Primitives**: `src/components/layout/` → `src/components/common/` → `src/components/ui/`
5. **Feature Components & Pages**: `src/pages/LoginPage.jsx` → `DashboardPage.jsx` → `DocumentsPage.jsx` → `DocumentWorkspacePage.jsx` → `CompareVersionsPage.jsx` → `AuditLogsPage.jsx`

---

## File-by-File Guide

### 1. Root Configuration & Entry Files

| File | What It Does |
| :--- | :--- |
| `index.html` | Loads `Inter` and `JetBrains Mono` fonts and mounts `#root` to `/src/main.jsx`. |
| `package.json` | Defines React 19, Redux Toolkit, React Router, Tailwind CSS v4, Radix UI, Lucide icons, Axios, and `oxlint` scripts. |
| `vite.config.js` | Configures `@` → `./src` path alias, splits `react-vendor`, `state-vendor`, and `ui-vendor` chunks via `rolldownOptions`, and proxies `/api` to `http://127.0.0.1:8000` in local dev. |
| `vercel.json` | Rewrites all SPA paths to `/index.html` so deep links (like `/documents/:id`) work on Vercel. |
| `.oxlintrc.json` | Enables `react/rules-of-hooks` and `react/only-export-components` linting checks. |
| `src/main.jsx` | Wraps `<App />` in `StrictMode`, `<ErrorBoundary>`, Redux `<Provider>`, Radix `<TooltipProvider>`, and `<BrowserRouter>`. |
| `src/App.jsx` | Lazy-loads all 8 page routes inside `<Suspense>`, registers the `401` force-logout handler, restores `/auth/me` sessions, and mounts `<ProtectedRoute>` + `<AppShell>`. |
| `src/index.css` | Declares Tailwind v4 `@theme` color/font tokens (`canvas`, `surface`, `navy`, `accent`, `success`, `warning`, `danger`) and `.custom-scrollbar` / `.stable-scrollbar` classes. |

---

### 2. `src/config/` & `src/lib/` — Constants, HTTP & SSE Clients

| File | What It Does |
| :--- | :--- |
| `config/env.js` | Exports `ENV.API_URL` (from `VITE_API_URL` or `/api/v1` proxy fallback) and `ENV.APP_NAME`. |
| `config/constants.js` | Mirrors backend enums (`ROLES`, `DOCUMENT_STATUS`, `TASK_STATUS`, `DOC_TYPES`, `REVIEW_STATUS`) so UI checks never drift from FastAPI constants. |
| `lib/cn.js` | Merges conditional Tailwind class names cleanly using `clsx` + `tailwind-merge`. |
| `lib/apiClient.js` | Creates the `60s`-timeout Axios client, reads/writes `documind_session` in `localStorage`, attaches Bearer JWT headers, and shares a single `inFlightRefresh` lock via `refreshAccessToken()` on `401` responses. |
| `lib/sseClient.js` | Sends `POST /api/v1/qa/stream` with `fetch`, refreshes expired access tokens using `refreshAccessToken()`, and parses `event:` / `data:` frames incrementally from `response.body.getReader()`. |

---

### 3. `src/store/` — Redux Toolkit Store & Slices

| File | What It Does |
| :--- | :--- |
| `store/index.js` | Combines `auth`, `documents`, `findings`, and `qa` reducers into the global Redux `store`. |
| `slices/authSlice.js` | Thunks (`registerOrg`, `loginUser`, `fetchCurrentSession`, `logoutUser`) + `clearAuthError` and `forceLogout` reducers; hydrates initial session from `localStorage`. |
| `slices/documentsSlice.js` | Thunks for `fetchDocuments`, `uploadDocument`, `pollTaskStatus`, `reingestDocument`, `fetchDocumentDetail`, `fetchDocumentChunks`, `semanticSearchDocuments`, `deleteDocument`, and `downloadDocument` (R2 presigned redirect or `/raw` blob download). |
| `slices/findingsSlice.js` | Thunks for `fetchDocumentFindings`, `extractDocumentFindings` (`POST /documents/{id}/extract`), and `reviewFinding` (`PATCH /findings/{id}/review`), plus `summary` and `warnings` state. |
| `slices/qaSlice.js` | Thunks for `fetchConversations` and `deleteConversation`, plus streaming turn reducers (`startStreamTurn`, `setStreamMeta`, `attachStreamCitations`, `appendStreamToken`, `finishStreamTurn`, `failStreamTurn`). |

---

### 4. `src/hooks/` — Custom React Hooks

| File | What It Does |
| :--- | :--- |
| `useTaskPolling.js` | Watches `documents.tasksByDocId` and polls `/tasks/{taskId}` every `2000ms` for queued/running jobs until completion or failure, then refreshes the document list. |
| `useRagStream.js` | Coordinates `qaSlice` actions with `streamSsePost('/qa/stream', ...)` and holds an `AbortController` ref so users can stop token generation mid-stream. |

---

### 5. `src/components/ui/`, `layout/` & `common/` — Shell & Reusable Primitives

| File | What It Does |
| :--- | :--- |
| `layout/AppShell.jsx` | Renders the fixed `240px` deep-navy (`bg-navy`) left sidebar (Workspace + Governance nav links, organization badge, user initials, Sign Out), mobile slide-over drawer + floating button, `<WarmupBanner />`, and scrollable `<main>` viewport. |
| `layout/ProtectedRoute.jsx` | Redirects unauthenticated visitors to `/login` and enforces optional `allowedRoles` (`admin` / `reviewer`) before rendering child `<Outlet />` routes. |
| `common/ErrorBoundary.jsx` | Catches unexpected React rendering crashes and presents a friendly recovery screen with a page reload button. |
| `common/WarmupBanner.jsx` | Pings `/api/v1/health` on shell mount and displays a waking/offline status banner with a Retry button during Render cold starts (`> 1.8s`). |
| `ui/Button.jsx` | Shared button primitive supporting `primary`, `secondary`, `subtle`, `danger`, and `ghost` variants across `xs`, `sm`, `md`, `lg`, and `icon` sizes. |
| `ui/Card.jsx` | Surface container primitive (`Card`, `CardTitle`, `CardDescription`) with subtle `1px` slate borders and soft shadow. |
| `ui/Badge.jsx` | Status and role pill (`default`, `accent`, `success`, `warning`, `danger`). |
| `ui/Select.jsx` | Accessible dropdown built on `@radix-ui/react-select` (used for status filters, member roles, and version comparison pickers). |
| `ui/Accordion.jsx` | Collapsible panel wrapper built on `@radix-ui/react-accordion` (used for the expandable Retrieval Trace metrics). |
| `ui/Tooltip.jsx` | Hover tooltip wrapper (`TooltipProvider`, `Tooltip`) built on `@radix-ui/react-tooltip`. |

---

### 6. `src/components/documents/`, `findings/` & `qa/` — Feature Modules

| File | What It Does |
| :--- | :--- |
| `documents/UploadDropzone.jsx` | Drag-and-drop / click file uploader validating `.pdf` / `.docx` extensions and the `15 MB` limit, showing an "Upload in progress..." indicator and server task status. |
| `documents/DocumentTable.jsx` | Displays organization documents (`filename`, `version`, `page_count`, `doc_type`, `size_bytes`, status badge showing `in progress` / `ready` / `failed`), **Workspace**, **Chunks**, **Index**, **Download**, and role-gated **Delete** actions. |
| `documents/ChunksDrawer.jsx` | Slide-over `@radix-ui/react-dialog` drawer that opens from any row in the document list with instant keyword/heading/page filtering over indexed chunks. |
| `findings/FindingsTable.jsx` | Displays Instructor-extracted findings with executive summary, risk-level filters (`all`, `high`, `medium`, `low`), review status badges, `[Page N]` chunk jump links, and **Review** trigger for admins/reviewers. |
| `findings/HumanReviewModal.jsx` | `@radix-ui/react-dialog` modal allowing `admin` and `reviewer` roles to **Approve**, **Edit** (with corrected value input), or **Reject** a finding with optional notes. |
| `qa/RagChatPanel.jsx` | Grounded Q&A chat UI with prompt presets, Markdown formatting (`**bold**`, `` `code` ``, lists), clickable inline `[Page N]` citations, smart bottom auto-scroll, stop streaming button, and collapsible Retrieval Trace telemetry. |
| `qa/RetrievedChunkCard.jsx` | Clickable citation card showing source filename, page number, cosine/MMR similarity score, and quoted snippet. |

---

### 7. `src/pages/` — Route Views

| File | Route | What It Does |
| :--- | :--- | :--- |
| `LoginPage.jsx` | `/login` | Split navy showcase + email/password sign-in form; redirects authenticated users to `/dashboard`. |
| `RegisterOrgPage.jsx` | `/register` | Split navy showcase + organization & admin signup form (`POST /auth/register`). |
| `DashboardPage.jsx` | `/dashboard` | Shows tenant overview (`organization.id`, role, MongoDB & R2 readiness), organization members list, and admin team member creation form. |
| `DocumentsPage.jsx` | `/documents` | URL-synced 3-tab hub: **Document Library** (`/` + `<ChunksDrawer />`), **Semantic Search** (`?tab=search`), and **Upload Document** (`?tab=upload`). |
| `DocumentWorkspacePage.jsx` | `/documents/:documentId` | Split document workspace pairing page-filterable chunk reader on the left with **Grounded Q&A** + saved conversations and **Structured Findings** tabs on the right. |
| `CompareVersionsPage.jsx` | `/compare` | Lets users select Base (`v1`) and Target (`v2`) documents and inspect `changed`, `added`, `removed`, and `unchanged` finding diffs side by side. |
| `AuditLogsPage.jsx` | `/audit-logs` | Role-protected (`admin` / `reviewer`) table displaying tenant audit events (`action`, `resource_type`, `actor_id`, `timestamp`). |
| `NotFoundPage.jsx` | `*` | Clean fallback page with links back to `/dashboard` and `/documents`. |

---

## Common Commands (Run Inside `client/`)

```rust
# 1. Install dependencies
pnpm install

# 2. Start Vite dev server (proxies /api -> http://127.0.0.1:8000)
pnpm run dev

# 3. Run Oxlint static checks
pnpm run lint

# 4. Build optimized production bundle into dist/
pnpm run build
```

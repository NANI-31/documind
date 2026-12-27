# 02 — Dashboard / Overview Page (`/dashboard`)

The Overview page (`DashboardPage.jsx`) uses **local React `useState`** (not Redux thunks) for system health and organization member management, while reading `user` and `organization` from Redux `state.auth`.

---

## Page API & Role Matrix

| # | Trigger / Action | Method & Path | Who Can Call | Local `useState` Updated |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Page mount | `GET /api/v1/health` | All roles (`admin`, `reviewer`, `member`) | `health` |
| 2 | Page mount | `GET /api/v1/auth/members` | `admin`, `reviewer` (`canViewMembers`) | `members` |
| 3 | Submit **Create Member** form | `POST /api/v1/auth/members` | `admin` only (`isAdmin`) | Prepends new user to `members`, resets `memberForm`, sets `memberMessage`/`memberError` |

---

## 1. Load System Health Status — `GET /api/v1/health`

- **Client File**: [`DashboardPage.jsx`](../../client/src/pages/DashboardPage.jsx#L25-L38) (`apiClient.get('/health')`)
- **Server File**: [`routes_health.py`](../../server/app/api/routes_health.py#L9-L30)

### What Client Sends

```rust
GET /api/v1/health HTTP/1.1
```

### What Server Returns (`200 OK`)

```json
{
  "status": "ok",
  "service": "documind-api",
  "environment": "development",
  "database_configured": true,
  "database_status": "connected",
  "storage_mode": "r2"
}
```

### State Update (`DashboardPage` Local `useState`)

| Outcome | State Mutation | UI Effect |
| :--- | :--- | :--- |
| **Success (`200`)** | `setHealth(res.data)` | Renders MongoDB badge (`connected`) + storage status (`Cloudflare R2 Ready` or `Local Dev Storage`) |
| **Error** | `setHealth({ database_status: 'offline' })` | Shows `offline` in status pill |

---

## 2. List Organization Members — `GET /api/v1/auth/members`

- **Client File**: [`DashboardPage.jsx`](../../client/src/pages/DashboardPage.jsx#L40-L54) (`apiClient.get('/auth/members')`)
- **Server Files**: [`routes_auth.py`](../../server/app/api/routes_auth.py#L249-L262), [`deps.py`](../../server/app/api/deps.py#L79-L90), [`auth.py`](../../server/app/schemas/auth.py#L62-L67)
- **Database Collection**: `users` (filtered by `organizationId`, sorted by `createdAt` desc, max `100` rows).

### What Client Sends

```rust
GET /api/v1/auth/members HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

### What Server Receives & Enforces

- `require_roles(Role.ADMIN, Role.REVIEWER)` rejects `member` accounts with `403 Forbidden`.
- Queries only users matching `current_user["organizationId"]`.

### What Server Returns (`200 OK` `list[UserOut]`)

```json
[
  {
    "id": "67a1f0b2c3d4e5f607080922",
    "name": "Priya Nair",
    "email": "priya@acme.ai",
    "role": "reviewer",
    "organization_id": "67a1f0b2c3d4e5f607080901"
  },
  {
    "id": "67a1f0b2c3d4e5f607080910",
    "name": "Siva Chundu",
    "email": "siva@acme.ai",
    "role": "admin",
    "organization_id": "67a1f0b2c3d4e5f607080901"
  }
]
```

**Error (`403 Forbidden` if called by a `member`)**:

```json
{
  "detail": "Insufficient role permissions for this action."
}
```

### State Update (`DashboardPage` Local `useState`)

- Success: `setMembers(res.data || [])`
- Error: `setMembers([])`

---

## 3. Create Team Member — `POST /api/v1/auth/members`

- **Client File**: [`DashboardPage.jsx`](../../client/src/pages/DashboardPage.jsx#L56-L68) (`handleAddMember` -> `apiClient.post('/auth/members', memberForm)`)
- **Server Files**: [`routes_auth.py`](../../server/app/api/routes_auth.py#L265-L306), [`auth.py`](../../server/app/schemas/auth.py#L46-L67), [`security.py`](../../server/app/core/security.py#L11-L13), [`audit_service.py`](../../server/app/services/audit_service.py)
- **Database Collections**: `users` (insert), `auditLogs` (insert `auth.member_created`).

### End-to-End Flow

```rust
Admin submits "Add Team Member" form [DashboardPage.jsx]
   -> apiClient.post('/auth/members', memberForm)
   -> require_roles(ADMIN) verifies caller is org admin
   -> CreateMemberRequest validates email & min 8-char password
   -> Rejects duplicate email (409); hashes password with bcrypt
   -> Inserts new user scoped to admin's organizationId + writes auditLogs
   -> Returns 201 UserOut
   -> Client prepends member into local `members` state & resets form
```

### What Client Sends

```rust
POST /api/v1/auth/members HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
Content-Type: application/json
```

```json
{
  "name": "Priya Nair",
  "email": "priya@acme.ai",
  "password": "ReviewerPass123!",
  "role": "reviewer"
}
```

### What Server Receives & Validates

- `CreateMemberRequest`: `name` (`2..80`), normalized `email`, `password` (`8..128`), `role` (`admin` | `reviewer` | `member`).
- Note: **Duplicate user `name` is allowed**; only duplicate `email` returns `409 Conflict`.
- `organizationId` is taken strictly from `current_user["organizationId"]` (never from the payload).

### What Server Returns

**Success (`201 Created` `UserOut`)**:

```json
{
  "id": "67a1f0b2c3d4e5f607080922",
  "name": "Priya Nair",
  "email": "priya@acme.ai",
  "role": "reviewer",
  "organization_id": "67a1f0b2c3d4e5f607080901"
}
```

**Error (`409 Conflict`)**:

```json
{
  "detail": "An account with this email already exists."
}
```

### State Update (`DashboardPage` Local `useState`)

| Stage | Local State Changes |
| :--- | :--- |
| **Before Submit** | `setMemberMessage('')`, `setMemberError('')` |
| **On `201 Created`** | `setMembers((prev) => [created.data, ...prev])`, `setMemberMessage("Added priya@acme.ai as reviewer.")`, resets `memberForm` (`role: "reviewer"`) |
| **On Error (`403`/`409`/`422`)** | `setMemberError(err.response?.data?.detail || "Failed to add member.")` |

# 00 — Global & App-Shell API Calls

These 4 API calls run globally across the application (independent of a specific page): session validation on app boot, Render backend health checks, user logout, and automatic `401` token rotation for both Axios and SSE requests.

---

## Summary Table

| # | Action / Trigger | Method & Path | Client Files | Server Files | State Managed In |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | Verify existing session on app startup | `GET /api/v1/auth/me` | [`App.jsx`](../../client/src/App.jsx), [`authSlice.js`](../../client/src/store/slices/authSlice.js), [`apiClient.js`](../../client/src/lib/apiClient.js) | [`routes_auth.py`](../../server/app/api/routes_auth.py#L231-L246), [`deps.py`](../../server/app/api/deps.py#L38-L76), [`auth.py`](../../server/app/schemas/auth.py#L62-L73) | Redux `auth` + `localStorage` |
| 2 | Backend health & Render cold-start check | `GET /api/v1/health` | [`WarmupBanner.jsx`](../../client/src/components/common/WarmupBanner.jsx), [`apiClient.js`](../../client/src/lib/apiClient.js) | [`routes_health.py`](../../server/app/api/routes_health.py#L9-L30), [`db.py`](../../server/app/core/db.py#L47-L49), [`storage.py`](../../server/app/core/storage.py#L20-L22) | Local `WarmupBanner` state (`phase`) |
| 3 | Click **Sign out** in sidebar | `POST /api/v1/auth/logout` | [`AppShell.jsx`](../../client/src/components/layout/AppShell.jsx), [`authSlice.js`](../../client/src/store/slices/authSlice.js), [`apiClient.js`](../../client/src/lib/apiClient.js) | [`routes_auth.py`](../../server/app/api/routes_auth.py#L210-L228), [`audit_service.py`](../../server/app/services/audit_service.py) | Redux `auth` + `localStorage` + redirect |
| 4 | Automatic token rotation on `401` | `POST /api/v1/auth/refresh` | [`apiClient.js`](../../client/src/lib/apiClient.js), [`sseClient.js`](../../client/src/lib/sseClient.js) | [`routes_auth.py`](../../server/app/api/routes_auth.py#L167-L207), [`security.py`](../../server/app/core/security.py#L47-L94), [`auth.py`](../../server/app/schemas/auth.py#L42-L86) | `localStorage` + Axios header + `forceLogout` on fail |

---

## 1. Verify Session on App Boot — `GET /api/v1/auth/me`

- **When Called**: Automatically inside [`App.jsx`](../../client/src/App.jsx#L31-L35) whenever `auth.accessToken` is truthy (e.g., on page reload when `localStorage["documind_session"]` restores `accessToken`).
- **Role / Auth**: Any authenticated user (`Bearer <access_token>`).
- **Database Collections Touched**: `users` (read via `get_current_user`), `organizations` (read by `_id`).

### End-to-End Flow

```rust
App.jsx (useEffect)
  -> dispatch(fetchCurrentSession()) [authSlice.js]
  -> apiClient.get('/auth/me')
  -> FastAPI deps.get_current_user() validates JWT & loads user
  -> routes_auth.get_me() loads organization doc
  -> Returns 200 { user, organization }
  -> authSlice.fulfilled updates user & organization + syncs localStorage
```

### What Client Sends

```rust
GET /api/v1/auth/me HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
Content-Type: application/json
```

### What Server Receives & Executes

1. [`deps.py`](../../server/app/api/deps.py#L38-L76) (`get_current_user`) verifies the Bearer token (`decode_token(..., token_type="access")`), ensures `user_id` and `org_id` exist, and checks `db["users"].find_one({"_id": ObjectId(user_id), "organizationId": org_id})` with `isActive: True`.
2. [`routes_auth.py`](../../server/app/api/routes_auth.py#L231-L246) (`get_me`) fetches `db["organizations"].find_one({"_id": ObjectId(current_user["organizationId"])})`.

### What Server Returns

**Success (`200 OK`)**:

```json
{
  "user": {
    "id": "67a1f0b2c3d4e5f607080910",
    "name": "Siva Chundu",
    "email": "siva@acme.ai",
    "role": "admin",
    "organization_id": "67a1f0b2c3d4e5f607080901"
  },
  "organization": {
    "id": "67a1f0b2c3d4e5f607080901",
    "name": "Acme Legal Ops",
    "slug": "acme-legal-ops-9f2a1c"
  }
}
```

**Error (`401 Unauthorized` — expired/invalid token or inactive user)**:

```json
{
  "detail": "Token expired."
}
```

*(Note: A `401` first triggers `POST /api/v1/auth/refresh` automatically via `apiClient.js`; only if refresh also fails does `fetchCurrentSession.rejected` run.)*

### State Management Lifecycle (`authSlice.js`)

| Lifecycle Stage | Redux `state.auth` Changes | Side Effects |
| :--- | :--- | :--- |
| **`fetchCurrentSession.fulfilled`** | `status = "authenticated"`, `user = payload.user`, `organization = payload.organization` | Merges updated `user` & `organization` into `localStorage["documind_session"]` |
| **`fetchCurrentSession.rejected`** | `user = null`, `organization = null`, `accessToken = null`, `status = "idle"` | `writeStoredSession(null)` + `setAuthToken(null)` |

---

## 2. Backend Health & Cold-Start Banner — `GET /api/v1/health`

- **When Called**: Once when [`AppShell.jsx`](../../client/src/components/layout/AppShell.jsx#L194) mounts [`WarmupBanner.jsx`](../../client/src/components/common/WarmupBanner.jsx) (persists across protected routes without re-pinging on route change), and whenever the user clicks **Retry**. *(Also called on `/dashboard` — see [`02-dashboard.md`](./02-dashboard.md).)*
- **Role / Auth**: Public (no JWT required).
- **Database Collections Touched**: Admin `ping` command (`db.command("ping")`).

### What Client Sends

```rust
GET /api/v1/health HTTP/1.1
```

### What Server Receives & Executes

[`routes_health.py`](../../server/app/api/routes_health.py#L9-L30) inspects `get_db_instance()`, runs `await db.command("ping")`, and reads `get_storage_mode()` (`"r2"` or `"local"`).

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

### State Management Lifecycle (`WarmupBanner.jsx` Local State)

| Condition | Local State (`phase`, `attempt`) | UI Rendered |
| :--- | :--- | :--- |
| Initial mount | `phase = "checking"` | `null` (banner hidden) |
| Request takes `> 1800ms` (Render cold start) | `phase = "waking"` | Amber banner: `"Waking up FastAPI backend on Render..."` |
| Request resolves `200` | `phase = "ready"` | Clears timer, hides banner |
| Request throws / network error | `phase = "offline"` | Rose banner: `"Backend /api/v1/health is unreachable right now."` + **Retry** (`attempt + 1`) |

---

## 3. Sign Out — `POST /api/v1/auth/logout`

- **When Called**: Clicking **Sign out** in the desktop sidebar or mobile drawer in [`AppShell.jsx`](../../client/src/components/layout/AppShell.jsx#L29-L33).
- **Role / Auth**: Any authenticated user (`Bearer <access_token>`).
- **Database Collections Touched**: `users` (update `refreshTokenHash: null`), `auditLogs` (insert `auth.logout`).

### What Client Sends

```rust
POST /api/v1/auth/logout HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### What Server Receives & Executes

1. [`routes_auth.py`](../../server/app/api/routes_auth.py#L210-L228) clears `refreshTokenHash` on the matching `user_doc` (`_id` + `organizationId`) so existing refresh tokens can no longer be rotated.
2. Calls `record_audit_log(...)` with `action="auth.logout"`, `resource_type="user"`.

### What Server Returns (`200 OK`)

```json
{
  "status": "logged_out"
}
```

### State Management Lifecycle (`authSlice.js` + `AppShell.jsx`)

| Stage | Redux / Local Changes | Side Effects |
| :--- | :--- | :--- |
| **`logoutUser` `finally` block** | — | Always runs `writeStoredSession(null)` & `setAuthToken(null)` even if network call fails |
| **`logoutUser.fulfilled`** | `auth.user = null`, `auth.organization = null`, `auth.accessToken = null`, `auth.status = "idle"`, `auth.error = null` | `AppShell` navigates to `/login` (`replace: true`) |

---

## 4. Automatic Refresh Token Rotation — `POST /api/v1/auth/refresh`

- **When Called**: Automatically whenever **any** protected Axios request ([`apiClient.js`](../../client/src/lib/apiClient.js#L50-L120)) or SSE stream request ([`sseClient.js`](../../client/src/lib/sseClient.js#L46-L54)) receives HTTP `401 Unauthorized` (excluding `/auth/login`, `/auth/register`, `/auth/refresh`).
- **Concurrency Safety**: Both `apiClient.js` and `sseClient.js` call the single shared `refreshAccessToken()` function locked by `inFlightRefresh`. If 4 simultaneous requests return `401`, only **1** `POST /auth/refresh` network call is sent; all 4 await the same promise so single-use refresh token rotation never triggers false reuse revocation.
- **Database Collections Touched**: `users` (read + overwrite `refreshTokenHash` — or wipe `refreshTokenHash: null` on reuse!), `organizations` (read).

### What Client Sends

```rust
POST /api/v1/auth/refresh HTTP/1.1
Content-Type: application/json
```

```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

### What Server Receives & Validates ([`routes_auth.py`](../../server/app/api/routes_auth.py#L167-L207))

1. Validates `RefreshRequest` (`refresh_token` min length `10`).
2. `decode_token(payload.refresh_token, token_type="refresh")` checks signature, expiry (`7` days default), and `type == "refresh"`.
3. Compares `hash_token(payload.refresh_token)` (`sha256`) with `user_doc["refreshTokenHash"]`.
   - **Reuse Detection**: If `stored_hash` is missing or mismatches, wipes `refreshTokenHash = None` in MongoDB and returns `401`.
4. Otherwise calls `_issue_session(db, user_doc, org_doc)` to generate a brand-new `access_token` (`15m`) + `refresh_token` (`7d`) and saves the new `refreshTokenHash`.

### What Server Returns

**Success (`200 OK` `AuthSessionOut`)**:

```json
{
  "user": {
    "id": "67a1f0b2c3d4e5f607080910",
    "name": "Siva Chundu",
    "email": "siva@acme.ai",
    "role": "admin",
    "organization_id": "67a1f0b2c3d4e5f607080901"
  },
  "organization": {
    "id": "67a1f0b2c3d4e5f607080901",
    "name": "Acme Legal Ops",
    "slug": "acme-legal-ops-9f2a1c"
  },
  "tokens": {
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer"
  }
}
```

**Error (`401 Unauthorized` — expired, invalid, or reused token)**:

```json
{
  "detail": "Refresh token revoked or reused."
}
```

### State Management Lifecycle (`apiClient.js` + `App.jsx`)

| Outcome | What Happens on Client |
| :--- | :--- |
| **Refresh succeeds (`200`)** | Writes updated session to `localStorage["documind_session"]`, sets `apiClient.defaults.headers.common.Authorization = Bearer <new_token>`, retries original Axios/SSE request seamlessly |
| **Refresh fails or missing token** | Clears `localStorage` & Axios header, invokes `onUnauthorizedCallback()` registered by `App.jsx` -> dispatches `forceLogout()` (`auth.user = null`, `auth.accessToken = null`) -> `ProtectedRoute` redirects to `/login` |

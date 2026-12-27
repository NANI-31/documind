# 01 — Login (`/login`) & Register Organization (`/register`)

Both authentication pages run **without** `AppShell` (public routes) and store returned JWT sessions into Redux `state.auth` + `localStorage["documind_session"]`.

---

## Page Overview

| Route | React Page | API Called | Auth Required | State Slice Updated |
| :--- | :--- | :--- | :---: | :--- |
| `/login` | [`LoginPage.jsx`](../../client/src/pages/LoginPage.jsx) | `POST /api/v1/auth/login` | Public | Redux `auth` + `localStorage` |
| `/register` | [`RegisterOrgPage.jsx`](../../client/src/pages/RegisterOrgPage.jsx) | `POST /api/v1/auth/register` | Public | Redux `auth` + `localStorage` |

---

## 1. Login Page (`/login`) — `POST /api/v1/auth/login`

### File References

| Layer | File | Key Function / Symbol |
| :--- | :--- | :--- |
| **UI Form** | [`LoginPage.jsx`](../../client/src/pages/LoginPage.jsx#L11-L24) | `handleSubmit()`, `form` (`email`, `password`) |
| **Redux Thunk & Reducer** | [`authSlice.js`](../../client/src/store/slices/authSlice.js#L28-L133) | `loginUser`, `clearAuthError` |
| **HTTP Client & Storage** | [`apiClient.js`](../../client/src/lib/apiClient.js#L15-L41) | `writeStoredSession()`, `setAuthToken()` |
| **FastAPI Route** | [`routes_auth.py`](../../server/app/api/routes_auth.py#L139-L165) | `login()`, `_issue_session()` |
| **Request / Response Schemas** | [`auth.py`](../../server/app/schemas/auth.py#L29-L86) | `LoginRequest`, `AuthSessionOut` |
| **Password & JWT Helpers** | [`security.py`](../../server/app/core/security.py#L16-L65) | `verify_password()`, `create_access_token()`, `create_refresh_token()` |
| **Audit Logger** | [`audit_service.py`](../../server/app/services/audit_service.py#L5-L27) | `record_audit_log()` |

### End-to-End Request Flow

```rust
User clicks "Sign In" [LoginPage.jsx]
   -> dispatch(loginUser(form)) [authSlice.js]
   -> apiClient.post('/auth/login', form)
   -> FastAPI LoginRequest validates & normalizes email (strip + lowercase)
   -> MongoDB find_one user by email + bcrypt verify_password()
   -> MongoDB update users.refreshTokenHash (SHA-256) + insert auditLogs (auth.login)
   -> Returns 200 AuthSessionOut { user, organization, tokens }
   -> Client saves session to localStorage, sets Bearer header, updates Redux auth
   -> LoginPage navigates to /dashboard
```

### What Client Sends

```rust
POST /api/v1/auth/login HTTP/1.1
Content-Type: application/json
```

```json
{
  "email": "siva@acme.ai",
  "password": "StrongPassword123!"
}
```

### What Server Receives, Validates & Mutates

1. **Schema Validation (`LoginRequest`)**:
   - `email`: trimmed & lowercased via `_normalize_email()` (`^[^@\s]+@[^@\s]+\.[^@\s]+$`).
   - `password`: `1..128` characters.
2. **Database Reads**:
   - `db["users"].find_one({"email": payload.email})`
   - `db["organizations"].find_one({"_id": ObjectId(user_doc["organizationId"])})`
3. **Database Writes**:
   - Inserts immutable event into `auditLogs`: `action="auth.login"`, `resourceType="user"`.
   - Updates `users.refreshTokenHash = sha256(refresh_token)` and `users.updatedAt`.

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
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "bearer"
  }
}
```

**Error Examples**:

| HTTP Status | Example JSON Body | When Returned |
| :-: | :--- | :--- |
| **`401 Unauthorized`** | `{ "detail": "Invalid email or password." }` | Email not found or `bcrypt` check fails |
| **`403 Forbidden`** | `{ "detail": "User account is disabled." }` | `user_doc["isActive"]` is `False` |
| **`422 Unprocessable Entity`** | `{ "detail": [{ "msg": "Value error, Please provide a valid email address." }] }` | Invalid email format |
| **`503 Service Unavailable`** | `{ "detail": "Database connection failed. Check MongoDB URI and Atlas network access." }` | MongoDB unreachable |

### State Management Lifecycle (`authSlice.js`)

| Stage | Redux `state.auth` Snapshot | Side Effects |
| :--- | :--- | :--- |
| **`loginUser.pending`** | `status: "loading"`, `error: null` | Button disabled (`"Signing in..."`) |
| **`loginUser.fulfilled`** | `status: "authenticated"`, `user`, `organization`, `accessToken` set | `writeStoredSession(data)` + `setAuthToken(access_token)` + `navigate('/dashboard')` |
| **`loginUser.rejected`** | `status: "failed"`, `error: "Invalid email or password."` | Renders red alert box (`clearAuthError()` runs on next input edit) |

---

## 2. Register Organization Page (`/register`) — `POST /api/v1/auth/register`

### File References

| Layer | File | Key Function / Symbol |
| :--- | :--- | :--- |
| **UI Form** | [`RegisterOrgPage.jsx`](../../client/src/pages/RegisterOrgPage.jsx#L7-L28) | `handleSubmit()`, `form` (`organization_name`, `name`, `email`, `password`) |
| **Redux Thunk & Reducer** | [`authSlice.js`](../../client/src/store/slices/authSlice.js#L14-L119) | `registerOrg`, `clearAuthError` |
| **HTTP Client & Storage** | [`apiClient.js`](../../client/src/lib/apiClient.js#L15-L41) | `writeStoredSession()`, `setAuthToken()` |
| **FastAPI Route** | [`routes_auth.py`](../../server/app/api/routes_auth.py#L83-L136) | `register_organization()`, `_slugify()`, `_issue_session()` |
| **Request / Response Schemas** | [`auth.py`](../../server/app/schemas/auth.py#L16-L86) | `RegisterRequest`, `AuthSessionOut` |
| **Password & JWT Helpers** | [`security.py`](../../server/app/core/security.py#L11-L65) | `hash_password()`, `create_access_token()`, `create_refresh_token()` |

### What Client Sends

```rust
POST /api/v1/auth/register HTTP/1.1
Content-Type: application/json
```

```json
{
  "organization_name": "Acme Legal Ops",
  "name": "Siva Chundu",
  "email": "siva@acme.ai",
  "password": "StrongPassword123!"
}
```

### What Server Receives, Validates & Mutates

1. **Schema Validation (`RegisterRequest`)**:
   - `organization_name`: `2..100` chars (duplicate organization display names are allowed; `_slugify` adds a random `secrets.token_hex(3)` suffix so `slug` is unique).
   - `name`: `2..80` chars.
   - `email`: normalized via `_normalize_email()`.
   - `password`: `8..128` chars.
2. **Duplicate Email Guard**: Queries `db["users"].find_one({"email": payload.email})`; returns `409 Conflict` if found.
3. **Database Inserts**:
   - `organizations`: `{ _id, name, slug, settings: { allowedMimeTypes: [PDF, DOCX], maxFileSizeMb: 15 }, createdAt }`
   - `users`: `{ _id, name, email, passwordHash, role: "admin", organizationId, isActive: true, refreshTokenHash, createdAt, updatedAt }`
   - `auditLogs`: `action="auth.register"`, `resourceType="organization"`.

### What Server Returns

**Success (`201 Created` `AuthSessionOut`)**:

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
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "bearer"
  }
}
```

**Error (`409 Conflict`)**:

```json
{
  "detail": "An account with this email already exists."
}
```

### State Management Lifecycle (`authSlice.js`)

| Stage | Redux `state.auth` Snapshot | Side Effects |
| :--- | :--- | :--- |
| **`registerOrg.pending`** | `status: "loading"`, `error: null` | Button disabled (`"Creating workspace..."`) |
| **`registerOrg.fulfilled`** | `status: "authenticated"`, `user` (`role: "admin"`), `organization`, `accessToken` | Saves session to `localStorage`, sets Bearer token, navigates to `/dashboard` |
| **`registerOrg.rejected`** | `status: "failed"`, `error: "An account with this email already exists."` | Displays error banner above form |

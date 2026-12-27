# 06 — Available Backend APIs (Not Yet Wired in React UI)

These **4 endpoints** are fully implemented, tenant-isolated, and testable in FastAPI Swagger UI (`http://localhost:8000/docs`), even though the React frontend currently uses alternative routes or doesn't expose UI controls for them yet.

---

## Summary Table

| # | Method & Path | Role Required | Server File | Why Not Called by Client Yet |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `PATCH /api/v1/auth/members/{member_id}/role` | `admin` | [`routes_auth.py`](../../server/app/api/routes_auth.py#L309-L342) | `DashboardPage.jsx` currently lists & creates members, without an inline role-change dropdown. |
| 2 | `GET /api/v1/tasks` | Any authenticated | [`routes_tasks.py`](../../server/app/api/routes_tasks.py#L10-L23) | Client polls individual tasks via `GET /tasks/{task_id}` (`useTaskPolling.js`). |
| 3 | `GET /api/v1/findings` | Any authenticated | [`routes_findings.py`](../../server/app/api/routes_findings.py#L98-L111) | Client loads findings per document (`GET /documents/{id}/findings`). |
| 4 | `GET /api/v1/conversations/{conversation_id}` | Any authenticated | [`routes_qa.py`](../../server/app/api/routes_qa.py#L339-L358) | Client already receives full `messages` inside `GET /conversations`. |

---

## 1. Update Member Role — `PATCH /api/v1/auth/members/{member_id}/role`

- **Server References**: [`routes_auth.py`](../../server/app/api/routes_auth.py#L309-L342), [`auth.py`](../../server/app/schemas/auth.py#L57-L67) (`UpdateMemberRoleRequest`, `UserOut`).
- **Database Collections**: Updates `users.role` + `updatedAt`; inserts `auth.member_role_updated` into `auditLogs`.
- **Safety Guard**: Prevents admins from demoting themselves (`400 Bad Request`).

### Request Example

```rust
PATCH /api/v1/auth/members/67a1f0b2c3d4e5f607080922/role HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
Content-Type: application/json
```

```json
{
  "role": "member"
}
```

### Response Example (`200 OK` `UserOut`)

```json
{
  "id": "67a1f0b2c3d4e5f607080922",
  "name": "Priya Nair",
  "email": "priya@acme.ai",
  "role": "member",
  "organization_id": "67a1f0b2c3d4e5f607080901"
}
```

**Error (`400 Bad Request` on self-demotion)**:

```json
{
  "detail": "Admins cannot demote themselves."
}
```

---

## 2. List Organization Background Tasks — `GET /api/v1/tasks`

- **Server References**: [`routes_tasks.py`](../../server/app/api/routes_tasks.py#L10-L23), [`task_service.py`](../../server/app/services/task_service.py#L7-L20), [`document.py`](../../server/app/schemas/document.py#L24-L34).
- **Query Params**: `limit` (`1..50`, default `25`).

### Request & Response (`200 OK` `list[TaskStatusOut]`)

```rust
GET /api/v1/tasks?limit=10 HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

```json
[
  {
    "id": "67a1f100c3d4e5f607080951",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "document_id": "67a1f100c3d4e5f607080950",
    "task_type": "ingest",
    "status": "completed",
    "progress": 100,
    "error_message": null,
    "latency_ms": 2140,
    "created_at": "2026-12-15T10:15:30.150000Z",
    "updated_at": "2026-12-15T10:15:32.290000Z"
  }
]
```

---

## 3. List All Organization Findings — `GET /api/v1/findings`

- **Server References**: [`routes_findings.py`](../../server/app/api/routes_findings.py#L98-L111), [`finding_service.py`](../../server/app/services/finding_service.py#L7-L26), [`extraction.py`](../../server/app/schemas/extraction.py#L25-L41).
- **Query Params**: Optional `review_status` (`pending`/`approved`/`edited`/`rejected`), `risk_level` (`low`/`medium`/`high`), `limit` (`1..100`, default `50`).

### Request & Response (`200 OK` `list[FindingOut]`)

```rust
GET /api/v1/findings?risk_level=high&review_status=pending HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

```json
[
  {
    "id": "67a1f300c3d4e5f607080995",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "document_id": "67a1f180c3d4e5f607080970",
    "field_key": "liability_cap",
    "extracted_value": "24 months fees",
    "risk_level": "high",
    "confidence": 0.94,
    "evidence_quote": "Aggregate liability shall not exceed fees paid in the preceding 24 months.",
    "page_number": 2,
    "chunk_id": "67a1f190c3d4e5f607080975",
    "review_status": "pending",
    "reviewed_by": null,
    "review_notes": null,
    "reviewed_at": null,
    "created_at": "2026-12-15T11:02:10.000000Z",
    "updated_at": "2026-12-15T11:02:10.000000Z"
  }
]
```

---

## 4. Get Single Saved Conversation — `GET /api/v1/conversations/{conversation_id}`

- **Server References**: [`routes_qa.py`](../../server/app/api/routes_qa.py#L339-L358), [`qa.py`](../../server/app/schemas/qa.py#L49-L57) (`ConversationOut`).
- **Scoping**: Must match `_id`, `current_user["organizationId"]`, and `current_user["id"]` (`404` otherwise).

### Request & Response (`200 OK` `ConversationOut`)

```rust
GET /api/v1/conversations/67a1f400c3d4e5f6070809a1 HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

```json
{
  "id": "67a1f400c3d4e5f6070809a1",
  "organization_id": "67a1f0b2c3d4e5f607080901",
  "user_id": "67a1f0b2c3d4e5f607080910",
  "document_ids": ["67a1f100c3d4e5f607080950"],
  "title": "What is the termination notice period?",
  "messages": [
    {
      "role": "user",
      "content": "What is the termination notice period?",
      "citations": [],
      "retrieval_trace": null,
      "created_at": "2026-12-15T10:20:05.000000Z"
    }
  ],
  "created_at": "2026-12-15T10:20:05.000000Z",
  "updated_at": "2026-12-15T10:20:05.000000Z"
}
```

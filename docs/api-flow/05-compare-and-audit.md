# 05 — Compare Clauses (`/compare`), Audit Logs (`/audit-logs`) & 404 (`/*`)

---

## Pages Covered

| Route | React Page | APIs Called | Role Guard | State Managed In |
| :--- | :--- | :--- | :--- | :--- |
| `/compare` | [`CompareVersionsPage.jsx`](../../client/src/pages/CompareVersionsPage.jsx) | `GET /api/v1/documents`, `GET /api/v1/documents/compare` | Authenticated user | Redux `documents.items` + local `comparison`, `loading`, `error` |
| `/audit-logs` | [`AuditLogsPage.jsx`](../../client/src/pages/AuditLogsPage.jsx) | `GET /api/v1/audit-logs` | `admin`, `reviewer` (`ProtectedRoute`) | Local `logs`, `loading` |
| `/*` | [`NotFoundPage.jsx`](../../client/src/pages/NotFoundPage.jsx) | None (uses `AppShell` only) | Authenticated user (or redirects `/login`) | None |

---

## Page 6: Compare Clauses & Versions (`/compare`)

### 1. Load Document List (if Redux cache empty) — `GET /api/v1/documents`

- **When Called**: On mount in [`CompareVersionsPage.jsx`](../../client/src/pages/CompareVersionsPage.jsx#L26-L30) if `state.documents.items.length === 0`.
- **Purpose**: Populates the **Base Document (v1)** and **Target Document (v2)** Radix `<Select>` dropdowns.
- **Full Spec**: See [`03-documents.md`](./03-documents.md#1-list-organization-documents--get-apiv1documents).

---

### 2. Compare Document Findings — `GET /api/v1/documents/compare`

- **When Called**: Submitting the **Compare** form (`handleCompare`).
- **File References**:
  - Client Page: [`CompareVersionsPage.jsx`](../../client/src/pages/CompareVersionsPage.jsx#L38-L55) (`apiClient.get('/documents/compare', { params })`)
  - Server Route & Helper: [`routes_documents.py`](../../server/app/api/routes_documents.py#L276-L342), [`deps.py`](../../server/app/api/deps.py#L88-L106) (`find_tenant_record_or_404`)
  - Response Schemas: [`document.py`](../../server/app/schemas/document.py#L82-L97) (`FindingDiffItemOut`, `DocumentCompareOut`)
- **Database Collections**: `documents` (read both IDs scoped by `organizationId`), `findings` (read up to `100` findings per document).

#### End-to-End Flow

```rust
User picks Base (v1) & Target (v2) and clicks "Compare" [CompareVersionsPage.jsx]
   -> apiClient.get('/documents/compare', { params: { base_id, target_id } })
   -> FastAPI verifies both documents belong to current_user["organizationId"] (404 if not)
   -> Loads findings for both documents and builds base_map / target_map keyed by fieldKey
   -> Computes diff per key: removed | added | changed | unchanged
   -> Returns 200 DocumentCompareOut { base_document, target_document, summary_counts, diffs }
   -> Client stores result in local `comparison` state -> renders summary badges & diff table
```

#### What Client Sends

```rust
GET /api/v1/documents/compare?base_id=67a1f100c3d4e5f607080950&target_id=67a1f180c3d4e5f607080970 HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### What Server Returns

**Success (`200 OK` `DocumentCompareOut`)**:

```json
{
  "base_document": {
    "id": "67a1f100c3d4e5f607080950",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "uploaded_by": "67a1f0b2c3d4e5f607080910",
    "filename": "acme_msa_v1.pdf",
    "mime_type": "application/pdf",
    "size_bytes": 184320,
    "storage_key": "orgs/67a1f0b2.../v1/acme_msa_v1.pdf",
    "doc_type": "contract",
    "version": 1,
    "parent_doc_id": null,
    "page_count": 3,
    "summary": "MSA v1 summary...",
    "status": "ready",
    "created_at": "2026-12-15T10:15:30.120000Z",
    "updated_at": "2026-12-15T10:18:10.000000Z"
  },
  "target_document": {
    "id": "67a1f180c3d4e5f607080970",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "uploaded_by": "67a1f0b2c3d4e5f607080910",
    "filename": "acme_msa_v2.pdf",
    "mime_type": "application/pdf",
    "size_bytes": 191004,
    "storage_key": "orgs/67a1f0b2.../v2/acme_msa_v2.pdf",
    "doc_type": "contract",
    "version": 2,
    "parent_doc_id": "67a1f100c3d4e5f607080950",
    "page_count": 3,
    "summary": "MSA v2 summary...",
    "status": "ready",
    "created_at": "2026-12-15T11:00:00.000000Z",
    "updated_at": "2026-12-15T11:02:10.000000Z"
  },
  "summary_counts": {
    "changed": 1,
    "added": 1,
    "removed": 0,
    "unchanged": 1
  },
  "diffs": [
    {
      "field_key": "governing_law",
      "change_type": "unchanged",
      "base_value": "State of Delaware",
      "target_value": "State of Delaware",
      "base_risk": "low",
      "target_risk": "low",
      "base_page": 3,
      "target_page": 3
    },
    {
      "field_key": "liability_cap",
      "change_type": "changed",
      "base_value": "12 months fees",
      "target_value": "24 months fees",
      "base_risk": "medium",
      "target_risk": "high",
      "base_page": 2,
      "target_page": 2
    },
    {
      "field_key": "tenant_isolation",
      "change_type": "added",
      "base_value": null,
      "target_value": "Dedicated tenant namespace required",
      "base_risk": null,
      "target_risk": "medium",
      "base_page": null,
      "target_page": 3
    }
  ]
}
```

**Error (`404 Not Found` — invalid ID or document belongs to another org)**:

```json
{
  "detail": "Target document not found."
}
```

#### State Update (`CompareVersionsPage` Local `useState`)

| Stage | Local State Changes |
| :--- | :--- |
| **Submit** | `setLoading(true)`, `setError('')` |
| **Success (`200`)** | `setComparison(res.data)`, `setLoading(false)` |
| **Error** | `setError(err.response?.data?.detail || "Failed to compare documents.")`, `setComparison(null)`, `setLoading(false)` |

---

## Page 7: Audit Logs Page (`/audit-logs`)

### 3. List Organization Audit Logs — `GET /api/v1/audit-logs`

- **When Called**: On mount in [`AuditLogsPage.jsx`](../../client/src/pages/AuditLogsPage.jsx#L10-L26) (`apiClient.get('/audit-logs')`).
- **Role / Route Protection**:
  - Frontend [`App.jsx`](../../client/src/App.jsx#L61-L63) wraps `/audit-logs` with `<ProtectedRoute allowedRoles={[ROLES.ADMIN, ROLES.REVIEWER]} />`.
  - Backend [`routes_audit.py`](../../server/app/api/routes_audit.py#L9-L36) enforces `require_roles(Role.ADMIN, Role.REVIEWER)`.
- **File References**: [`AuditLogsPage.jsx`](../../client/src/pages/AuditLogsPage.jsx), [`routes_audit.py`](../../server/app/api/routes_audit.py), [`auth.py`](../../server/app/schemas/auth.py#L89-L96) (`AuditLogOut`), [`audit_service.py`](../../server/app/services/audit_service.py).
- **Database Collection**: `auditLogs` (filtered by `organizationId`, optional `action`, sorted by `timestamp` desc, default `limit=50`, max `100`).

#### What Client Sends

```rust
GET /api/v1/audit-logs HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

*(Server also supports optional `?action=document.uploaded&limit=50` query params.)*

#### What Server Returns

**Success (`200 OK` `list[AuditLogOut]`)**:

```json
[
  {
    "id": "67a1f350c3d4e5f6070809b2",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "actor_id": "67a1f0b2c3d4e5f607080922",
    "action": "finding.reviewed",
    "resource_type": "finding",
    "resource_id": "67a1f300c3d4e5f607080991",
    "metadata": {
      "documentId": "67a1f100c3d4e5f607080950",
      "fieldKey": "termination_notice",
      "previousStatus": "pending",
      "newStatus": "edited"
    },
    "timestamp": "2026-12-15T10:30:12.000000Z"
  },
  {
    "id": "67a1f210c3d4e5f6070809b1",
    "organization_id": "67a1f0b2c3d4e5f607080901",
    "actor_id": "67a1f0b2c3d4e5f607080910",
    "action": "document.uploaded",
    "resource_type": "document",
    "resource_id": "67a1f100c3d4e5f607080950",
    "metadata": {
      "filename": "acme_master_services_agreement.pdf",
      "sizeBytes": 184320,
      "version": 1,
      "storageMode": "r2"
    },
    "timestamp": "2026-12-15T10:15:30.180000Z"
  }
]
```

**Error (`403 Forbidden` if `member` calls the endpoint directly)**:

```json
{
  "detail": "Insufficient role permissions for this action."
}
```

#### State Update (`AuditLogsPage` Local `useState`)

- Success: `setLogs(res.data || [])`, `setLoading(false)`
- Error: `setLogs([])`, `setLoading(false)`

---

## Page 8: Not Found (`/*` — `NotFoundPage.jsx`)

- **API Calls**: None (only global `AppShell` / `WarmupBanner` checks apply if not already completed).
- **Navigation Actions**: `<Link to="/dashboard">` and `<Link to="/documents">`.

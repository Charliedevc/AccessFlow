# AccessFlow

**Enterprise identity-lifecycle and access-governance automation platform.**

[![AccessFlow CI](https://github.com/Charliedevc/accessflow/actions/workflows/ci.yml/badge.svg)](https://github.com/Charliedevc/accessflow/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-0.128-009688)
![React](https://img.shields.io/badge/React-19-61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1)
![License](https://img.shields.io/badge/license-MIT-green)

AccessFlow simulates how an enterprise IT or identity team controls employee access across the full identity lifecycle. It combines joiner/mover/leaver automation, RBAC, manager approvals, temporary access, quarterly certifications, segregation-of-duties controls, mock SaaS integrations, and a tamper-evident audit trail.

> Portfolio project: all identities, tickets, integrations, and access changes are simulated. Do not use this application to manage real production access.

![AccessFlow dashboard](docs/dashboard.png)

## Why this project exists

AccessFlow demonstrates practical ownership of the workflows behind enterprise SaaS administration and identity governance:

- translating access policy into API-enforced controls
- automating joiner, mover, and leaver changes
- controlling privileged and temporary access
- integrating approvals, ticketing, and provisioning
- detecting conflicting roles before fulfillment
- producing reviewable, traceable audit evidence
- testing security-sensitive workflow behavior in CI

## Capabilities

| Capability | Implementation |
|---|---|
| Employee onboarding | Creates the identity, provisions a mock Entra account, activates lifecycle state, and records an audit event |
| Employee movement | Updates department/title/manager and automatically removes privileged access for revalidation |
| Employee offboarding | Revokes active assignments, disables the mock identity-provider account, and terminates the identity |
| Role-based access control | Roles contain permissions, risk levels, and privileged-access classification |
| Manager approval | Only the employee's manager or an administrator can decide a pending request |
| Least privilege | Peer-based recommendation endpoint identifies common missing access and uncommon roles requiring re-justification |
| Temporary access | Expiration is mandatory for temporary requests; expired assignments can be revoked automatically |
| Quarterly reviews | Snapshot-based access certification with retain/revoke decisions and automatic review completion |
| Conflicting-role detection | Segregation-of-duties rules block fulfillment when prohibited role combinations are detected |
| Audit history | SHA-256 hash-linked event chain with an integrity-verification endpoint |
| REST API | Versioned FastAPI endpoints with interactive OpenAPI documentation |
| Mock Entra / Okta | Simulated account provisioning, group assignment, group removal, and account disabling |
| Mock ServiceNow | Every access request receives a traceable simulated RITM number |
| Admin dashboard | React interface for risk metrics, people, approvals, reviews, and audit history |
| Automated testing | Pytest workflow tests plus frontend build and backend linting in GitHub Actions |

## Architecture

```mermaid
flowchart LR
    Dashboard[React admin dashboard] --> API[FastAPI REST API]
    API --> PostgreSQL[(PostgreSQL)]
    API --> Entra[Mock Entra ID / Okta]
    API --> ServiceNow[Mock ServiceNow]
    API --> Audit[Hash-linked audit events]
```

Detailed diagrams and workflow notes are in [`docs/architecture.md`](docs/architecture.md).

## Quick start with Docker

Requirements: Docker and Docker Compose.

```bash
git clone https://github.com/Charliedevc/accessflow.git
cd accessflow
docker compose up --build
```

Open:

- Dashboard: `http://localhost:3000`
- API documentation: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

The compose stack starts PostgreSQL, seeds fictional demo data, launches the API, and serves the React dashboard.

## Local development

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The local fallback database is SQLite unless `DATABASE_URL` is set.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Set `VITE_API_URL` when the API is not running at `http://localhost:8000/api/v1`.

## Simulated authorization

The demo uses request headers so workflow behavior can be tested without requiring a real identity provider:

```text
X-Actor: iam.admin@accessflow.dev
X-Actor-Role: admin
```

Supported actor roles are `admin`, `manager`, `auditor`, and `requester`. Production use would replace this with OIDC, signed tokens, and policy-backed claims.

## Example workflow

Create an access request:

```bash
curl -X POST http://localhost:8000/api/v1/access/requests \
  -H "Content-Type: application/json" \
  -H "X-Actor: jordan.ellis@accessflow.dev" \
  -H "X-Actor-Role: requester" \
  -d '{
    "employee_id": 4,
    "role_id": 3,
    "business_justification": "Temporary production support for the approved release rotation.",
    "temporary": true,
    "requested_expiration": "2026-08-15T17:00:00Z"
  }'
```

Approve and provision it as the employee's manager:

```bash
curl -X POST http://localhost:8000/api/v1/access/requests/2/decision \
  -H "Content-Type: application/json" \
  -H "X-Actor: avery.manager@accessflow.dev" \
  -H "X-Actor-Role: manager" \
  -d '{
    "approved": true,
    "comment": "Approved for the release support window."
  }'
```

The approval flow evaluates duplicate access and segregation-of-duties controls before it creates the assignment and mock Entra event.

## Key API routes

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/api/v1/employees` | Create an employee identity |
| `POST` | `/api/v1/employees/{id}/join` | Execute onboarding |
| `POST` | `/api/v1/employees/{id}/move` | Execute a mover workflow |
| `POST` | `/api/v1/employees/{id}/leave` | Execute offboarding |
| `POST` | `/api/v1/access/requests` | Request access |
| `POST` | `/api/v1/access/requests/{id}/decision` | Approve or deny access |
| `POST` | `/api/v1/access/assignments/{id}/revoke` | Manually revoke access |
| `GET` | `/api/v1/governance/conflicts` | Report segregation-of-duties findings |
| `GET` | `/api/v1/governance/recommendations/{employee_id}` | Generate least-privilege recommendations |
| `POST` | `/api/v1/governance/expire-access` | Revoke expired temporary access |
| `POST` | `/api/v1/reviews` | Launch a quarterly access review |
| `POST` | `/api/v1/reviews/{review_id}/items/{item_id}/decision` | Retain or revoke reviewed access |
| `GET` | `/api/v1/audit/events` | Read access audit history |
| `GET` | `/api/v1/audit/verify` | Verify the audit hash chain |
| `GET` | `/api/v1/integrations/events` | Inspect mock SaaS integration operations |

## Tests

```bash
make test
make lint
make frontend-build
```

The test suite covers:

- seeded dashboard and governance metrics
- joiner workflow
- manager approval and mock fulfillment
- temporary-access expiration validation
- segregation-of-duties blocking
- leaver revocation
- quarterly review revocation
- audit-chain integrity

## Repository structure

```text
accessflow/
├── backend/
│   ├── app/
│   │   ├── routers/          # Versioned REST endpoints
│   │   ├── services/         # Lifecycle, governance, and integrations
│   │   ├── audit.py          # Hash-linked audit events
│   │   ├── models.py         # SQLAlchemy domain model
│   │   ├── schemas.py        # Pydantic request/response contracts
│   │   └── seed.py           # Fictional demo environment
│   └── tests/                # Workflow and control tests
├── frontend/
│   └── src/                  # React administration dashboard
├── docs/                     # Architecture and screenshots
├── .github/workflows/ci.yml  # Automated test, lint, and build checks
└── docker-compose.yml        # PostgreSQL + API + dashboard
```

## Security and design notes

- The UI never directly changes database records; all changes go through workflow endpoints.
- Access fulfillment fails closed when a prohibited role combination is detected.
- Temporary access cannot be submitted without an expiration.
- Mover workflows revoke privileged access so it can be re-approved for the new role.
- Leaver workflows revoke every active assignment and disable the simulated account.
- Audit events include the prior event hash, making unauthorized history edits detectable.
- Mock integration events preserve request/response evidence for troubleshooting and review.

See [`SECURITY.md`](SECURITY.md) for demo limitations and a production-hardening checklist.

## Roadmap

- OIDC login and JWT authorization
- Alembic migrations
- policy-as-code using OPA or Cedar
- SCIM provisioning adapter
- background expiration scheduler
- webhook-based ServiceNow and Entra connectors
- CSV evidence export for access reviews
- OpenTelemetry metrics and traces

## License

MIT

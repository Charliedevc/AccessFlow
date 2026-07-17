# AccessFlow architecture

## System context

```mermaid
flowchart LR
    Admin[IT / IAM administrator]
    Manager[People manager]
    Auditor[Security / compliance reviewer]
    UI[React administration dashboard]
    API[FastAPI workflow API]
    DB[(PostgreSQL)]
    Entra[Mock Microsoft Entra ID]
    SN[Mock ServiceNow]

    Admin --> UI
    Manager --> UI
    Auditor --> UI
    UI --> API
    API --> DB
    API --> Entra
    API --> SN
```

## Core domains

- **Identity lifecycle:** employee joiner, mover, and leaver state changes.
- **Access request:** business justification, manager approval, fulfillment, and denial.
- **Authorization:** roles, permissions, assignments, privileged-role classification, and simulated actor policies.
- **Governance:** time-bound access, least-privilege recommendations, segregation-of-duties rules, and quarterly certifications.
- **Audit:** append-only event records linked through SHA-256 hashes.
- **Integrations:** mock outbound operations representing Entra/Okta provisioning and ServiceNow request items.

## Workflow: access request

```mermaid
sequenceDiagram
    participant R as Requester
    participant API as AccessFlow API
    participant DB as PostgreSQL
    participant M as Manager
    participant SN as Mock ServiceNow
    participant IDP as Mock Entra ID

    R->>API: Submit role request + justification
    API->>DB: Validate identity and duplicate access
    API->>SN: Create request item
    SN-->>API: RITM number
    API->>DB: Store pending request + audit event
    M->>API: Approve request
    API->>DB: Evaluate conflicting-role rules
    alt Conflict detected
        API-->>M: 409 with control finding
    else Policy passes
        API->>IDP: Assign group/role
        IDP-->>API: External assignment ID
        API->>DB: Fulfill request + assignment + audit event
        API-->>M: Fulfilled request
    end
```

## Audit integrity

Each audit record stores the previous record's hash. The new hash is calculated from:

```text
previous_hash | actor | action | entity_type | entity_id | details | correlation_id
```

`GET /api/v1/audit/verify` recalculates the complete chain and reports the first broken event. This does not replace a production immutable logging platform, but it demonstrates traceability and tamper detection.

## Production-hardening path

1. Replace actor headers with OIDC and JWT validation.
2. Add Alembic database migrations and managed secrets.
3. Move audit events to an append-only log or SIEM destination.
4. Add idempotency keys, retry queues, and dead-letter handling for integrations.
5. Replace peer-count recommendations with an explainable entitlement model using HR attributes and policy-as-code.
6. Add tenant isolation, rate limiting, metrics, tracing, and formal threat modeling.

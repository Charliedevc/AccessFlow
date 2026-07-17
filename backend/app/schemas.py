from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models import EmployeeStatus, RequestStatus, ReviewDecision, ReviewStatus


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PermissionOut(ORMModel):
    id: int
    code: str
    description: str


class RoleOut(ORMModel):
    id: int
    name: str
    description: str
    risk_level: str
    privileged: bool
    permissions: list[PermissionOut] = []


class EmployeeCreate(BaseModel):
    employee_number: str = Field(min_length=2, max_length=30)
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    department: str
    job_title: str
    manager_id: int | None = None
    start_date: datetime | None = None


class EmployeeUpdate(BaseModel):
    department: str | None = None
    job_title: str | None = None
    manager_id: int | None = None
    status: EmployeeStatus | None = None


class EmployeeOut(ORMModel):
    id: int
    employee_number: str
    full_name: str
    email: EmailStr
    department: str
    job_title: str
    manager_id: int | None
    status: EmployeeStatus
    start_date: datetime | None
    end_date: datetime | None
    created_at: datetime


class LifecycleMove(BaseModel):
    department: str | None = None
    job_title: str | None = None
    manager_id: int | None = None
    revoke_non_baseline_access: bool = True


class LifecycleLeave(BaseModel):
    effective_at: datetime | None = None
    reason: str = "Employment ended"


class AccessRequestCreate(BaseModel):
    employee_id: int
    role_id: int
    business_justification: str = Field(min_length=10)
    temporary: bool = False
    requested_expiration: datetime | None = None

    @model_validator(mode="after")
    def validate_temporary_access(self):
        if self.temporary and not self.requested_expiration:
            raise ValueError("Temporary access requires requested_expiration")
        if not self.temporary and self.requested_expiration:
            raise ValueError("Permanent access cannot include requested_expiration")
        return self


class AccessDecision(BaseModel):
    approved: bool
    comment: str = Field(min_length=3)


class AccessRequestOut(ORMModel):
    id: int
    employee_id: int
    role_id: int
    requested_by: str
    business_justification: str
    temporary: bool
    requested_expiration: datetime | None
    status: RequestStatus
    manager_decision_by: str | None
    manager_decision_at: datetime | None
    decision_comment: str | None
    service_now_ticket: str | None
    created_at: datetime
    employee: EmployeeOut
    role: RoleOut


class AssignmentOut(ORMModel):
    id: int
    employee_id: int
    role_id: int
    source_request_id: int | None
    granted_by: str
    granted_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None
    revoked_by: str | None
    revoke_reason: str | None
    external_account_id: str | None
    employee: EmployeeOut
    role: RoleOut


class RevokeAssignment(BaseModel):
    reason: str = Field(min_length=3)


class ConflictOut(BaseModel):
    employee_id: int
    employee_name: str
    role_a: str
    role_b: str
    severity: str
    reason: str


class RecommendationOut(BaseModel):
    employee_id: int
    recommended_roles: list[dict[str, Any]]
    removable_roles: list[dict[str, Any]]
    explanation: str


class ReviewCreate(BaseModel):
    name: str
    quarter: str = Field(pattern=r"^20\d{2}-Q[1-4]$")
    owner: str
    due_at: datetime


class ReviewItemDecision(BaseModel):
    decision: ReviewDecision
    rationale: str = Field(min_length=3)


class ReviewItemOut(ORMModel):
    id: int
    review_id: int
    assignment_id: int
    reviewer: str
    decision: ReviewDecision
    rationale: str | None
    decided_at: datetime | None
    assignment: AssignmentOut


class ReviewOut(ORMModel):
    id: int
    name: str
    quarter: str
    owner: str
    status: ReviewStatus
    due_at: datetime
    created_at: datetime
    completed_at: datetime | None
    items: list[ReviewItemOut] = []


class AuditOut(ORMModel):
    id: int
    occurred_at: datetime
    actor: str
    action: str
    entity_type: str
    entity_id: str
    details_json: str
    correlation_id: str | None
    previous_hash: str | None
    event_hash: str


class DashboardSummary(BaseModel):
    active_employees: int
    pending_requests: int
    privileged_assignments: int
    expiring_within_30_days: int
    open_reviews: int
    sod_conflicts: int
    recent_events: list[AuditOut]

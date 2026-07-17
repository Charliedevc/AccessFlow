from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import Actor, get_actor
from app.models import (
    AccessAssignment,
    AccessRequest,
    AccessReview,
    AuditEvent,
    Employee,
    EmployeeStatus,
    RequestStatus,
    ReviewStatus,
    Role,
)
from app.policies import require
from app.schemas import DashboardSummary
from app.services.governance import all_conflicts, expiring_within

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "employee:read")
    now = datetime.now(timezone.utc)
    active_employees = db.scalar(select(func.count()).select_from(Employee).where(Employee.status == EmployeeStatus.active)) or 0
    pending_requests = db.scalar(select(func.count()).select_from(AccessRequest).where(AccessRequest.status == RequestStatus.pending)) or 0
    privileged_assignments = db.scalar(
        select(func.count())
        .select_from(AccessAssignment)
        .join(Role)
        .where(
            Role.privileged.is_(True),
            AccessAssignment.revoked_at.is_(None),
            or_(AccessAssignment.expires_at.is_(None), AccessAssignment.expires_at > now),
        )
    ) or 0
    open_reviews = db.scalar(select(func.count()).select_from(AccessReview).where(AccessReview.status == ReviewStatus.open)) or 0
    recent_events = db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(8)).all()
    return DashboardSummary(
        active_employees=active_employees,
        pending_requests=pending_requests,
        privileged_assignments=privileged_assignments,
        expiring_within_30_days=len(expiring_within(db, 30)),
        open_reviews=open_reviews,
        sod_conflicts=len(all_conflicts(db)),
        recent_events=recent_events,
    )

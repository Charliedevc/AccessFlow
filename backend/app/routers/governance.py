from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.audit import record_event
from app.database import get_db
from app.dependencies import Actor, get_actor
from app.models import AccessAssignment, Role
from app.policies import require
from app.schemas import AssignmentOut, ConflictOut, RecommendationOut
from app.services.governance import all_conflicts, expiring_within, least_privilege_recommendation
from app.services.integrations import MockEntraClient

router = APIRouter(prefix="/governance", tags=["governance"])
entra = MockEntraClient()


@router.get("/conflicts", response_model=list[ConflictOut])
def conflicts(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "audit:read")
    return all_conflicts(db)


@router.get("/recommendations/{employee_id}", response_model=RecommendationOut)
def recommendations(employee_id: int, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "employee:read")
    try:
        return least_privilege_recommendation(db, employee_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/expiring", response_model=list[AssignmentOut])
def expiring(days: int = 30, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "request:read")
    if not 1 <= days <= 365:
        raise HTTPException(status_code=422, detail="days must be between 1 and 365")
    return expiring_within(db, days)


@router.post("/expire-access", response_model=list[AssignmentOut])
def expire_access(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "*")
    now = datetime.now(timezone.utc)
    assignments = db.scalars(
        select(AccessAssignment)
        .where(
            AccessAssignment.revoked_at.is_(None),
            AccessAssignment.expires_at.is_not(None),
            AccessAssignment.expires_at <= now,
        )
        .options(
            selectinload(AccessAssignment.employee),
            selectinload(AccessAssignment.role).selectinload(Role.permissions),
        )
    ).all()
    for assignment in assignments:
        assignment.revoked_at = now
        assignment.revoked_by = actor.identity
        assignment.revoke_reason = "Temporary access expired automatically"
        entra.revoke_role(db, assignment.employee, assignment.role)
        record_event(
            db,
            actor=actor.identity,
            action="access.expired",
            entity_type="access_assignment",
            entity_id=assignment.id,
            details={"expires_at": assignment.expires_at},
        )
    db.commit()
    return assignments

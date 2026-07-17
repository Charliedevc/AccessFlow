from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.audit import record_event
from app.database import get_db
from app.dependencies import Actor, get_actor
from app.models import AccessAssignment, AccessRequest, Employee, RequestStatus, Role
from app.policies import require
from app.schemas import AccessDecision, AccessRequestCreate, AccessRequestOut, AssignmentOut, RevokeAssignment, RoleOut
from app.services.governance import employee_conflicts
from app.services.integrations import MockEntraClient, MockServiceNowClient

router = APIRouter(prefix="/access", tags=["access"])
entra = MockEntraClient()
servicenow = MockServiceNowClient()


def request_query():
    return select(AccessRequest).options(
        selectinload(AccessRequest.employee),
        selectinload(AccessRequest.role).selectinload(Role.permissions),
    )


def assignment_query():
    return select(AccessAssignment).options(
        selectinload(AccessAssignment.employee),
        selectinload(AccessAssignment.role).selectinload(Role.permissions),
    )


@router.get("/roles", response_model=list[RoleOut])
def list_roles(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "employee:read")
    return db.scalars(select(Role).options(selectinload(Role.permissions)).order_by(Role.name)).all()


@router.get("/requests", response_model=list[AccessRequestOut])
def list_requests(
    request_status: RequestStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_actor),
):
    require(actor, "request:read")
    query = request_query().order_by(AccessRequest.created_at.desc())
    if request_status:
        query = query.where(AccessRequest.status == request_status)
    return db.scalars(query).all()


@router.post("/requests", response_model=AccessRequestOut, status_code=status.HTTP_201_CREATED)
def create_request(payload: AccessRequestCreate, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "request:create")
    employee = db.get(Employee, payload.employee_id)
    role = db.get(Role, payload.role_id)
    if not employee or not role:
        raise HTTPException(status_code=404, detail="Employee or role not found")
    if employee.status.value != "active":
        raise HTTPException(status_code=409, detail="Access can only be requested for active employees")
    duplicate = db.scalar(
        select(AccessAssignment).where(
            AccessAssignment.employee_id == employee.id,
            AccessAssignment.role_id == role.id,
            AccessAssignment.revoked_at.is_(None),
            or_(AccessAssignment.expires_at.is_(None), AccessAssignment.expires_at > datetime.now(timezone.utc)),
        )
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="Employee already has this active role")
    request = AccessRequest(requested_by=actor.identity, **payload.model_dump())
    db.add(request)
    db.flush()
    request.service_now_ticket = servicenow.create_access_ticket(
        db, request_id=request.id, summary=f"AccessFlow request for {employee.full_name}: {role.name}"
    )
    record_event(
        db,
        actor=actor.identity,
        action="access.requested",
        entity_type="access_request",
        entity_id=request.id,
        details={"employee_id": employee.id, "role": role.name, "ticket": request.service_now_ticket},
    )
    db.commit()
    return db.scalar(request_query().where(AccessRequest.id == request.id))


@router.post("/requests/{request_id}/decision", response_model=AccessRequestOut)
def decide_request(request_id: int, payload: AccessDecision, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "request:approve")
    request = db.scalar(request_query().where(AccessRequest.id == request_id))
    if not request:
        raise HTTPException(status_code=404, detail="Access request not found")
    if request.status != RequestStatus.pending:
        raise HTTPException(status_code=409, detail="Only pending requests can be decided")
    if actor.role != "admin":
        manager = db.get(Employee, request.employee.manager_id) if request.employee.manager_id else None
        if not manager or manager.email.lower() != actor.identity.lower():
            raise HTTPException(status_code=403, detail="Only the employee's manager or an admin may decide this request")

    request.manager_decision_by = actor.identity
    request.manager_decision_at = datetime.now(timezone.utc)
    request.decision_comment = payload.comment
    if not payload.approved:
        request.status = RequestStatus.denied
        record_event(db, actor=actor.identity, action="access.denied", entity_type="access_request", entity_id=request.id, details={"comment": payload.comment})
        db.commit()
        return db.scalar(request_query().where(AccessRequest.id == request.id))

    request.status = RequestStatus.approved
    assignment = AccessAssignment(
        employee_id=request.employee_id,
        role_id=request.role_id,
        source_request_id=request.id,
        granted_by=actor.identity,
        expires_at=request.requested_expiration,
    )
    db.add(assignment)
    db.flush()

    conflicts = employee_conflicts(db, request.employee_id)
    if conflicts:
        db.rollback()
        raise HTTPException(status_code=409, detail={"message": "Segregation-of-duties conflict detected", "conflicts": conflicts})

    assignment.external_account_id = entra.assign_role(db, request.employee, request.role)
    request.status = RequestStatus.fulfilled
    record_event(
        db,
        actor=actor.identity,
        action="access.fulfilled",
        entity_type="access_assignment",
        entity_id=assignment.id,
        details={"request_id": request.id, "employee": request.employee.email, "role": request.role.name, "expires_at": assignment.expires_at},
    )
    db.commit()
    return db.scalar(request_query().where(AccessRequest.id == request.id))


@router.get("/assignments", response_model=list[AssignmentOut])
def list_assignments(active_only: bool = True, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "request:read")
    query = assignment_query().order_by(AccessAssignment.granted_at.desc())
    if active_only:
        query = query.where(
            AccessAssignment.revoked_at.is_(None),
            or_(AccessAssignment.expires_at.is_(None), AccessAssignment.expires_at > datetime.now(timezone.utc)),
        )
    return db.scalars(query).all()


@router.post("/assignments/{assignment_id}/revoke", response_model=AssignmentOut)
def revoke_assignment(assignment_id: int, payload: RevokeAssignment, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "*")
    assignment = db.scalar(assignment_query().where(AccessAssignment.id == assignment_id))
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    if assignment.revoked_at:
        raise HTTPException(status_code=409, detail="Assignment is already revoked")
    assignment.revoked_at = datetime.now(timezone.utc)
    assignment.revoked_by = actor.identity
    assignment.revoke_reason = payload.reason
    entra.revoke_role(db, assignment.employee, assignment.role)
    record_event(db, actor=actor.identity, action="access.revoked", entity_type="access_assignment", entity_id=assignment.id, details={"reason": payload.reason})
    db.commit()
    return db.scalar(assignment_query().where(AccessAssignment.id == assignment.id))

from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.audit import record_event
from app.models import AccessAssignment, Employee, EmployeeStatus
from app.services.integrations import MockEntraClient

entra = MockEntraClient()


def onboard_employee(db: Session, employee: Employee, actor: str) -> Employee:
    external_id = entra.provision_user(db, employee)
    employee.status = EmployeeStatus.active
    record_event(
        db,
        actor=actor,
        action="employee.onboarded",
        entity_type="employee",
        entity_id=employee.id,
        details={"external_id": external_id, "department": employee.department},
    )
    db.commit()
    db.refresh(employee)
    return employee


def move_employee(
    db: Session,
    employee: Employee,
    *,
    actor: str,
    department: str | None,
    job_title: str | None,
    manager_id: int | None,
    revoke_non_baseline_access: bool,
) -> Employee:
    before = {"department": employee.department, "job_title": employee.job_title, "manager_id": employee.manager_id}
    if department is not None:
        employee.department = department
    if job_title is not None:
        employee.job_title = job_title
    if manager_id is not None:
        employee.manager_id = manager_id

    revoked: list[str] = []
    if revoke_non_baseline_access:
        assignments = db.scalars(
            select(AccessAssignment)
            .where(
                AccessAssignment.employee_id == employee.id,
                AccessAssignment.revoked_at.is_(None),
                or_(AccessAssignment.expires_at.is_(None), AccessAssignment.expires_at > datetime.now(timezone.utc)),
            )
            .options(selectinload(AccessAssignment.role))
        ).all()
        for assignment in assignments:
            if assignment.role.privileged:
                assignment.revoked_at = datetime.now(timezone.utc)
                assignment.revoked_by = actor
                assignment.revoke_reason = "Privileged access removed during mover workflow"
                entra.revoke_role(db, employee, assignment.role)
                revoked.append(assignment.role.name)

    record_event(
        db,
        actor=actor,
        action="employee.moved",
        entity_type="employee",
        entity_id=employee.id,
        details={"before": before, "after": {"department": employee.department, "job_title": employee.job_title, "manager_id": employee.manager_id}, "revoked_roles": revoked},
    )
    db.commit()
    db.refresh(employee)
    return employee


def offboard_employee(db: Session, employee: Employee, *, actor: str, effective_at: datetime | None, reason: str) -> Employee:
    effective = effective_at or datetime.now(timezone.utc)
    assignments = db.scalars(
        select(AccessAssignment)
        .where(AccessAssignment.employee_id == employee.id, AccessAssignment.revoked_at.is_(None))
        .options(selectinload(AccessAssignment.role))
    ).all()
    for assignment in assignments:
        assignment.revoked_at = effective
        assignment.revoked_by = actor
        assignment.revoke_reason = reason
        entra.revoke_role(db, employee, assignment.role)
    entra.disable_user(db, employee)
    employee.status = EmployeeStatus.terminated
    employee.end_date = effective
    record_event(
        db,
        actor=actor,
        action="employee.offboarded",
        entity_type="employee",
        entity_id=employee.id,
        details={"revoked_assignment_count": len(assignments), "effective_at": effective, "reason": reason},
    )
    db.commit()
    db.refresh(employee)
    return employee

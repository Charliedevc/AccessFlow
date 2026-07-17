from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import AccessAssignment, Employee, Role, RoleConflict


def active_assignments_query():
    now = datetime.now(timezone.utc)
    return select(AccessAssignment).where(
        AccessAssignment.revoked_at.is_(None),
        or_(AccessAssignment.expires_at.is_(None), AccessAssignment.expires_at > now),
    )


def employee_conflicts(db: Session, employee_id: int) -> list[dict]:
    assignments = db.scalars(
        active_assignments_query()
        .where(AccessAssignment.employee_id == employee_id)
        .options(selectinload(AccessAssignment.role), selectinload(AccessAssignment.employee))
    ).all()
    if not assignments:
        return []
    role_map = {a.role_id: a.role for a in assignments}
    conflicts = db.scalars(
        select(RoleConflict).where(
            and_(RoleConflict.role_a_id.in_(role_map), RoleConflict.role_b_id.in_(role_map))
        )
    ).all()
    employee = assignments[0].employee
    return [
        {
            "employee_id": employee.id,
            "employee_name": employee.full_name,
            "role_a": role_map[c.role_a_id].name,
            "role_b": role_map[c.role_b_id].name,
            "severity": c.severity,
            "reason": c.reason,
        }
        for c in conflicts
    ]


def all_conflicts(db: Session) -> list[dict]:
    employee_ids = db.scalars(select(Employee.id).where(Employee.status == "active")).all()
    return [conflict for employee_id in employee_ids for conflict in employee_conflicts(db, employee_id)]


def least_privilege_recommendation(db: Session, employee_id: int) -> dict:
    employee = db.get(Employee, employee_id)
    if not employee:
        raise ValueError("Employee not found")

    peer_ids = db.scalars(
        select(Employee.id).where(
            Employee.department == employee.department,
            Employee.status == "active",
            Employee.id != employee.id,
        )
    ).all()
    peer_role_counts: Counter[int] = Counter()
    if peer_ids:
        peer_assignments = db.scalars(
            active_assignments_query().where(AccessAssignment.employee_id.in_(peer_ids))
        ).all()
        peer_role_counts.update(a.role_id for a in peer_assignments)

    current = db.scalars(
        active_assignments_query()
        .where(AccessAssignment.employee_id == employee.id)
        .options(selectinload(AccessAssignment.role))
    ).all()
    current_role_ids = {a.role_id for a in current}
    threshold = max(1, (len(peer_ids) + 1) // 2)
    recommended_ids = [role_id for role_id, count in peer_role_counts.items() if count >= threshold]
    recommended_roles = db.scalars(select(Role).where(Role.id.in_(recommended_ids))).all() if recommended_ids else []

    removable = [
        {
            "role_id": a.role.id,
            "role": a.role.name,
            "reason": "Role is uncommon among department peers and should be re-justified.",
        }
        for a in current
        if peer_ids and peer_role_counts[a.role_id] == 0
    ]
    additions = [
        {
            "role_id": r.id,
            "role": r.name,
            "reason": f"Assigned to at least {threshold} peer(s) in {employee.department}.",
        }
        for r in recommended_roles
        if r.id not in current_role_ids
    ]
    return {
        "employee_id": employee.id,
        "recommended_roles": additions,
        "removable_roles": removable,
        "explanation": "Peer-based recommendation only; manager approval and business justification remain mandatory.",
    }


def expiring_within(db: Session, days: int = 30) -> list[AccessAssignment]:
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(days=days)
    return db.scalars(
        select(AccessAssignment)
        .where(
            AccessAssignment.revoked_at.is_(None),
            AccessAssignment.expires_at.is_not(None),
            AccessAssignment.expires_at > now,
            AccessAssignment.expires_at <= cutoff,
        )
        .options(selectinload(AccessAssignment.employee), selectinload(AccessAssignment.role))
    ).all()

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import record_event
from app.models import (
    AccessAssignment,
    AccessRequest,
    Employee,
    EmployeeStatus,
    Permission,
    RequestStatus,
    Role,
    RoleConflict,
)


def seed_database(db: Session) -> None:
    if db.scalar(select(Employee.id).limit(1)):
        return

    permissions = {
        code: Permission(code=code, description=description)
        for code, description in {
            "directory.read": "Read corporate directory data",
            "github.repo.read": "Read approved source-code repositories",
            "github.repo.write": "Contribute to approved source-code repositories",
            "production.deploy": "Deploy approved releases to production",
            "finance.admin": "Administer finance platform configuration",
            "payments.approve": "Approve outbound payments",
            "hr.admin": "Administer employee HR records",
            "payroll.admin": "Administer payroll records and processing",
            "security.audit": "Read security logs and audit evidence",
            "identity.admin": "Administer identity provider configuration",
        }.items()
    }
    db.add_all(permissions.values())
    db.flush()

    def role(name: str, description: str, risk: str, privileged: bool, permission_codes: list[str]) -> Role:
        item = Role(name=name, description=description, risk_level=risk, privileged=privileged)
        item.permissions = [permissions[code] for code in permission_codes]
        db.add(item)
        return item

    basic = role("Employee Basic", "Default workforce access", "low", False, ["directory.read"])
    developer = role("GitHub Developer", "Contribute to approved engineering repositories", "medium", False, ["directory.read", "github.repo.read", "github.repo.write"])
    prod_support = role("Production Support", "Deploy and support approved production releases", "high", True, ["directory.read", "production.deploy"])
    finance_admin = role("Finance Admin", "Administer finance platform settings", "high", True, ["directory.read", "finance.admin"])
    payment_approver = role("Payment Approver", "Approve outbound payments", "high", True, ["directory.read", "payments.approve"])
    hr_admin = role("HR Admin", "Administer human-resources records", "high", True, ["directory.read", "hr.admin"])
    payroll_admin = role("Payroll Admin", "Administer payroll operations", "high", True, ["directory.read", "payroll.admin"])
    security_auditor = role("Security Auditor", "Read-only security audit access", "medium", False, ["directory.read", "security.audit"])
    identity_admin = role("Identity Admin", "Administer identity provider and lifecycle workflows", "critical", True, ["directory.read", "identity.admin"])
    db.flush()

    db.add_all(
        [
            RoleConflict(role_a_id=finance_admin.id, role_b_id=payment_approver.id, reason="A user must not both configure finance controls and approve payments.", severity="critical"),
            RoleConflict(role_a_id=hr_admin.id, role_b_id=payroll_admin.id, reason="HR-record administration and payroll processing must be independently controlled.", severity="high"),
            RoleConflict(role_a_id=identity_admin.id, role_b_id=security_auditor.id, reason="Identity administrators must not independently audit their own privileged changes.", severity="high"),
        ]
    )

    manager = Employee(
        employee_number="E1000",
        full_name="Avery Morgan",
        email="avery.manager@accessflow.dev",
        department="Engineering",
        job_title="Director of Engineering",
        status=EmployeeStatus.active,
        start_date=datetime.now(timezone.utc) - timedelta(days=900),
    )
    finance_manager = Employee(
        employee_number="E1001",
        full_name="Dana Brooks",
        email="dana.manager@accessflow.dev",
        department="Finance",
        job_title="Finance Director",
        status=EmployeeStatus.active,
        start_date=datetime.now(timezone.utc) - timedelta(days=800),
    )
    hr_manager = Employee(
        employee_number="E1002",
        full_name="Morgan Lee",
        email="morgan.manager@accessflow.dev",
        department="People",
        job_title="People Operations Director",
        status=EmployeeStatus.active,
        start_date=datetime.now(timezone.utc) - timedelta(days=700),
    )
    db.add_all([manager, finance_manager, hr_manager])
    db.flush()

    jordan = Employee(
        employee_number="E2041",
        full_name="Jordan Ellis",
        email="jordan.ellis@accessflow.dev",
        department="Engineering",
        job_title="Software Engineer",
        manager_id=manager.id,
        status=EmployeeStatus.active,
        start_date=datetime.now(timezone.utc) - timedelta(days=180),
    )
    priya = Employee(
        employee_number="E2042",
        full_name="Priya Shah",
        email="priya.shah@accessflow.dev",
        department="Engineering",
        job_title="Platform Engineer",
        manager_id=manager.id,
        status=EmployeeStatus.active,
        start_date=datetime.now(timezone.utc) - timedelta(days=240),
    )
    cameron = Employee(
        employee_number="E2043",
        full_name="Cameron Reed",
        email="cameron.reed@accessflow.dev",
        department="Finance",
        job_title="Financial Systems Analyst",
        manager_id=finance_manager.id,
        status=EmployeeStatus.active,
        start_date=datetime.now(timezone.utc) - timedelta(days=300),
    )
    taylor = Employee(
        employee_number="E2044",
        full_name="Taylor Kim",
        email="taylor.kim@accessflow.dev",
        department="People",
        job_title="People Systems Specialist",
        manager_id=hr_manager.id,
        status=EmployeeStatus.active,
        start_date=datetime.now(timezone.utc) - timedelta(days=220),
    )
    new_hire = Employee(
        employee_number="E2099",
        full_name="Riley Chen",
        email="riley.chen@accessflow.dev",
        department="Engineering",
        job_title="Software Engineer",
        manager_id=manager.id,
        status=EmployeeStatus.pending,
        start_date=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add_all([jordan, priya, cameron, taylor, new_hire])
    db.flush()

    assignments = [
        AccessAssignment(employee_id=manager.id, role_id=basic.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=finance_manager.id, role_id=basic.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=hr_manager.id, role_id=basic.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=jordan.id, role_id=basic.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=jordan.id, role_id=developer.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=priya.id, role_id=basic.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=priya.id, role_id=developer.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=priya.id, role_id=prod_support.id, granted_by="seed@accessflow.dev", expires_at=datetime.now(timezone.utc) + timedelta(days=14)),
        AccessAssignment(employee_id=cameron.id, role_id=basic.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=cameron.id, role_id=finance_admin.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=cameron.id, role_id=payment_approver.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=taylor.id, role_id=basic.id, granted_by="seed@accessflow.dev"),
        AccessAssignment(employee_id=taylor.id, role_id=hr_admin.id, granted_by="seed@accessflow.dev"),
    ]
    db.add_all(assignments)
    db.flush()

    pending = AccessRequest(
        employee_id=jordan.id,
        role_id=prod_support.id,
        requested_by="jordan.ellis@accessflow.dev",
        business_justification="Temporary production support access for the Q3 release stabilization rotation.",
        temporary=True,
        requested_expiration=datetime.now(timezone.utc) + timedelta(days=21),
        status=RequestStatus.pending,
        service_now_ticket="RITM0000001",
    )
    db.add(pending)
    db.flush()

    record_event(db, actor="seed@accessflow.dev", action="demo.seeded", entity_type="system", entity_id="accessflow", details={"employees": 8, "roles": 9, "pending_request_id": pending.id})
    db.commit()

import json
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import Employee, IntegrationEvent, Role


class MockEntraClient:
    """Deterministic in-process stand-in for Microsoft Entra ID/Okta provisioning."""

    def provision_user(self, db: Session, employee: Employee) -> str:
        external_id = f"entra-{employee.employee_number.lower()}"
        event = IntegrationEvent(
            integration="microsoft_entra",
            operation="provision_user",
            external_id=external_id,
            request_json=json.dumps({"email": employee.email, "department": employee.department}),
            response_json=json.dumps({"status": "created", "external_id": external_id}),
        )
        db.add(event)
        db.flush()
        return external_id

    def assign_role(self, db: Session, employee: Employee, role: Role) -> str:
        assignment_id = f"grp-{uuid4().hex[:10]}"
        event = IntegrationEvent(
            integration="microsoft_entra",
            operation="assign_group",
            external_id=assignment_id,
            request_json=json.dumps({"employee": employee.email, "role": role.name}),
            response_json=json.dumps({"status": "assigned", "assignment_id": assignment_id}),
        )
        db.add(event)
        db.flush()
        return assignment_id

    def revoke_role(self, db: Session, employee: Employee, role: Role) -> None:
        db.add(
            IntegrationEvent(
                integration="microsoft_entra",
                operation="remove_group",
                request_json=json.dumps({"employee": employee.email, "role": role.name}),
                response_json=json.dumps({"status": "removed"}),
            )
        )
        db.flush()

    def disable_user(self, db: Session, employee: Employee) -> None:
        db.add(
            IntegrationEvent(
                integration="microsoft_entra",
                operation="disable_user",
                external_id=f"entra-{employee.employee_number.lower()}",
                request_json=json.dumps({"employee": employee.email}),
                response_json=json.dumps({"status": "disabled"}),
            )
        )
        db.flush()


class MockServiceNowClient:
    """Creates a traceable mock ticket for controlled access changes."""

    def create_access_ticket(self, db: Session, *, request_id: int, summary: str) -> str:
        ticket = f"RITM{request_id:07d}"
        db.add(
            IntegrationEvent(
                integration="servicenow",
                operation="create_request_item",
                external_id=ticket,
                request_json=json.dumps({"request_id": request_id, "summary": summary}),
                response_json=json.dumps({"status": "open", "ticket": ticket}),
            )
        )
        db.flush()
        return ticket

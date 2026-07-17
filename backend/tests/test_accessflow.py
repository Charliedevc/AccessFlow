from datetime import datetime, timedelta, timezone


def find_by_name(items, name):
    return next(item for item in items if item["name"] == name)


def find_employee(items, email):
    return next(item for item in items if item["email"] == email)


def test_health_and_seeded_dashboard(client, admin_headers):
    assert client.get("/health").json()["status"] == "ok"
    response = client.get("/api/v1/dashboard/summary", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["active_employees"] == 7
    assert data["pending_requests"] == 1
    assert data["sod_conflicts"] == 1


def test_joiner_request_manager_approval_and_audit(client, admin_headers):
    employees = client.get("/api/v1/employees", headers=admin_headers).json()
    new_hire = find_employee(employees, "riley.chen@accessflow.dev")
    joined = client.post(f"/api/v1/employees/{new_hire['id']}/join", headers=admin_headers)
    assert joined.status_code == 200
    assert joined.json()["status"] == "active"

    roles = client.get("/api/v1/access/roles", headers=admin_headers).json()
    developer = find_by_name(roles, "GitHub Developer")
    request_response = client.post(
        "/api/v1/access/requests",
        headers={"X-Actor": "riley.chen@accessflow.dev", "X-Actor-Role": "requester"},
        json={
            "employee_id": new_hire["id"],
            "role_id": developer["id"],
            "business_justification": "Developer repository access is required for assigned engineering work.",
            "temporary": False,
        },
    )
    assert request_response.status_code == 201
    request_id = request_response.json()["id"]
    assert request_response.json()["service_now_ticket"].startswith("RITM")

    decision = client.post(
        f"/api/v1/access/requests/{request_id}/decision",
        headers={"X-Actor": "avery.manager@accessflow.dev", "X-Actor-Role": "manager"},
        json={"approved": True, "comment": "Approved for engineering responsibilities."},
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "fulfilled"

    chain = client.get("/api/v1/audit/verify", headers=admin_headers)
    assert chain.json() == {"valid": True, "broken_event_id": None}


def test_temporary_access_requires_expiration(client, admin_headers):
    employees = client.get("/api/v1/employees", headers=admin_headers).json()
    jordan = find_employee(employees, "jordan.ellis@accessflow.dev")
    roles = client.get("/api/v1/access/roles", headers=admin_headers).json()
    auditor = find_by_name(roles, "Security Auditor")
    response = client.post(
        "/api/v1/access/requests",
        headers={"X-Actor": jordan["email"], "X-Actor-Role": "requester"},
        json={
            "employee_id": jordan["id"],
            "role_id": auditor["id"],
            "business_justification": "Temporary read-only audit support for the quarterly control assessment.",
            "temporary": True,
        },
    )
    assert response.status_code == 422


def test_segregation_of_duties_blocks_conflicting_approval(client, admin_headers):
    created = client.post(
        "/api/v1/employees",
        headers=admin_headers,
        json={
            "employee_number": "E3000",
            "full_name": "Casey Jordan",
            "email": "casey.jordan@accessflow.dev",
            "department": "Finance",
            "job_title": "Finance Platform Lead",
            "manager_id": 2,
        },
    ).json()
    client.post(f"/api/v1/employees/{created['id']}/join", headers=admin_headers)
    roles = client.get("/api/v1/access/roles", headers=admin_headers).json()
    finance_admin = find_by_name(roles, "Finance Admin")
    payment_approver = find_by_name(roles, "Payment Approver")

    for role, expected_status in [(finance_admin, 200), (payment_approver, 409)]:
        request = client.post(
            "/api/v1/access/requests",
            headers={"X-Actor": created["email"], "X-Actor-Role": "requester"},
            json={
                "employee_id": created["id"],
                "role_id": role["id"],
                "business_justification": f"Required access for controlled finance operations using {role['name']}.",
                "temporary": False,
            },
        )
        assert request.status_code == 201
        decision = client.post(
            f"/api/v1/access/requests/{request.json()['id']}/decision",
            headers={"X-Actor": "dana.manager@accessflow.dev", "X-Actor-Role": "manager"},
            json={"approved": True, "comment": "Approved based on current job responsibilities."},
        )
        assert decision.status_code == expected_status


def test_leaver_workflow_revokes_all_access(client, admin_headers):
    employees = client.get("/api/v1/employees", headers=admin_headers).json()
    jordan = find_employee(employees, "jordan.ellis@accessflow.dev")
    response = client.post(
        f"/api/v1/employees/{jordan['id']}/leave",
        headers=admin_headers,
        json={"reason": "Voluntary departure"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "terminated"
    assignments = client.get("/api/v1/access/assignments?active_only=true", headers=admin_headers).json()
    assert all(item["employee_id"] != jordan["id"] for item in assignments)


def test_quarterly_review_can_revoke_assignment(client, admin_headers):
    due = (datetime.now(timezone.utc) + timedelta(days=21)).isoformat()
    review = client.post(
        "/api/v1/reviews",
        headers=admin_headers,
        json={"name": "Q3 Access Certification", "quarter": "2026-Q3", "owner": "iam.admin@accessflow.dev", "due_at": due},
    )
    assert review.status_code == 201
    data = review.json()
    assert len(data["items"]) > 0
    item = data["items"][0]
    decision = client.post(
        f"/api/v1/reviews/{data['id']}/items/{item['id']}/decision",
        headers=admin_headers,
        json={"decision": "revoke", "rationale": "Access is no longer required for the employee's duties."},
    )
    assert decision.status_code == 200
    assert decision.json()["decision"] == "revoke"
    assert decision.json()["assignment"]["revoked_at"] is not None

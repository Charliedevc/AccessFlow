from fastapi import HTTPException, status

from app.dependencies import Actor

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {"*"},
    "manager": {"request:read", "request:approve", "employee:read", "review:decide"},
    "auditor": {"audit:read", "employee:read", "request:read", "review:read"},
    "requester": {"request:create", "request:read", "employee:read"},
}


def require(actor: Actor, permission: str) -> None:
    allowed = ROLE_PERMISSIONS.get(actor.role, set())
    if "*" not in allowed and permission not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Actor role '{actor.role}' lacks permission '{permission}'",
        )

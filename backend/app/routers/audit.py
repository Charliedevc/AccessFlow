from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import verify_audit_chain
from app.database import get_db
from app.dependencies import Actor, get_actor
from app.models import AuditEvent
from app.policies import require
from app.schemas import AuditOut

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/events", response_model=list[AuditOut])
def list_events(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_actor),
):
    require(actor, "audit:read")
    return db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit)).all()


@router.get("/verify")
def verify_chain(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "audit:read")
    valid, broken_event_id = verify_audit_chain(db)
    return {"valid": valid, "broken_event_id": broken_event_id}

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent


def record_event(
    db: Session,
    *,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str | int,
    details: dict[str, Any] | None = None,
    correlation_id: str | None = None,
) -> AuditEvent:
    previous = db.scalar(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(1))
    details_json = json.dumps(details or {}, sort_keys=True, default=str)
    previous_hash = previous.event_hash if previous else None
    payload = "|".join(
        [previous_hash or "GENESIS", actor, action, entity_type, str(entity_id), details_json, correlation_id or ""]
    )
    event_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    event = AuditEvent(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details_json=details_json,
        correlation_id=correlation_id,
        previous_hash=previous_hash,
        event_hash=event_hash,
    )
    db.add(event)
    db.flush()
    return event


def verify_audit_chain(db: Session) -> tuple[bool, int | None]:
    events = db.scalars(select(AuditEvent).order_by(AuditEvent.id)).all()
    previous_hash: str | None = None
    for event in events:
        payload = "|".join(
            [
                previous_hash or "GENESIS",
                event.actor,
                event.action,
                event.entity_type,
                event.entity_id,
                event.details_json,
                event.correlation_id or "",
            ]
        )
        expected = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        if event.previous_hash != previous_hash or event.event_hash != expected:
            return False, event.id
        previous_hash = event.event_hash
    return True, None

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import Actor, get_actor
from app.models import IntegrationEvent
from app.policies import require

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/events")
def integration_events(
    integration: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_actor),
):
    require(actor, "audit:read")
    query = select(IntegrationEvent).order_by(IntegrationEvent.id.desc()).limit(limit)
    if integration:
        query = query.where(IntegrationEvent.integration == integration)
    events = db.scalars(query).all()
    return [
        {
            "id": e.id,
            "integration": e.integration,
            "operation": e.operation,
            "status": e.status,
            "external_id": e.external_id,
            "request_json": e.request_json,
            "response_json": e.response_json,
            "created_at": e.created_at,
        }
        for e in events
    ]

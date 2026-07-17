from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.audit import record_event
from app.database import get_db
from app.dependencies import Actor, get_actor
from app.models import AccessAssignment, AccessReview, AccessReviewItem, Employee, ReviewDecision, ReviewStatus, Role
from app.policies import require
from app.schemas import ReviewCreate, ReviewItemDecision, ReviewItemOut, ReviewOut
from app.services.integrations import MockEntraClient

router = APIRouter(prefix="/reviews", tags=["access reviews"])
entra = MockEntraClient()


def review_query():
    return select(AccessReview).options(
        selectinload(AccessReview.items)
        .selectinload(AccessReviewItem.assignment)
        .selectinload(AccessAssignment.employee),
        selectinload(AccessReview.items)
        .selectinload(AccessReviewItem.assignment)
        .selectinload(AccessAssignment.role)
        .selectinload(Role.permissions),
    )


@router.get("", response_model=list[ReviewOut])
def list_reviews(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "review:read")
    return db.scalars(review_query().order_by(AccessReview.created_at.desc())).unique().all()


@router.post("", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def create_review(payload: ReviewCreate, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "*")
    duplicate = db.scalar(select(AccessReview).where(AccessReview.quarter == payload.quarter))
    if duplicate:
        raise HTTPException(status_code=409, detail="A review already exists for this quarter")
    review = AccessReview(**payload.model_dump())
    db.add(review)
    db.flush()
    assignments = db.scalars(
        select(AccessAssignment)
        .where(
            AccessAssignment.revoked_at.is_(None),
            or_(AccessAssignment.expires_at.is_(None), AccessAssignment.expires_at > datetime.now(timezone.utc)),
        )
        .options(selectinload(AccessAssignment.employee).selectinload(Employee.manager))
    ).all()
    for assignment in assignments:
        reviewer = assignment.employee.manager.email if assignment.employee.manager else payload.owner
        db.add(AccessReviewItem(review_id=review.id, assignment_id=assignment.id, reviewer=reviewer))
    record_event(
        db,
        actor=actor.identity,
        action="review.created",
        entity_type="access_review",
        entity_id=review.id,
        details={"quarter": review.quarter, "item_count": len(assignments), "due_at": review.due_at},
    )
    db.commit()
    return db.scalar(review_query().where(AccessReview.id == review.id))


@router.get("/{review_id}", response_model=ReviewOut)
def get_review(review_id: int, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "review:read")
    review = db.scalar(review_query().where(AccessReview.id == review_id))
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.post("/{review_id}/items/{item_id}/decision", response_model=ReviewItemOut)
def decide_review_item(
    review_id: int,
    item_id: int,
    payload: ReviewItemDecision,
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_actor),
):
    require(actor, "review:decide")
    item = db.scalar(
        select(AccessReviewItem)
        .where(AccessReviewItem.id == item_id, AccessReviewItem.review_id == review_id)
        .options(
            selectinload(AccessReviewItem.assignment).selectinload(AccessAssignment.employee),
            selectinload(AccessReviewItem.assignment).selectinload(AccessAssignment.role).selectinload(Role.permissions),
            selectinload(AccessReviewItem.review),
        )
    )
    if not item:
        raise HTTPException(status_code=404, detail="Review item not found")
    if item.review.status == ReviewStatus.completed:
        raise HTTPException(status_code=409, detail="Review is already completed")
    if actor.role != "admin" and item.reviewer.lower() != actor.identity.lower():
        raise HTTPException(status_code=403, detail="Only the assigned reviewer or an admin may decide this item")
    if payload.decision == ReviewDecision.pending:
        raise HTTPException(status_code=422, detail="Decision must be retain or revoke")

    item.decision = payload.decision
    item.rationale = payload.rationale
    item.decided_at = datetime.now(timezone.utc)
    if payload.decision == ReviewDecision.revoke and not item.assignment.revoked_at:
        item.assignment.revoked_at = datetime.now(timezone.utc)
        item.assignment.revoked_by = actor.identity
        item.assignment.revoke_reason = f"Quarterly access review {item.review.quarter}: {payload.rationale}"
        entra.revoke_role(db, item.assignment.employee, item.assignment.role)

    record_event(
        db,
        actor=actor.identity,
        action=f"review.item.{payload.decision.value}",
        entity_type="access_review_item",
        entity_id=item.id,
        details={"review_id": review_id, "assignment_id": item.assignment_id, "rationale": payload.rationale},
    )
    pending_count = db.scalar(
        select(AccessReviewItem.id)
        .where(AccessReviewItem.review_id == review_id, AccessReviewItem.decision == ReviewDecision.pending)
        .limit(1)
    )
    if pending_count is None:
        item.review.status = ReviewStatus.completed
        item.review.completed_at = datetime.now(timezone.utc)
        record_event(
            db,
            actor=actor.identity,
            action="review.completed",
            entity_type="access_review",
            entity_id=review_id,
            details={"quarter": item.review.quarter},
        )
    db.commit()
    return db.scalar(
        select(AccessReviewItem)
        .where(AccessReviewItem.id == item.id)
        .options(
            selectinload(AccessReviewItem.assignment).selectinload(AccessAssignment.employee),
            selectinload(AccessReviewItem.assignment).selectinload(AccessAssignment.role).selectinload(Role.permissions),
        )
    )

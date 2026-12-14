import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.notification import Notification
from app.models.user import User
from app.schemas.notification import (
    AutomationEvaluateResponse,
    AutomationPreferenceResponse,
    AutomationPreferenceUpdateRequest,
    NotificationListResponse,
    NotificationResponse,
)
from app.services.audit import record_audit_log
from app.services.automation import (
    get_or_create_automation_preferences,
    run_automation_sweep,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@router.get("", response_model=NotificationListResponse)
def list_notifications(
    unread_only: bool = Query(default=False),
    event_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    base_query = db.query(Notification).filter(Notification.user_id == current_user.id)
    unread_count = base_query.filter(Notification.is_read.is_(False)).count()

    query = base_query
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    if event_type:
        query = query.filter(Notification.event_type == event_type)

    total = query.count()
    items = query.order_by(Notification.created_at.desc()).limit(limit).all()
    return NotificationListResponse(
        items=[NotificationResponse.model_validate(item) for item in items],
        total=total,
        unread_count=unread_count,
    )


@router.post("/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = _utc_now()
        db.commit()
        db.refresh(notif)
    return notif


@router.post("/read-all", response_model=dict[str, int])
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = _utc_now()
    unread = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .all()
    )
    for notif in unread:
        notif.is_read = True
        notif.read_at = now
    db.commit()
    return {"marked_read": len(unread)}


@router.get("/preferences", response_model=AutomationPreferenceResponse)
def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = get_or_create_automation_preferences(db, current_user.id)
    db.commit()
    db.refresh(pref)
    return pref


@router.put("/preferences", response_model=AutomationPreferenceResponse)
def update_notification_preferences(
    payload: AutomationPreferenceUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = get_or_create_automation_preferences(db, current_user.id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(pref, field, value)
    pref.updated_at = _utc_now()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="automation.preferences_updated",
        resource_type="automation_preference",
        resource_id=pref.id,
        details=updates,
    )
    db.commit()
    db.refresh(pref)
    return pref


@router.post("/evaluate", response_model=AutomationEvaluateResponse)
def evaluate_automation_triggers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = run_automation_sweep(db, user_id=current_user.id)
    return AutomationEvaluateResponse(**result)

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.database import get_session
from app.core.security import require_api_key
from app.models.notification import NotificationLog, NotificationLogRead, NotificationSend
from app.services.notification_service import send_notification

router = APIRouter(
    prefix="/notifications", tags=["Notifications"], dependencies=[Depends(require_api_key)]
)


@router.post("/send", response_model=NotificationLogRead, status_code=status.HTTP_201_CREATED)
async def send(
    payload: NotificationSend,
    session: Session = Depends(get_session),
) -> NotificationLog:
    """Send a push notification to recipients matching the filter."""
    return await send_notification(session, payload)


@router.get("", response_model=list[NotificationLogRead])
def list_notifications(
    limit: int = 50,
    offset: int = 0,
    session: Session = Depends(get_session),
) -> list[NotificationLog]:
    """List recent notification logs."""
    logs = session.exec(
        select(NotificationLog)
        .order_by(NotificationLog.created_at.desc())  # ty: ignore[unresolved-attribute]
        .offset(offset)
        .limit(limit)
    ).all()
    return list(logs)


@router.get("/{notification_id}", response_model=NotificationLogRead)
def get_notification(
    notification_id: str,
    session: Session = Depends(get_session),
) -> NotificationLog:
    """Get a specific notification log entry."""
    log = session.get(NotificationLog, notification_id)
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return log

import logging
from datetime import UTC, datetime

from sqlmodel import Session, select

from app.core.config import settings
from app.models.notification import (
    NotificationLog,
    NotificationSend,
    NotificationStatus,
    ReceiptRecord,
)
from app.models.push_token import PushToken
from app.services.delivery.base import DeliveryMessage, DeliveryProvider
from app.services.delivery.expo import ExpoDeliveryProvider

logger = logging.getLogger(__name__)


def get_delivery_provider() -> DeliveryProvider:
    providers = {
        "expo": ExpoDeliveryProvider,
    }
    provider_cls = providers.get(settings.delivery_provider)
    if provider_cls is None:
        raise ValueError(f"Unknown delivery provider: {settings.delivery_provider}")
    return provider_cls()


def resolve_tokens(session: Session, notification: NotificationSend) -> list[PushToken]:
    """Resolve recipient filter to a list of active push tokens."""
    filt = notification.recipient_filter
    statement = select(PushToken).where(PushToken.enabled == True)  # noqa: E712

    if filt.user_ids:
        statement = statement.where(PushToken.user_id.in_(filt.user_ids))  # ty: ignore[unresolved-attribute]

    tokens = session.exec(statement).all()

    # Filter by tags in Python since JSON column querying varies by DB
    if filt.tags:
        required = set(filt.tags)
        tokens = [t for t in tokens if required.issubset(set(t.tags or []))]

    return list(tokens)


async def send_notification(session: Session, notification: NotificationSend) -> NotificationLog:
    """Send a notification to all matching recipients."""
    tokens = resolve_tokens(session, notification)

    log = NotificationLog(
        type=notification.type,
        title=notification.title,
        body=notification.body,
        data=notification.data,
        deeplink=notification.deeplink,
        recipient_filter=notification.recipient_filter.model_dump(),
        total_tokens=len(tokens),
    )

    if not tokens:
        log.status = NotificationStatus.sent
        session.add(log)
        session.commit()
        session.refresh(log)
        return log

    provider = get_delivery_provider()
    token_strings = [t.token for t in tokens]
    token_map = {t.token: t for t in tokens}

    pres = notification.presentation
    message = DeliveryMessage(
        tokens=token_strings,
        title=notification.title,
        body=notification.body,
        data={
            "type": notification.type,
            **({"deeplink": notification.deeplink} if notification.deeplink else {}),
            **notification.data,
        },
        subtitle=pres.subtitle,
        sound=pres.sound,
        badge=pres.badge,
        priority=pres.priority,
        ttl=pres.ttl,
        channel_id=pres.channel_id,
        category_id=pres.category_id,
        thread_id=pres.thread_id,
        mutable_content=pres.mutable_content,
        content_available=pres.content_available,
    )

    result = await provider.send_batch(message)

    log.success_count = result.success_count
    log.failure_count = result.failure_count

    if result.failure_count == 0:
        log.status = NotificationStatus.sent
    elif result.success_count == 0:
        log.status = NotificationStatus.failed
    else:
        log.status = NotificationStatus.partial

    session.add(log)
    session.commit()
    session.refresh(log)

    for dr in result.results:
        if dr.ticket_id:
            push_token = token_map.get(dr.token)
            if push_token:
                receipt = ReceiptRecord(
                    ticket_id=dr.ticket_id,
                    push_token_id=push_token.id,
                )
                session.add(receipt)
    session.commit()

    return log


async def poll_receipts(session: Session) -> int:
    """Check unchecked receipts and disable invalid tokens.

    Returns the number of receipts processed.
    """
    statement = select(ReceiptRecord).where(ReceiptRecord.checked == False).limit(1000)  # noqa: E712
    records = session.exec(statement).all()

    if not records:
        return 0

    ticket_ids = [r.ticket_id for r in records]
    ticket_to_record = {r.ticket_id: r for r in records}

    provider = get_delivery_provider()
    receipts = await provider.check_receipts(ticket_ids)

    processed = 0
    for ticket_id, receipt_data in receipts.items():
        record = ticket_to_record.get(ticket_id)
        if not record:
            continue

        record.status = receipt_data.get("status")
        record.message = receipt_data.get("message")
        record.checked = True
        processed += 1

        details = receipt_data.get("details", {})
        error_type = details.get("error")
        if error_type == "DeviceNotRegistered":
            token = session.get(PushToken, record.push_token_id)
            if token:
                token.enabled = False
                token.updated_at = datetime.now(UTC)
                logger.info("Disabled invalid token %s", token.id)

    session.commit()
    return processed

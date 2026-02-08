from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.database import get_session
from app.core.security import require_api_key
from app.models.push_token import PushToken, PushTokenCreate, PushTokenRead, PushTokenUpdate

router = APIRouter(
    prefix="/push/tokens", tags=["Push Tokens"], dependencies=[Depends(require_api_key)]
)


@router.post("", response_model=PushTokenRead, status_code=status.HTTP_201_CREATED)
def register_token(
    payload: PushTokenCreate,
    session: Session = Depends(get_session),
) -> PushToken:
    """Register or update a push token.

    If a token with the same push token string already exists for this user,
    it will be updated rather than creating a duplicate.
    """
    existing = session.exec(
        select(PushToken).where(
            PushToken.user_id == payload.user_id,
            PushToken.token == payload.token,
        )
    ).first()

    if existing:
        existing.platform = payload.platform
        existing.tags = payload.tags
        existing.enabled = True
        existing.updated_at = datetime.now(UTC)
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing

    token = PushToken(
        token=payload.token,
        platform=payload.platform,
        user_id=payload.user_id,
        tags=payload.tags,
    )
    session.add(token)
    session.commit()
    session.refresh(token)
    return token


@router.patch("/{token_id}", response_model=PushTokenRead)
def update_token(
    token_id: str,
    payload: PushTokenUpdate,
    session: Session = Depends(get_session),
) -> PushToken:
    """Update an existing push token (e.g., tags or enabled status)."""
    token = session.get(PushToken, token_id)
    if not token:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(token, key, value)

    token.updated_at = datetime.now(UTC)

    session.add(token)
    session.commit()
    session.refresh(token)
    return token


@router.get("", response_model=list[PushTokenRead])
def list_tokens(
    user_id: str,
    session: Session = Depends(get_session),
) -> list[PushToken]:
    """List all push tokens for a given user."""
    tokens = session.exec(select(PushToken).where(PushToken.user_id == user_id)).all()
    return list(tokens)

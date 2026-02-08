from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.database import get_session
from app.core.security import require_api_key
from app.models.push_token import PushToken

router = APIRouter(
    prefix="/push/tokens", tags=["Push Tokens"], dependencies=[Depends(require_api_key)]
)


@router.delete("/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
def unregister_token(
    token_id: str,
    session: Session = Depends(get_session),
) -> None:
    """Unregister (delete) a push token."""
    token = session.get(PushToken, token_id)
    if not token:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")

    session.delete(token)
    session.commit()


@router.post("/unregister-by-token", status_code=status.HTTP_204_NO_CONTENT)
def unregister_by_token(
    user_id: str,
    token: str,
    session: Session = Depends(get_session),
) -> None:
    """Unregister a push token by its value for a given user (e.g., on logout)."""
    records = session.exec(
        select(PushToken).where(
            PushToken.user_id == user_id,
            PushToken.token == token,
        )
    ).all()

    for record in records:
        session.delete(record)
    session.commit()

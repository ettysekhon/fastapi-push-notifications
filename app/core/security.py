from fastapi import HTTPException, Request, status

from app.core.config import settings


def require_api_key(request: Request) -> None:
    """Validate the X-API-Key header for server-to-server authentication."""
    if request.headers.get("X-API-Key") != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )

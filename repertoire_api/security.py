from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .models import AdminIdentity

bearer_scheme = HTTPBearer(auto_error=False)


def _metadata(user: Any) -> dict[str, Any]:
    value = getattr(user, "app_metadata", None)
    return value if isinstance(value, dict) else {}


def require_admin(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> AdminIdentity:
    if not credentials or credentials.scheme.casefold() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        response = request.app.state.database.auth.get_user(credentials.credentials)
        user = getattr(response, "user", None)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = str(getattr(user, "id", ""))
    email = getattr(user, "email", None)
    email_key = email.casefold() if isinstance(email, str) else None
    role = str(_metadata(user).get("role", "")).casefold()
    settings = request.app.state.settings

    is_allowed = (
        user_id in settings.admin_user_ids
        or (email_key is not None and email_key in settings.admin_emails)
        or role in {"admin", "streamer"}
    )
    if not is_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required",
        )

    return AdminIdentity(user_id=user_id, email=email)

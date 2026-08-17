from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from . import models
from .database import get_db
from .security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception
    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exception
    user = db.get(models.User, int(user_id))
    if user is None or not user.is_active:
        raise credentials_exception
    return user


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing role-based access control.

    Usage: `Depends(require_roles("admin", "manager"))`
    """

    def checker(current_user: models.User = Depends(get_current_user)) -> models.User:
        if current_user.role_name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Role '{current_user.role_name}' is not permitted to perform "
                    f"this action. Requires one of: {', '.join(allowed_roles)}."
                ),
            )
        return current_user

    return checker


def require_permission(code: str):
    """Finer-grained guard against the roles/permissions/role_permissions tables."""

    def checker(current_user: models.User = Depends(get_current_user)) -> models.User:
        codes = {p.code for p in current_user.role.permissions} if current_user.role else set()
        if code not in codes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {code}",
            )
        return current_user

    return checker

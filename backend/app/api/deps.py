from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import SupplierIQError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.repositories.user_repository import get_user_by_id

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise SupplierIQError("AUTHENTICATION_REQUIRED", "Authentication is required.", 401)
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("user_id")
    if not isinstance(user_id, int):
        raise SupplierIQError("INVALID_TOKEN", "Invalid authentication token.", 401)
    user = get_user_by_id(db, user_id)
    if not user or not user.is_active:
        raise SupplierIQError("AUTHENTICATION_REQUIRED", "Authentication is required.", 401)
    return user


def require_roles(*roles: str) -> Callable[[User], User]:
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise SupplierIQError("FORBIDDEN", "You do not have permission to perform this action.", 403)
        return user

    return dependency

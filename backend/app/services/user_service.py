from sqlalchemy.orm import Session

from app.core.exceptions import SupplierIQError
from app.models.user import User
from app.repositories.user_repository import count_active_admins, get_user_by_id, list_users
from app.schemas.user import UserCreate, UserListResponse, UserResponse, UserUpdate
from app.services.auth_service import create_user


def _to_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,  # type: ignore[arg-type]
        is_active=user.is_active,
    )


def get_users(db: Session, *, limit: int, offset: int) -> UserListResponse:
    users, total = list_users(db, limit=limit, offset=offset)
    return UserListResponse(items=[_to_response(user) for user in users], total=total, limit=limit, offset=offset)


def create_managed_user(db: Session, payload: UserCreate) -> UserResponse:
    user = create_user(
        db,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        role=payload.role,
        is_active=True,
    )
    db.commit()
    db.refresh(user)
    return _to_response(user)


def _ensure_not_last_active_admin(db: Session, user: User, payload: UserUpdate) -> None:
    if user.role != "admin" or not user.is_active:
        return
    target_role = payload.role if payload.role is not None else user.role
    target_active = payload.is_active if payload.is_active is not None else user.is_active
    if target_role == "admin" and target_active:
        return
    if count_active_admins(db) <= 1:
        raise SupplierIQError("LAST_ADMIN_REQUIRED", "At least one active admin user must remain.", 409)


def update_managed_user(db: Session, user_id: int, payload: UserUpdate) -> UserResponse:
    user = get_user_by_id(db, user_id)
    if not user:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "User was not found.", 404)
    _ensure_not_last_active_admin(db, user, payload)
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    return _to_response(user)

from sqlalchemy.orm import Session

from app.core.exceptions import SupplierIQError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import get_user_by_email
from app.schemas.auth import TokenResponse, UserOut


def normalize_email(email: str) -> str:
    return email.strip().lower()


def create_user(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str | None = None,
    role: str = "viewer",
    is_active: bool = True,
) -> User:
    normalized_email = normalize_email(email)
    if role not in {"admin", "analyst", "viewer"}:
        raise SupplierIQError("INVALID_ROLE", "Unsupported user role.")
    if get_user_by_email(db, normalized_email):
        raise SupplierIQError("USER_ALREADY_EXISTS", "A user with this email already exists.", 409)
    user = User(
        email=normalized_email,
        full_name=full_name,
        hashed_password=hash_password(password),
        role=role,
        is_active=is_active,
    )
    db.add(user)
    db.flush()
    return user


def ensure_user(db: Session, *, email: str, password: str, full_name: str | None = None, role: str = "viewer") -> User:
    normalized_email = normalize_email(email)
    user = get_user_by_email(db, normalized_email)
    if user:
        return user
    return create_user(db, email=normalized_email, password=password, full_name=full_name, role=role)


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = get_user_by_email(db, normalize_email(email))
    if not user or not verify_password(password, user.hashed_password):
        raise SupplierIQError("INVALID_CREDENTIALS", "Invalid email or password.", 401)
    if not user.is_active:
        raise SupplierIQError("USER_INACTIVE", "User account is inactive.", 403)
    return user


def issue_token_for_user(user: User) -> TokenResponse:
    token, expires_in = create_access_token(subject=user.email, claims={"user_id": user.id, "role": user.role})
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserOut(id=user.id, email=user.email, full_name=user.full_name, role=user.role, is_active=user.is_active),
    )

import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    encrypt_token,
    hash_password,
    verify_password,
)
from app.models.profile import CandidateProfile
from app.models.user import AccountStatus, ConnectedAccount, User, UserRole, UserSession
from app.schemas.auth import (
    GoogleOAuthRequest,
    LoginRequest,
    MessageResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    SessionResponse,
    TokenResponse,
    UserResponse,
    VerifyEmailRequest,
)
from app.services.audit import record_audit_log
from app.services.oauth import GoogleOAuthService, get_google_oauth_service
from app.worker import send_password_reset_email, send_verification_email

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_session_tokens(db: Session, user: User, request: Request) -> TokenResponse:
    settings = get_settings()
    access_token = create_access_token(subject=str(user.id), role=user.role)
    refresh_token, jti, expires_at = create_refresh_token(subject=str(user.id), role=user.role)

    session = UserSession(
        user_id=user.id,
        refresh_token_jti=jti,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
        expires_at=expires_at,
    )
    db.add(session)
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


def _dispatch_async_email(task, email: str, token: str) -> None:
    try:
        task.delay(email, token)
    except Exception as exc:  # pragma: no cover - broker optional in unit tests
        logger.debug("Async email dispatch skipped: %s", exc)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    normalized_email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    verification_token = secrets.token_urlsafe(32)
    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=UserRole.CANDIDATE.value,
        account_status=AccountStatus.ACTIVE.value,
        is_email_verified=False,
        email_verification_token=verification_token,
    )
    db.add(user)
    db.flush()

    profile = CandidateProfile(user_id=user.id, full_name=payload.full_name)
    db.add(profile)
    record_audit_log(
        db,
        user_id=user.id,
        action="user.register",
        resource_type="user",
        resource_id=user.id,
        details={"method": "email_password"},
    )
    tokens = _issue_session_tokens(db, user, request)
    _dispatch_async_email(send_verification_email, user.email, verification_token)
    return tokens


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()
    if (
        not user
        or not user.password_hash
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if user.account_status in (AccountStatus.SUSPENDED.value, AccountStatus.DELETED.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended or deleted",
        )

    record_audit_log(
        db,
        user_id=user.id,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        details={"method": "email_password"},
    )
    return _issue_session_tokens(db, user, request)


@router.post("/oauth/google", response_model=TokenResponse)
def google_oauth_login(
    payload: GoogleOAuthRequest,
    request: Request,
    db: Session = Depends(get_db),
    oauth_service: GoogleOAuthService = Depends(get_google_oauth_service),
):
    google_user = oauth_service.exchange_code(payload.code, payload.redirect_uri)
    normalized_email = google_user.email.lower().strip()

    connected = (
        db.query(ConnectedAccount)
        .filter(
            ConnectedAccount.provider == "google",
            ConnectedAccount.provider_account_id == google_user.sub,
        )
        .first()
    )

    if connected:
        user = db.query(User).filter(User.id == connected.user_id).first()
        connected.encrypted_token_reference = encrypt_token(google_user.access_token)
    else:
        user = db.query(User).filter(User.email == normalized_email).first()
        if not user:
            user = User(
                email=normalized_email,
                password_hash=None,
                full_name=google_user.name,
                role=UserRole.CANDIDATE.value,
                account_status=AccountStatus.ACTIVE.value,
                is_email_verified=google_user.email_verified,
            )
            db.add(user)
            db.flush()
            db.add(CandidateProfile(user_id=user.id, full_name=google_user.name))
        elif google_user.email_verified and not user.is_email_verified:
            user.is_email_verified = True

        connected = ConnectedAccount(
            user_id=user.id,
            provider="google",
            provider_account_id=google_user.sub,
            encrypted_token_reference=encrypt_token(google_user.access_token),
        )
        db.add(connected)

    inactive_statuses = (AccountStatus.SUSPENDED.value, AccountStatus.DELETED.value)
    if not user or user.account_status in inactive_statuses:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended or deleted",
        )

    record_audit_log(
        db,
        user_id=user.id,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        details={"method": "google_oauth"},
    )
    return _issue_session_tokens(db, user, request)


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    try:
        decoded = decode_token(payload.refresh_token)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        ) from exc

    if decoded.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    jti = decoded.get("jti")
    sub = decoded.get("sub")
    if not jti or not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token payload",
        )

    session = db.query(UserSession).filter(UserSession.refresh_token_jti == jti).first()
    if not session or session.is_revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked",
        )

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired",
        )

    user = db.query(User).filter(User.id == uuid.UUID(sub)).first()
    inactive_statuses = (AccountStatus.SUSPENDED.value, AccountStatus.DELETED.value)
    if not user or user.account_status in inactive_statuses:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable",
        )

    # Rotate refresh token
    session.is_revoked = True
    return _issue_session_tokens(db, user, request)


@router.post("/logout", response_model=MessageResponse)
def logout(
    payload: RefreshRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload and payload.refresh_token:
        try:
            decoded = decode_token(payload.refresh_token)
            jti = decoded.get("jti")
            if jti:
                session = (
                    db.query(UserSession)
                    .filter(
                        UserSession.refresh_token_jti == jti,
                        UserSession.user_id == current_user.id,
                    )
                    .first()
                )
                if session:
                    session.is_revoked = True
        except jwt.PyJWTError:
            pass
    else:
        (
            db.query(UserSession)
            .filter(UserSession.user_id == current_user.id, UserSession.is_revoked.is_(False))
            .update({"is_revoked": True})
        )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="user.logout",
        resource_type="user",
        resource_id=current_user.id,
    )
    db.commit()
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.get("/sessions", response_model=list[SessionResponse])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(UserSession)
        .filter(UserSession.user_id == current_user.id)
        .order_by(UserSession.created_at.desc())
        .all()
    )
    return [SessionResponse.model_validate(s) for s in sessions]


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
def revoke_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(UserSession)
        .filter(UserSession.id == session_id, UserSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    session.is_revoked = True
    db.commit()
    return MessageResponse(message="Session revoked")


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter(User.email_verification_token == payload.token)
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token",
        )
    user.is_email_verified = True
    user.account_status = AccountStatus.ACTIVE.value
    user.email_verification_token = None
    record_audit_log(
        db,
        user_id=user.id,
        action="user.email_verified",
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
    return MessageResponse(message="Email verified successfully")


@router.post("/password-reset/request", response_model=MessageResponse)
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()
    if user:
        token = secrets.token_urlsafe(32)
        user.password_reset_token = token
        user.password_reset_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
        _dispatch_async_email(send_password_reset_email, user.email, token)
    return MessageResponse(
        message="If an account exists for that email, reset instructions were sent"
    )


@router.post("/password-reset/confirm", response_model=MessageResponse)
def confirm_password_reset(payload: PasswordResetConfirmRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.password_reset_token == payload.token).first()
    if not user or not user.password_reset_expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token",
        )
    expires_at = user.password_reset_expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token has expired",
        )

    user.password_hash = hash_password(payload.new_password)
    user.password_reset_token = None
    user.password_reset_expires_at = None
    (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.is_revoked.is_(False))
        .update({"is_revoked": True})
    )
    record_audit_log(
        db,
        user_id=user.id,
        action="user.password_reset",
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
    return MessageResponse(message="Password has been reset successfully")

"""Authentication and Gmail OTP password-reset routes."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.domain import PasswordResetOTP, User
from app.schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordRequestOut,
    LoginRequest,
    MessageOut,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserOut,
    VerifyOtpOut,
    VerifyOtpRequest,
)
from app.services.audit_service import log_audit_event
from app.services.email_service import (
    EmailDeliveryError,
    generate_otp_code,
    generate_otp_salt,
    hash_otp,
    send_gmail_otp,
    verify_otp_hash,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_active_otp_or_raise(
    db: Session,
    email: str,
    otp_code: str,
    max_attempts: int,
) -> PasswordResetOTP:
    record = (
        db.query(PasswordResetOTP)
        .filter(
            PasswordResetOTP.email == email,
            PasswordResetOTP.is_used.is_(False),
        )
        .order_by(PasswordResetOTP.created_at.desc())
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=400,
            detail="No active OTP found for this Gmail address. Please request a new OTP.",
        )

    now = datetime.now(timezone.utc)
    if _ensure_utc(record.expires_at) < now:
        record.is_used = True
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="This OTP has expired. Please request a new OTP.",
        )

    if record.attempts >= max_attempts:
        record.is_used = True
        db.commit()
        raise HTTPException(
            status_code=429,
            detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
        )

    if not verify_otp_hash(otp_code, record.salt, record.otp_hash):
        record.attempts += 1
        remaining = max(0, max_attempts - record.attempts)
        if record.attempts >= max_attempts:
            record.is_used = True
        db.commit()
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid OTP code. {remaining} attempt(s) remaining."
                if remaining > 0
                else "Invalid OTP code. Maximum attempts reached; please request a new OTP."
            ),
        )

    return record


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")

    token = create_access_token(subject=user.id, role=user.role)
    log_audit_event(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        user=user,
        details={"role": user.role},
        ip_address=client_ip(request),
    )
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role="analyst",
        department=payload.department.strip() or "Operations",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, role=user.role)
    log_audit_event(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        user=user,
        ip_address=client_ip(request),
    )
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.post("/forgot-password/request-otp", response_model=ForgotPasswordRequestOut)
def request_password_reset_otp(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Generate and email a 6-digit password reset OTP to a registered Gmail ID."""
    settings = get_settings()
    email = payload.email
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=404,
            detail="No active account found with this Gmail ID. Please check the address or create an account.",
        )

    # Enforce 30-second cooldown between OTP requests for the same user
    latest = (
        db.query(PasswordResetOTP)
        .filter(PasswordResetOTP.user_id == user.id, PasswordResetOTP.is_used.is_(False))
        .order_by(PasswordResetOTP.created_at.desc())
        .first()
    )
    now = datetime.now(timezone.utc)
    if latest and (now - _ensure_utc(latest.created_at)).total_seconds() < 30:
        raise HTTPException(
            status_code=429,
            detail="Please wait at least 30 seconds before requesting another OTP.",
        )

    # Invalidate any previously issued unused OTPs for this user
    db.query(PasswordResetOTP).filter(
        PasswordResetOTP.user_id == user.id,
        PasswordResetOTP.is_used.is_(False),
    ).update({"is_used": True}, synchronize_session=False)

    otp_code = generate_otp_code()
    salt = generate_otp_salt()
    expires_at = now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)

    otp_row = PasswordResetOTP(
        user_id=user.id,
        email=email,
        salt=salt,
        otp_hash=hash_otp(otp_code, salt),
        attempts=0,
        is_used=False,
        expires_at=expires_at,
    )
    db.add(otp_row)
    db.commit()

    try:
        delivery_mode = send_gmail_otp(email, otp_code, user.full_name)
    except EmailDeliveryError as exc:
        otp_row.is_used = True
        db.commit()
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    log_audit_event(
        db,
        action="auth.password_reset_otp_requested",
        resource_type="user",
        resource_id=user.id,
        user=user,
        details={"delivery_mode": delivery_mode},
        ip_address=client_ip(request),
    )

    if delivery_mode == "smtp_gmail":
        return ForgotPasswordRequestOut(
            message=f"A 6-digit OTP has been sent to {email}.",
            delivery_mode="smtp_gmail",
            expires_in_minutes=settings.OTP_EXPIRE_MINUTES,
            dev_otp=None,
        )

    return ForgotPasswordRequestOut(
        message=(
            "Gmail SMTP is not configured in backend/.env. Use the development OTP preview below "
            "or configure SMTP_USER and SMTP_PASSWORD (Gmail App Password) for real Gmail delivery."
        ),
        delivery_mode="development_preview",
        expires_in_minutes=settings.OTP_EXPIRE_MINUTES,
        dev_otp=otp_code,
    )


@router.post("/forgot-password/verify-otp", response_model=VerifyOtpOut)
def verify_password_reset_otp(
    payload: VerifyOtpRequest,
    db: Session = Depends(get_db),
):
    """Verify a 6-digit OTP without consuming it yet so the user can enter a new password."""
    settings = get_settings()
    _validate_active_otp_or_raise(
        db=db,
        email=payload.email,
        otp_code=payload.otp,
        max_attempts=settings.OTP_MAX_ATTEMPTS,
    )
    return VerifyOtpOut(valid=True, message="OTP verified. Enter your new password.")


@router.post("/forgot-password/reset", response_model=MessageOut)
def reset_password_with_otp(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Verify OTP and atomically reset the user's password."""
    settings = get_settings()
    otp_row = _validate_active_otp_or_raise(
        db=db,
        email=payload.email,
        otp_code=payload.otp,
        max_attempts=settings.OTP_MAX_ATTEMPTS,
    )

    user = db.query(User).filter(User.id == otp_row.user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User account not found or inactive.")

    user.hashed_password = hash_password(payload.new_password)
    otp_row.is_used = True
    db.commit()

    log_audit_event(
        db,
        action="auth.password_reset_completed",
        resource_type="user",
        resource_id=user.id,
        user=user,
        ip_address=client_ip(request),
    )
    return MessageOut(message="Password updated successfully. You may now sign in with your new password.")

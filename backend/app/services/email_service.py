"""OTP generation, hashing, Gmail validation, and SMTP email delivery service."""

from email.message import EmailMessage
import hashlib
import hmac
import re
import secrets
import smtplib

from app.core.config import get_settings
from app.core.logging import logger

_GMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@(gmail\.com|googlemail\.com)$", re.IGNORECASE)


class EmailDeliveryError(RuntimeError):
    """Raised when Gmail SMTP delivery fails or is unavailable in non-development mode."""


def is_valid_gmail(email: str) -> bool:
    """Validate that an email address is a valid Gmail ID (@gmail.com or @googlemail.com)."""
    return bool(_GMAIL_RE.match((email or "").strip()))


def generate_otp_code() -> str:
    """Generate a cryptographically random 6-digit numeric OTP."""
    return f"{secrets.randbelow(1_000_000):06d}"


def generate_otp_salt() -> str:
    """Generate a random hex salt for hashing an OTP."""
    return secrets.token_hex(16)


def hash_otp(otp_code: str, salt: str) -> str:
    """Compute SHA-256 hash of salted OTP code."""
    return hashlib.sha256(f"{salt}:{otp_code.strip()}".encode("utf-8")).hexdigest()


def verify_otp_hash(otp_code: str, salt: str, expected_hash: str) -> bool:
    """Constant-time verification of OTP code against stored salted hash."""
    candidate = hash_otp(otp_code, salt)
    return hmac.compare_digest(candidate, expected_hash)


def send_gmail_otp(to_email: str, otp_code: str, recipient_name: str = "") -> str:
    """
    Send a 6-digit password-reset OTP to a Gmail address via Gmail SMTP (STARTTLS).

    Returns:
        'smtp_gmail' when sent over SMTP.
        'development_preview' when SMTP credentials are not configured in development mode.
    """
    settings = get_settings()
    if not settings.is_smtp_configured:
        if settings.APP_ENV.lower() == "development" or settings.OTP_ALLOW_PREVIEW_WHEN_SMTP_UNCONFIGURED:
            logger.warning(
                "SMTP_USER/SMTP_PASSWORD not configured; returning development_preview OTP for %s.",
                to_email,
            )
            return "development_preview"
        raise EmailDeliveryError(
            "Gmail SMTP credentials (SMTP_USER and SMTP_PASSWORD) are not configured on the backend."
        )

    sender = (settings.SMTP_FROM_EMAIL or settings.SMTP_USER).strip()
    greeting = f"Hello {recipient_name}," if recipient_name else "Hello,"

    msg = EmailMessage()
    msg["Subject"] = "VOICEBRIDGE Password Reset OTP"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        f"{greeting}\n\n"
        f"Your VOICEBRIDGE one-time verification code (OTP) is:\n\n"
        f"    {otp_code}\n\n"
        f"This code expires in {settings.OTP_EXPIRE_MINUTES} minutes and can only be used once.\n"
        "If you did not request a password reset, you may safely ignore this email.\n\n"
        "— VOICEBRIDGE Institutional Audio Intelligence"
    )

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings.SMTP_USER.strip(), settings.SMTP_PASSWORD.strip())
            server.send_message(msg)
        logger.info("Sent password-reset OTP email via Gmail SMTP to %s", to_email)
        return "smtp_gmail"
    except Exception as exc:
        logger.error("Failed to send Gmail OTP via SMTP to %s: %s", to_email, exc)
        raise EmailDeliveryError(
            f"Unable to deliver OTP via Gmail SMTP ({settings.SMTP_HOST}:{settings.SMTP_PORT}): {exc}"
        ) from exc

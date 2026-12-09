"""Authentication, registration, and Gmail OTP password-reset schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.services.email_service import is_valid_gmail

UserRole = Literal["admin", "investigator", "analyst", "reviewer"]


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=4, max_length=128)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    department: str = Field(default="Operations", max_length=120)


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    department: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=11, max_length=255)

    @field_validator("email")
    @classmethod
    def validate_gmail_id(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not is_valid_gmail(cleaned):
            raise ValueError("Please enter a valid Gmail address (@gmail.com or @googlemail.com).")
        return cleaned


class ForgotPasswordRequestOut(BaseModel):
    message: str
    delivery_mode: Literal["smtp_gmail", "development_preview"]
    expires_in_minutes: int
    dev_otp: Optional[str] = None


class VerifyOtpRequest(BaseModel):
    email: str = Field(..., min_length=11, max_length=255)
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")

    @field_validator("email")
    @classmethod
    def validate_gmail_id(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not is_valid_gmail(cleaned):
            raise ValueError("Please enter a valid Gmail address (@gmail.com or @googlemail.com).")
        return cleaned


class VerifyOtpOut(BaseModel):
    valid: bool
    message: str


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., min_length=11, max_length=255)
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_gmail_id(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not is_valid_gmail(cleaned):
            raise ValueError("Please enter a valid Gmail address (@gmail.com or @googlemail.com).")
        return cleaned


class MessageOut(BaseModel):
    message: str

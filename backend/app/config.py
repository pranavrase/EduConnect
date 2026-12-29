import re
from pathlib import Path

from pydantic import EmailStr, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PERIOD_FORMAT = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]-([01][0-9]|2[0-3]):[0-5][0-9]")
BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Values come from environment variables or backend/.env."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str
    test_database_url: str | None = None
    # No default on purpose: the app must not start with a guessable key.
    secret_key: str = Field(min_length=32)
    access_token_minutes: int = 60
    cors_origins: list[str] = ["http://localhost:5173"]
    college_name: str = "EduConnect Demo College"  # printed on fee receipts
    # Students below this attendance percentage get a warning.
    attendance_minimum: int = Field(default=75, ge=1, le=99)
    # When each period of the college day starts and ends, in order.
    period_times: list[str] = Field(
        default=[
            "09:00-09:50",
            "09:50-10:40",
            "11:00-11:50",
            "11:50-12:40",
            "13:30-14:20",
            "14:20-15:10",
            "15:10-16:00",
        ],
        min_length=1,
        max_length=10,
    )
    demo_password: str | None = None
    admin_email: EmailStr = "admin@educonnect.demo"  # used when the seed creates the admin
    # Email for "Forgot password". Without a user, password and sender it stays off.
    smtp_host: str = "smtp-relay.brevo.com"
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    mail_from: str | None = None
    frontend_url: str = "http://localhost:5173"  # where the link in the email leads

    @field_validator("period_times")
    @classmethod
    def check_period_times(cls, times: list[str]) -> list[str]:
        previous_end = "00:00"
        for time in times:
            if not PERIOD_FORMAT.fullmatch(time):
                raise ValueError(f'"{time}" must look like "09:00-09:50"')
            start, end = time.split("-")
            if not previous_end <= start < end:
                raise ValueError(f'"{time}" must start after the period before it')
            previous_end = end
        return times


settings = Settings()

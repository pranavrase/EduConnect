"""Sends email through an SMTP server, such as Brevo."""

import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger("uvicorn.error")
TIMEOUT_SECONDS = 15


def is_ready() -> bool:
    return bool(settings.smtp_user and settings.smtp_password and settings.mail_from)


def send(to: str, subject: str, text: str) -> None:
    """Send one plain text email. Raises an error if the server refuses it."""
    message = EmailMessage()
    message["From"] = f"EduConnect <{settings.mail_from}>"
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)

    # Both ways are encrypted: port 465 from the start, the others with STARTTLS.
    context = ssl.create_default_context()
    address = (settings.smtp_host, settings.smtp_port)
    if settings.smtp_port == 465:
        server = smtplib.SMTP_SSL(*address, timeout=TIMEOUT_SECONDS, context=context)
    else:
        server = smtplib.SMTP(*address, timeout=TIMEOUT_SECONDS)
    with server:
        if settings.smtp_port != 465:
            server.starttls(context=context)
        server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(message)


def send_in_background(to: str, subject: str, text: str) -> None:
    """For background tasks: nobody waits for the answer, so log a failure."""
    try:
        send(to, subject, text)
    except (OSError, smtplib.SMTPException) as error:
        # Only the kind of error: the full text can contain the person's address.
        logger.error("An email could not be sent: %s", type(error).__name__)

"""Check the email settings in .env by sending one email.

Run from the backend folder:  python -m scripts.send_test_email you@example.com
"""

import smtplib
import sys

from app import mail


def main() -> None:
    if len(sys.argv) != 2 or "@" not in sys.argv[1]:
        sys.exit("Usage: python -m scripts.send_test_email you@example.com")
    if not mail.is_ready():
        sys.exit("Fill in SMTP_USER, SMTP_PASSWORD and MAIL_FROM in backend/.env first.")
    try:
        mail.send(sys.argv[1], "EduConnect test email", "Your EduConnect email settings work.")
    except smtplib.SMTPAuthenticationError:
        sys.exit("The mail server refused the login. Check SMTP_USER and SMTP_PASSWORD.")
    except (OSError, smtplib.SMTPException) as error:
        sys.exit(f"The email could not be sent: {error}")
    print("The mail server accepted the email. Check the inbox and the spam folder.")


if __name__ == "__main__":
    main()

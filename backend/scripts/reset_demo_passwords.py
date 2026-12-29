"""Give the demo accounts the DEMO_PASSWORD that is in .env now.

Changing .env alone does not change accounts that already exist.

Run from the backend folder:  python -m scripts.reset_demo_passwords
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import User
from app.security import set_password


def reset_passwords(db: Session) -> int:
    users = db.scalars(select(User).where(User.email.endswith("@educonnect.demo"))).all()
    for user in users:
        set_password(user, settings.demo_password)
    return len(users)


def main() -> None:
    with SessionLocal() as db:
        count = reset_passwords(db)
        db.commit()
    print(f"Password updated for {count} demo accounts.")


if __name__ == "__main__":
    main()

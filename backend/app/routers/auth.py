from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app import mail
from app.config import settings
from app.deps import CurrentUser, DbSession
from app.models import Faculty, Student, User
from app.schemas import (
    ForgotPassword,
    LoginResponse,
    PasswordChange,
    PasswordReset,
    ProfileOut,
    UserOut,
)
from app.security import (
    DUMMY_HASH,
    RESET_MINUTES,
    create_access_token,
    create_reset_token,
    read_reset_token,
    set_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Login"])

# One reset email per account in this time
RESET_WAIT = timedelta(minutes=5)


def login_response(user: User) -> LoginResponse:
    return LoginResponse(
        access_token=create_access_token(user), user=UserOut.model_validate(user)
    )


def find_account(db: Session, name: str) -> User | None:
    """The user with this email, roll number or employee code"""
    if "@" in name:
        return db.scalar(select(User).where(User.email == name.lower()))
    code = name.upper()
    users = db.scalars(
        select(User)
        .outerjoin(Student, Student.user_id == User.id)
        .outerjoin(Faculty, Faculty.user_id == User.id)
        .where(or_(Student.roll_number == code, Faculty.employee_code == code))
        .limit(2)
    ).all()
    # A roll number could be the same as an employee code. Those two people
    # log in with their email, as the code does not tell which one it is.
    return users[0] if len(users) == 1 else None


@router.post("/login", response_model=LoginResponse)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    """Log in with an email, roll number or employee code and a password."""
    user = find_account(db, form.username.strip())
    password_ok = verify_password(
        form.password, user.hashed_password if user else DUMMY_HASH
    )
    if user is None or not password_ok or not user.is_active:
        # Same message in every case, so it gives no hints to an attacker.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect login or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return login_response(user)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    """Return the logged-in user."""
    return user


@router.get("/profile", response_model=ProfileOut)
def profile(user: CurrentUser, db: DbSession):
    """The logged-in user with their student or faculty details."""
    return {
        "user": user,
        "mobile": user.mobile,
        "student": db.scalar(select(Student).where(Student.user_id == user.id)),
        "faculty": db.scalar(select(Faculty).where(Faculty.user_id == user.id)),
    }


@router.post("/change-password")
def change_password(data: PasswordChange, user: CurrentUser, db: DbSession) -> LoginResponse:
    """Change the user's own password.

    Every older token stops working, so this returns a new one for this device.
    """
    # 400 and not 401: the login itself is still valid.
    if not verify_password(data.current_password, user.hashed_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your current password is not correct")
    if data.new_password == data.current_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose a password you are not using now")
    set_password(user, data.new_password)
    db.commit()
    return login_response(user)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(data: ForgotPassword, tasks: BackgroundTasks, db: DbSession) -> None:
    """Email a link to choose a new password.

    The answer is the same whether the account exists or not, and the email is
    sent after the answer, so neither the text nor the time gives a hint.
    """
    if not mail.is_ready():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Password reset by email is not set up yet"
        )
    user = find_account(db, data.username)
    if user is None or not user.is_active:
        return
    # Check and save in one statement, so two requests at once send one email.
    allowed = db.execute(
        update(User)
        .where(
            User.id == user.id,
            or_(
                User.reset_requested_at.is_(None),
                User.reset_requested_at < func.now() - RESET_WAIT,
            ),
        )
        .values(reset_requested_at=func.now())
        .execution_options(synchronize_session=False)
    ).rowcount
    db.commit()
    if not allowed:
        return
    # After the # the browser keeps the token to itself, so it is not in server logs.
    link = f"{settings.frontend_url.rstrip('/')}/reset-password#{create_reset_token(user)}"
    tasks.add_task(
        mail.send_in_background,
        user.email,
        "Choose a new EduConnect password",
        f"Hello {user.full_name},\n\n"
        f"Open this link to choose a new password:\n\n{link}\n\n"
        f"It works once and for {RESET_MINUTES} minutes. If you did not ask for this, "
        "ignore this email. Your password stays the same.\n",
    )


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(data: PasswordReset, db: DbSession) -> None:
    """Set a new password with the token from the email."""
    user_id, version = read_reset_token(data.token) or (None, None)
    # The lock makes a second use of the same link wait, and then fail.
    user = db.get(User, user_id, with_for_update=True) if user_id is not None else None
    if user is None or not user.is_active or user.token_version != version:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "This link is no longer valid. Ask for a new one.",
        )
    set_password(user, data.new_password)
    db.commit()

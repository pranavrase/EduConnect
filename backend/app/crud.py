"""Helpers shared by the routers."""

from typing import TypeVar

from fastapi import HTTPException, status
from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base
from app.models import SubjectAssignment

ModelT = TypeVar("ModelT", bound=Base)


def get_or_404(db: Session, model: type[ModelT], item_id: int) -> ModelT:
    item = db.get(model, item_id)
    if item is None:
        name = "Class" if model is SubjectAssignment else model.__name__
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{name} not found")
    return item


def save(db: Session, *, duplicate: str = "Already exists", in_use: str = "Still in use") -> None:
    """Commit, turning a broken database rule into a clear 409 message.

    The database does the checking, so two requests arriving at the same
    moment cannot both slip past it.
    """
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        message = duplicate if isinstance(error.orig, UniqueViolation) else in_use
        raise HTTPException(status.HTTP_409_CONFLICT, message) from error

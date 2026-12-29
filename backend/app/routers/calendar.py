"""The academic calendar: holidays, exam weeks and college events.

The admin keeps it, and everyone who is logged in can read it.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select

from app.academic import current_academic_year, year_dates
from app.crud import get_or_404, save
from app.deps import CurrentUser, DbSession, require_roles
from app.models import CalendarEvent, Role
from app.schemas import AcademicYear, CalendarEventIn, CalendarEventOut, Id

router = APIRouter(prefix="/calendar", tags=["Calendar"])
admin_only = Depends(require_roles(Role.ADMIN))

UPCOMING = 5
IN_ORDER = (CalendarEvent.starts_on, CalendarEvent.ends_on, CalendarEvent.id)


@router.get("", response_model=list[CalendarEventOut])
def list_events(
    db: DbSession, user: CurrentUser, year: Annotated[AcademicYear | None, Query()] = None
):
    """The events of one academic year, also those that only partly fall in it."""
    first, last = year_dates(year or current_academic_year())
    return db.scalars(
        select(CalendarEvent)
        .where(CalendarEvent.ends_on >= first, CalendarEvent.starts_on <= last)
        .order_by(*IN_ORDER)
    ).all()


@router.get("/upcoming", response_model=list[CalendarEventOut])
def upcoming_events(db: DbSession, user: CurrentUser):
    """What is on today and the next few events, for the dashboards."""
    return db.scalars(
        select(CalendarEvent)
        .where(CalendarEvent.ends_on >= date.today())
        .order_by(*IN_ORDER)
        .limit(UPCOMING)
    ).all()


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[admin_only],
    response_model=CalendarEventOut,
)
def create_event(data: CalendarEventIn, db: DbSession):
    event = CalendarEvent(**data.model_dump())
    db.add(event)
    save(db)
    return event


@router.put("/{event_id}", dependencies=[admin_only], response_model=CalendarEventOut)
def update_event(event_id: Id, data: CalendarEventIn, db: DbSession):
    event = get_or_404(db, CalendarEvent, event_id)
    for name, value in data.model_dump().items():
        setattr(event, name, value)
    save(db)
    return event


@router.delete(
    "/{event_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[admin_only]
)
def delete_event(event_id: Id, db: DbSession) -> None:
    db.delete(get_or_404(db, CalendarEvent, event_id))
    save(db)

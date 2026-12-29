"""Showing lists by department, year of study or semester. A year has two semesters."""

from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy import ColumnElement, Select, and_, select, true
from sqlalchemy.orm import Session

from app.models import Course, Semester
from app.schemas import Id


class SemesterChoice:
    """The optional `year`, `semester` and `department_id` of a list, from the URL"""

    def __init__(
        self,
        year: Annotated[int | None, Query(ge=1, le=6)] = None,
        semester: Annotated[int | None, Query(ge=1, le=12)] = None,
        department_id: Id | None = None,
    ):
        self.year = year
        self.semester = semester
        self.department_id = department_id

    @property
    def condition(self) -> ColumnElement[bool]:
        """For a query that joins Semester"""
        conditions = [true()]
        if self.year is not None:
            conditions.append(Semester.number.in_([2 * self.year - 1, 2 * self.year]))
        if self.semester is not None:
            conditions.append(Semester.number == self.semester)
        if self.department_id is not None:
            courses = select(Course.id).where(Course.department_id == self.department_id)
            conditions.append(Semester.course_id.in_(courses))
        return and_(*conditions)


Semesters = Annotated[SemesterChoice, Depends()]


def semester_numbers(db: Session, query: Select) -> list[int]:
    """The semesters that occur in a list, so that a page offers only those"""
    return sorted(db.scalars(query.order_by(None).with_only_columns(Semester.number).distinct()))

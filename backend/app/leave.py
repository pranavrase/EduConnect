"""Approved leave and attendance.

Leave is not copied into the attendance. It is looked up whenever attendance is
counted, so a late approval, or taking one back, is right everywhere at once.
"""

from datetime import date

from sqlalchemy import and_, exists, select
from sqlalchemy.orm import Session, aliased

from app.models import (
    AttendanceRecord,
    ClassSession,
    Enrollment,
    LeaveRequest,
    RequestStatus,
)

# Own names for these tables, so that a query which also joins them is not affected.
_enrollment, _session = aliased(Enrollment), aliased(ClassSession)

# Absent during approved leave. Someone who came to class anyway was present.
on_leave = and_(
    AttendanceRecord.present.is_(False),
    exists()
    .where(
        _enrollment.id == AttendanceRecord.enrollment_id,
        _session.id == AttendanceRecord.session_id,
        LeaveRequest.student_id == _enrollment.student_id,
        LeaveRequest.status == RequestStatus.APPROVED,
        _session.date.between(LeaveRequest.starts_on, LeaveRequest.ends_on),
    )
    .correlate(AttendanceRecord),
)


def enrollments_on_leave(db: Session, assignment_id: int, day: date) -> list[int]:
    """Who of a class has approved leave on this day"""
    return list(
        db.scalars(
            select(Enrollment.id)
            .where(
                Enrollment.assignment_id == assignment_id,
                exists().where(
                    LeaveRequest.student_id == Enrollment.student_id,
                    LeaveRequest.status == RequestStatus.APPROVED,
                    LeaveRequest.starts_on <= day,
                    LeaveRequest.ends_on >= day,
                ),
            )
            .order_by(Enrollment.id)
        )
    )

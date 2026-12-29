"""The rules of the exam form: which papers a student may write, and what
stands in the way of approval."""

from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.attendance import attendance_stats
from app.config import settings
from app.models import (
    AttendanceRecord,
    Enrollment,
    Exam,
    ExamPaper,
    StudentFee,
    Subject,
    SubjectAssignment,
)
from app.receipts import rupees
from app.routers.attendance import attended_count, held_count
from app.routers.fees import student_fees
from app.routers.results import load_results, load_scores


def subjects_to_write(db: Session, exam: Exam, student_id: int) -> dict[int, bool]:
    """Return {subject id: is it a backlog?} for everything the student can write.

    Regular: classes of the exam's year whose results are not published yet.
    Backlog: subjects failed in published results and not passed since.
    """
    rows = db.execute(
        select(
            Enrollment.id,
            SubjectAssignment.subject_id,
            SubjectAssignment.academic_year,
            SubjectAssignment.results_published,
        )
        .join(Enrollment.assignment)
        .where(Enrollment.student_id == student_id)
    ).all()
    published = [row.id for row in rows if row.results_published]
    results = load_results(db, published, load_scores(db, published))
    regular, passed, failed = set(), set(), set()
    for row in rows:
        if not row.results_published:
            if row.academic_year == exam.academic_year:
                regular.add(row.subject_id)
        elif result := results[row.id]:
            (passed if result.passed else failed).add(row.subject_id)
    return {
        **dict.fromkeys(failed - passed, True),
        **dict.fromkeys(regular - passed, False),
    }


def find_issues(db: Session, exam: Exam, regular: dict[int, set[int]]) -> dict[int, list[str]]:
    """What stands in the way of approval, for many students at once.

    `regular` is {student id: subject ids}. Backlog subjects are left out,
    because their attendance was settled when they were first taken.
    """
    issues: dict[int, list[str]] = defaultdict(list)
    minimum = settings.attendance_minimum
    attendance = db.execute(
        select(Enrollment.student_id, Subject.id, Subject.name, attended_count, held_count)
        .join(Enrollment.assignment)
        .join(SubjectAssignment.subject)
        .join(AttendanceRecord, AttendanceRecord.enrollment_id == Enrollment.id)
        .where(
            Enrollment.student_id.in_(regular),
            SubjectAssignment.academic_year == exam.academic_year,
        )
        .group_by(Enrollment.id, Subject.id)
        .order_by(Subject.code)
    )
    for student_id, subject_id, name, attended, held in attendance:
        stats = attendance_stats(attended, held, minimum)
        if subject_id in regular[student_id] and stats.is_low:
            issues[student_id].append(
                f"Attendance in {name} is {stats.percentage}%, below {minimum}%"
            )

    overdue: dict[int, Decimal] = defaultdict(Decimal)
    fees = student_fees(db, StudentFee.student_id.in_(regular))
    owners = dict(
        db.execute(
            select(StudentFee.id, StudentFee.student_id).where(StudentFee.student_id.in_(regular))
        ).all()
    )
    for fee in fees:
        if fee.status == "overdue":
            overdue[owners[fee.id]] += fee.balance
    for student_id, amount in overdue.items():
        issues[student_id].append(f"Overdue fees: {rupees(amount)}")
    return issues


def find_overlap(papers: Iterable[ExamPaper]) -> tuple[ExamPaper, ExamPaper] | None:
    """Two papers that are at the same time, if there are any"""
    papers = sorted(papers, key=lambda paper: (paper.date, paper.starts_at))
    return next(((a, b) for a, b in zip(papers, papers[1:]) if a.overlaps(b)), None)

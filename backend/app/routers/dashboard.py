"""The first page of each role: key numbers for the current academic year."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import ColumnElement, extract, func, select
from sqlalchemy.orm import Session

from app.academic import current_academic_year, year_dates
from app.attendance import attendance_stats
from app.config import settings
from app.deps import DbSession, require_roles
from app.models import (
    AccountRequest,
    AttendanceRecord,
    BonafideRequest,
    BonafideStatus,
    CertificateKind,
    ClassSession,
    Course,
    Enrollment,
    Faculty,
    FeeStructure,
    Payment,
    RequestStatus,
    Role,
    Semester,
    Student,
    StudentFee,
    Subject,
    SubjectAssignment,
    User,
)
from app.routers.attendance import attended_count, held_count, my_attendance_rows
from app.routers.classes import assignment_query
from app.routers.fees import paid_totals, student_fees
from app.routers.results import load_results, load_scores, student_results
from app.schemas import (
    AdminDashboard,
    AdminSemester,
    ClassSummary,
    CourseBrief,
    CourseCount,
    DepartmentOut,
    FacultyDashboard,
    HodDashboard,
    HodSemester,
    LowAttendance,
    MonthTotal,
    ReceptionDashboard,
    StudentDashboard,
    SubjectAttendance,
    SubjectBrief,
    SubjectTotal,
)
from app.semesters import Semesters

router = APIRouter(prefix="/dashboard", tags=["Dashboards"])

MINIMUM = settings.attendance_minimum
ZERO = Decimal(0)
MONTHS_SHOWN = 6
LOW_STUDENTS_SHOWN = 20


def percentage(attended: int, held: int) -> float | None:
    return attendance_stats(attended, held, MINIMUM).percentage


def students_by_semester(db: Session, *conditions: ColumnElement[bool]) -> dict[int, int]:
    """{semester number: active students in it now}"""
    return dict(
        db.execute(
            select(Semester.number, func.count(Student.id))
            .join(Student, Student.semester_id == Semester.id)
            .join(Student.user)
            .join(Semester.course)
            .where(User.is_active, *conditions)
            .group_by(Semester.number)
        ).all()
    )


# --- Admin ---


def last_months(count: int) -> list[date]:
    """The first day of this month and of the months before it, oldest first."""
    today = date.today()
    months = [today.year * 12 + today.month - 1 - back for back in range(count)]
    return [date(month // 12, month % 12 + 1, 1) for month in reversed(months)]


def collected_by_month(db: Session) -> list[MonthTotal]:
    months = last_months(MONTHS_SHOWN)
    year, month = extract("year", Payment.paid_on), extract("month", Payment.paid_on)
    totals = {
        date(int(y), int(m), 1): total
        for y, m, total in db.execute(
            select(year, month, func.sum(Payment.amount))
            .where(Payment.paid_on >= months[0], Payment.reversed_at.is_(None))
            .group_by(year, month)
        )
    }
    return [MonthTotal(month=m, amount=totals.get(m, ZERO)) for m in months]


@router.get("/admin", dependencies=[Depends(require_roles(Role.ADMIN))])
def admin_dashboard(db: DbSession) -> AdminDashboard:
    year = current_academic_year()
    by_course = db.execute(
        select(Course, func.count(Student.id))
        .join(Semester, Semester.course_id == Course.id)
        .join(Student, Student.semester_id == Semester.id)
        .join(Student.user)
        .where(User.is_active)
        .group_by(Course.id)
        .order_by(func.count(Student.id).desc(), Course.code)
    ).all()
    class_rows = db.execute(
        select(
            Semester.number,
            func.count(SubjectAssignment.id),
            func.count(SubjectAssignment.id).filter(SubjectAssignment.results_published),
        )
        .join(SubjectAssignment.subject)
        .join(Subject.semester)
        .where(SubjectAssignment.academic_year == year)
        .group_by(Semester.number)
    ).all()
    classes = {number: count for number, count, _ in class_rows}

    paid = paid_totals()
    balance = FeeStructure.amount - StudentFee.concession - func.coalesce(paid.c.total, ZERO)
    is_overdue = FeeStructure.due_date < date.today()
    overdue, students_overdue = db.execute(
        select(
            func.coalesce(func.sum(balance).filter(is_overdue), ZERO),
            func.count(StudentFee.student_id.distinct()).filter(is_overdue, balance > 0),
        )
        .select_from(StudentFee)
        .join(StudentFee.fee_structure)
        .outerjoin(paid, paid.c.student_fee_id == StudentFee.id)
    ).one()
    pending = dict(
        db.execute(
            select(Semester.number, func.sum(balance))
            .select_from(StudentFee)
            .join(StudentFee.fee_structure)
            .join(FeeStructure.semester)
            .outerjoin(paid, paid.c.student_fee_id == StudentFee.id)
            .group_by(Semester.number)
        ).all()
    )
    students = students_by_semester(db)

    return AdminDashboard(
        academic_year=year,
        account_requests=db.scalar(
            select(func.count(AccountRequest.id)).where(
                AccountRequest.status == RequestStatus.PENDING
            )
        ),
        students=sum(count for _, count in by_course),
        faculty=db.scalar(select(func.count(Faculty.id)).join(Faculty.user).where(User.is_active)),
        classes=sum(classes.values()),
        classes_published=sum(published for _, _, published in class_rows),
        fees_pending=sum(pending.values(), ZERO),
        fees_overdue=overdue,
        students_overdue=students_overdue,
        students_by_course=[
            CourseCount(course=CourseBrief.model_validate(course), students=count)
            for course, count in by_course
        ],
        semesters=[
            AdminSemester(
                semester_number=number,
                students=students.get(number, 0),
                classes=classes.get(number, 0),
                fees_pending=pending.get(number, ZERO),
            )
            for number in sorted(students | classes | pending)
        ],
        collected_by_month=collected_by_month(db),
    )


# --- HOD and faculty: the same class summaries, for different classes ---


class ClassReport:
    """Attendance and results of a set of classes, loaded with a few queries."""

    def __init__(self, db: Session, *conditions: ColumnElement[bool]):
        assignments = db.scalars(
            assignment_query()
            .join(SubjectAssignment.faculty)
            .where(SubjectAssignment.academic_year == current_academic_year(), *conditions)
        ).all()
        ids = [assignment.id for assignment in assignments]

        enrollments = db.execute(
            select(
                Enrollment.id,
                Enrollment.assignment_id,
                Student.id.label("student_id"),
                Student.roll_number,
                User.full_name,
                attended_count.label("attended"),
                held_count.label("held"),
            )
            .join(Enrollment.student)
            .join(Student.user)
            .outerjoin(AttendanceRecord, AttendanceRecord.enrollment_id == Enrollment.id)
            .where(Enrollment.assignment_id.in_(ids))
            .group_by(Enrollment.id, Student.id, User.id)
        ).all()
        by_class = defaultdict(list)
        for row in enrollments:
            by_class[row.assignment_id].append(row)
        last_sessions = dict(
            db.execute(
                select(ClassSession.assignment_id, func.max(ClassSession.date))
                .where(ClassSession.assignment_id.in_(ids))
                .group_by(ClassSession.assignment_id)
            ).all()
        )
        ids = [row.id for row in enrollments]
        all_results = load_results(db, ids, load_scores(db, ids))

        self.student_ids = {row.student_id for row in enrollments}
        self.attendance = self._overall(enrollments)
        self.low_student_ids = set()
        self.low_attendance: list[LowAttendance] = []
        self.classes: list[ClassSummary] = []
        in_semester = defaultdict(list)
        low_in_semester = defaultdict(set)
        for assignment in assignments:
            rows = by_class[assignment.id]
            low = [r for r in rows if attendance_stats(r.attended, r.held, MINIMUM).is_low]
            in_semester[assignment.semester_number] += rows
            low_in_semester[assignment.semester_number].update(row.student_id for row in low)
            self.low_student_ids.update(row.student_id for row in low)
            subject = SubjectBrief.model_validate(assignment.subject)
            self.low_attendance += [
                LowAttendance(
                    roll_number=row.roll_number,
                    full_name=row.full_name,
                    subject=subject,
                    percentage=percentage(row.attended, row.held),
                )
                for row in low
            ]
            results = [all_results[row.id] for row in rows]
            is_published = assignment.results_published and bool(results)
            passed = sum(result is not None and result.passed for result in results)
            overall = self._overall(rows)
            self.classes.append(
                ClassSummary(
                    id=assignment.id,
                    subject=subject,
                    course=CourseBrief.model_validate(assignment.course),
                    semester_number=assignment.semester_number,
                    section=assignment.section,
                    students=len(rows),
                    attendance=overall,
                    attendance_is_low=overall is not None and overall < MINIMUM,
                    low_students=len(low),
                    last_session=last_sessions.get(assignment.id),
                    marks_complete=bool(results) and all(results),
                    results_published=assignment.results_published,
                    pass_rate=1000 * passed // len(results) / 10 if is_published else None,
                )
            )

        class_counts = Counter(assignment.semester_number for assignment in assignments)
        self.semesters = {
            number: {
                "classes": count,
                "attendance": self._overall(in_semester[number]),
                "low_students": len(low_in_semester[number]),
            }
            for number, count in class_counts.items()
        }

    @staticmethod
    def _overall(rows: Iterable) -> float | None:
        rows = list(rows)
        return percentage(sum(r.attended for r in rows), sum(r.held for r in rows))


@router.get("/hod")
def hod_dashboard(
    db: DbSession, choice: Semesters, user: User = Depends(require_roles(Role.HOD))
) -> HodDashboard:
    """The HOD's own department, or one year or semester of it. Never another department."""
    hod = db.scalar(select(Faculty).where(Faculty.user_id == user.id))
    department_id = hod.department_id if hod else None
    shown = (Course.department_id == department_id, choice.condition)
    report = ClassReport(db, *shown)
    students = students_by_semester(db, *shown)
    no_classes = {"classes": 0, "attendance": None, "low_students": 0}
    faculty = db.scalar(
        select(func.count(Faculty.id))
        .join(Faculty.user)
        .where(Faculty.department_id == department_id, User.is_active)
    )
    lowest = sorted(report.low_attendance, key=lambda low: (low.percentage, low.roll_number))
    return HodDashboard(
        academic_year=current_academic_year(),
        department=DepartmentOut.model_validate(hod.department) if hod else None,
        minimum=MINIMUM,
        students=sum(students.values()),
        faculty=faculty,
        attendance=report.attendance,
        low_students=len(report.low_student_ids),
        low_attendance=lowest[:LOW_STUDENTS_SHOWN],
        semesters=[
            HodSemester(
                semester_number=number,
                students=students.get(number, 0),
                **report.semesters.get(number, no_classes),
            )
            for number in sorted(students | report.semesters)
        ],
        classes=report.classes,
    )


@router.get("/faculty")
def faculty_dashboard(
    db: DbSession, user: User = Depends(require_roles(Role.FACULTY))
) -> FacultyDashboard:
    """The classes this faculty member teaches."""
    report = ClassReport(db, Faculty.user_id == user.id)
    return FacultyDashboard(
        academic_year=current_academic_year(),
        minimum=MINIMUM,
        students=len(report.student_ids),
        low_students=len(report.low_student_ids),
        classes=report.classes,
    )


# --- Receptionist ---


@router.get("/receptionist", dependencies=[Depends(require_roles(Role.RECEPTIONIST))])
def reception_dashboard(db: DbSession) -> ReceptionDashboard:
    """How much certificate work there is. The list itself is on the bonafide page."""
    year = current_academic_year()

    def issued_since(day: date) -> int:
        start = datetime(day.year, day.month, day.day).astimezone()
        return db.scalar(
            select(func.count(BonafideRequest.id)).where(
                BonafideRequest.status == BonafideStatus.ISSUED,
                BonafideRequest.closed_at >= start,
            )
        )

    waiting = dict(
        db.execute(
            select(BonafideRequest.kind, func.count(BonafideRequest.id))
            .where(BonafideRequest.status == BonafideStatus.APPROVED)
            .group_by(BonafideRequest.kind)
        ).all()
    )
    return ReceptionDashboard(
        academic_year=year,
        waiting=sum(waiting.values()),
        waiting_attendance=waiting.get(CertificateKind.ATTENDANCE, 0),
        issued_today=issued_since(date.today()),
        issued_this_year=issued_since(year_dates(year)[0]),
    )


# --- Student ---


@router.get("/student")
def student_dashboard(
    db: DbSession, user: User = Depends(require_roles(Role.STUDENT))
) -> StudentDashboard:
    year = current_academic_year()
    subjects = [
        row for row in my_attendance_rows(db, user) if row.assignment.academic_year == year
    ]
    fees = student_fees(db, Student.user_id == user.id)
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    results = student_results(db, student) if student else None
    latest = None
    if results:
        with_marks = [s for s in results.semesters if any(row.result for row in s.subjects)]
        latest = with_marks[-1] if with_marks else None
    return StudentDashboard(
        academic_year=year,
        minimum=MINIMUM,
        attendance=percentage(
            sum(row.stats.attended for row in subjects), sum(row.stats.held for row in subjects)
        ),
        cgpa=results.cgpa if results else None,
        fee_balance=sum((fee.balance for fee in fees), ZERO),
        fee_overdue=sum((fee.balance for fee in fees if fee.status == "overdue"), ZERO),
        subjects=[
            SubjectAttendance(
                assignment_id=row.assignment.id, subject=row.assignment.subject, stats=row.stats
            )
            for row in subjects
        ],
        results_semester=latest.number if latest else None,
        results=[
            SubjectTotal(
                subject=row.subject,
                total=row.result.total,
                maximum=row.result.maximum,
                pass_percent=100 * row.result.pass_marks / row.result.maximum,
                passed=row.result.passed,
            )
            for row in (latest.subjects if latest else [])
            if row.result
        ],
    )

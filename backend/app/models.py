import datetime as dt
import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    select,
    text,
    true,
)
from sqlalchemy.orm import Mapped, column_property, mapped_column, relationship

from app.database import Base
from app.grading import Component, Scheme


class Role(str, enum.Enum):
    ADMIN = "admin"
    HOD = "hod"
    FACULTY = "faculty"
    STUDENT = "student"
    RECEPTIONIST = "receptionist"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Always stored in lower case, so login is not case-sensitive.
    email: Mapped[str] = mapped_column(String(255), unique=True)
    # 10 digits. Empty for accounts that were made without one.
    mobile: Mapped[str | None] = mapped_column(String(10), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(
        Enum(
            Role,
            name="user_role",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda roles: [r.value for r in roles],
        )
    )
    is_active: Mapped[bool] = mapped_column(server_default=true())
    # Raised with every password change, which makes older login tokens invalid.
    token_version: Mapped[int] = mapped_column(server_default="1")
    # The last password reset email, so that nobody can flood an inbox.
    reset_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# College structure: Department -> Course -> Semester -> Subject
#
# RESTRICT makes PostgreSQL refuse to delete a row that is still in use.
# passive_deletes="all" tells SQLAlchemy to leave that decision to the database.


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)

    courses: Mapped[list["Course"]] = relationship(
        back_populates="department", passive_deletes="all"
    )


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str] = mapped_column(String(20), unique=True)

    department: Mapped[Department] = relationship(back_populates="courses")
    semesters: Mapped[list["Semester"]] = relationship(
        back_populates="course",
        order_by="Semester.number",
        cascade="all, delete-orphan",
    )

    @property
    def semester_count(self) -> int:
        return len(self.semesters)

    def set_semester_count(self, count: int) -> None:
        """Add or remove semesters at the end so that the course has `count`."""
        self.semesters = self.semesters[:count] + [
            Semester(number=number) for number in range(len(self.semesters) + 1, count + 1)
        ]


class Semester(Base):
    __tablename__ = "semesters"
    __table_args__ = (
        UniqueConstraint("course_id", "number"),
        CheckConstraint("number BETWEEN 1 AND 12", name="semester_number_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    number: Mapped[int]

    course: Mapped[Course] = relationship(back_populates="semesters")
    subjects: Mapped[list["Subject"]] = relationship(
        back_populates="semester", order_by="Subject.code", passive_deletes="all"
    )


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = (
        # The same subject code may be taught in more than one course.
        UniqueConstraint("semester_id", "code"),
        CheckConstraint("credits BETWEEN 0 AND 20", name="subject_credits_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    semester_id: Mapped[int] = mapped_column(ForeignKey("semesters.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str] = mapped_column(String(20))
    credits: Mapped[Decimal] = mapped_column(Numeric(3, 1))  # e.g. 1.5 for a lab
    # How its marks are split and graded, see app/grading.py
    scheme: Mapped[Scheme] = mapped_column(
        Enum(
            Scheme,
            name="marks_scheme",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda schemes: [s.value for s in schemes],
        ),
        default=Scheme.STANDARD,
        server_default=Scheme.STANDARD.value,
    )
    # The minor it belongs to, such as "Civil Engineering". A student takes one
    # minor, so its subjects are alternatives. NULL for every other subject.
    minor: Mapped[str | None] = mapped_column(String(80))

    semester: Mapped[Semester] = relationship(back_populates="subjects")

    @property
    def course(self) -> Course:
        return self.semester.course

    @property
    def semester_number(self) -> int:
        return self.semester.number


# People. Name, email, password and role live in `users`; these tables hold
# only what is special to faculty (including HODs) and students.


class Faculty(Base):
    __tablename__ = "faculty"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), unique=True)
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    employee_code: Mapped[str] = mapped_column(String(20), unique=True)

    # Deleting a faculty member or student also deletes their login account.
    user: Mapped[User] = relationship(cascade="all, delete-orphan", single_parent=True)
    department: Mapped[Department] = relationship()


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), unique=True)
    # The course is not stored here because the semester already belongs to one.
    semester_id: Mapped[int] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"), index=True
    )
    section: Mapped[str] = mapped_column(String(5))
    roll_number: Mapped[str] = mapped_column(String(20), unique=True)

    user: Mapped[User] = relationship(cascade="all, delete-orphan", single_parent=True)
    semester: Mapped[Semester] = relationship()

    @property
    def course(self) -> Course:
        return self.semester.course

    @property
    def semester_number(self) -> int:
        return self.semester.number


class RequestStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class AccountRequest(Base):
    """Somebody without a login asks for a student account."""

    __tablename__ = "account_requests"
    __table_args__ = (
        # The password is only kept until the admin has decided.
        CheckConstraint(
            "(status = 'pending') = (hashed_password IS NOT NULL)", name="account_request_password"
        ),
        CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)", name="account_request_reason"
        ),
        Index(
            "uq_account_requests_pending",
            "email",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index(
            "uq_account_requests_pending_mobile",
            "mobile",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255))
    mobile: Mapped[str] = mapped_column(String(10))
    semester_id: Mapped[int] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"), index=True
    )
    # Only a student of a later semester has a roll number and a message.
    roll_number: Mapped[str | None] = mapped_column(String(20))
    message: Mapped[str | None] = mapped_column(String(500))
    hashed_password: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[RequestStatus] = mapped_column(
        Enum(
            RequestStatus,
            name="account_request_status",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda statuses: [s.value for s in statuses],
        ),
        server_default="pending",
    )
    reject_reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    semester: Mapped[Semester] = relationship()

    @property
    def course(self) -> Course:
        return self.semester.course

    @property
    def semester_number(self) -> int:
        return self.semester.number


# Teaching


class SubjectAssignment(Base):
    """A class: one subject taught to one section in one academic year."""

    __tablename__ = "subject_assignments"
    __table_args__ = (UniqueConstraint("subject_id", "section", "academic_year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="RESTRICT"))
    faculty_id: Mapped[int] = mapped_column(
        ForeignKey("faculty.id", ondelete="RESTRICT"), index=True
    )
    section: Mapped[str] = mapped_column(String(5))
    academic_year: Mapped[str] = mapped_column(String(7))  # e.g. 2026-27
    # Students see their marks only once the results are published.
    results_published: Mapped[bool] = mapped_column(server_default=false())

    subject: Mapped[Subject] = relationship()
    faculty: Mapped[Faculty] = relationship()

    @property
    def course(self) -> Course:
        return self.subject.semester.course

    @property
    def semester_number(self) -> int:
        return self.subject.semester.number


class Enrollment(Base):
    """A student taking a class."""

    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("assignment_id", "student_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("subject_assignments.id", ondelete="CASCADE")
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), index=True
    )

    assignment: Mapped[SubjectAssignment] = relationship()
    student: Mapped[Student] = relationship()


SubjectAssignment.student_count = column_property(
    select(func.count(Enrollment.id))
    .where(Enrollment.assignment_id == SubjectAssignment.id)
    .correlate_except(Enrollment)
    .scalar_subquery()
)


# Attendance


class ClassSession(Base):
    """One held period of a class, for which attendance was taken."""

    __tablename__ = "class_sessions"
    __table_args__ = (
        UniqueConstraint("assignment_id", "date", "period"),
        CheckConstraint("period BETWEEN 1 AND 10", name="session_period_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("subject_assignments.id", ondelete="RESTRICT")
    )
    date: Mapped[dt.date]
    period: Mapped[int]

    assignment: Mapped[SubjectAssignment] = relationship()
    records: Mapped[list["AttendanceRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class AttendanceRecord(Base):
    """Whether one enrolled student was present in one session."""

    __tablename__ = "attendance_records"
    __table_args__ = (UniqueConstraint("session_id", "enrollment_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("class_sessions.id", ondelete="CASCADE"))
    # RESTRICT: a student with attendance cannot be removed from the class.
    enrollment_id: Mapped[int] = mapped_column(
        ForeignKey("enrollments.id", ondelete="RESTRICT"), index=True
    )
    present: Mapped[bool]

    session: Mapped[ClassSession] = relationship(back_populates="records")
    enrollment: Mapped[Enrollment] = relationship()


# Results


class Mark(Base):
    """One student's marks in one part of a class, such as Unit Test 1.

    Totals, grades, SGPA and CGPA are not stored. They are calculated from
    these rows by app/grading.py, so they always match the marks.
    """

    __tablename__ = "marks"
    __table_args__ = (
        UniqueConstraint("enrollment_id", "component"),
        CheckConstraint("score BETWEEN 0 AND 300", name="mark_score_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id", ondelete="RESTRICT"))
    component: Mapped[Component] = mapped_column(
        Enum(
            Component,
            name="mark_component",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda components: [c.value for c in components],
        )
    )
    # NULL means absent. No row at all means the marks are not entered yet.
    score: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))


class OfficialResult(Base):
    """A total and grade that were declared elsewhere, such as by the university.

    It replaces what EduConnect would work out from the marks. A relative grade
    cannot be worked out again without the marks of the whole class.
    """

    __tablename__ = "official_results"
    __table_args__ = (CheckConstraint("total >= 0", name="official_total_not_negative"),)

    enrollment_id: Mapped[int] = mapped_column(
        ForeignKey("enrollments.id", ondelete="RESTRICT"), primary_key=True
    )
    total: Mapped[Decimal] = mapped_column(Numeric(4, 1))
    grade: Mapped[str] = mapped_column(String(3))


# Fees. Amounts are Numeric, never float, so that no paisa is lost to rounding.


class PaymentMethod(str, enum.Enum):
    CASH = "cash"
    UPI = "upi"
    CARD = "card"
    BANK_TRANSFER = "bank_transfer"
    CHEQUE = "cheque"


class FeeStructure(Base):
    """What one semester of a course costs in one academic year."""

    __tablename__ = "fee_structures"
    __table_args__ = (
        UniqueConstraint("semester_id", "academic_year"),
        CheckConstraint("amount > 0", name="fee_amount_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    semester_id: Mapped[int] = mapped_column(ForeignKey("semesters.id", ondelete="RESTRICT"))
    academic_year: Mapped[str] = mapped_column(String(7))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    due_date: Mapped[dt.date]

    semester: Mapped[Semester] = relationship()


class StudentFee(Base):
    """A semester fee charged to one student."""

    __tablename__ = "student_fees"
    __table_args__ = (
        UniqueConstraint("fee_structure_id", "student_id"),
        CheckConstraint("concession >= 0", name="concession_not_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    fee_structure_id: Mapped[int] = mapped_column(
        ForeignKey("fee_structures.id", ondelete="RESTRICT")
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), index=True
    )
    concession: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default="0")

    fee_structure: Mapped[FeeStructure] = relationship()
    student: Mapped[Student] = relationship()


class Payment(Base):
    """Money received. A payment is never edited or deleted, only reversed."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="payment_amount_positive"),
        CheckConstraint(
            "(reversed_at IS NULL) = (reverse_reason IS NULL)", name="payment_reverse_reason"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_fee_id: Mapped[int] = mapped_column(
        ForeignKey("student_fees.id", ondelete="RESTRICT"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    method: Mapped[PaymentMethod] = mapped_column(
        Enum(
            PaymentMethod,
            name="payment_method",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda methods: [m.value for m in methods],
        )
    )
    reference: Mapped[str | None] = mapped_column(String(60))  # UPI or cheque number
    paid_on: Mapped[dt.date]
    recorded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reverse_reason: Mapped[str | None] = mapped_column(String(200))

    student_fee: Mapped[StudentFee] = relationship()
    recorded_by: Mapped[User] = relationship()

    @property
    def receipt_number(self) -> str:
        return f"EC-{self.id:06}"


# Notices


class Notice(Base):
    """A message to everyone, to one department or to one class."""

    __tablename__ = "notices"
    __table_args__ = (
        CheckConstraint(
            "department_id IS NULL OR assignment_id IS NULL", name="notice_one_audience"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    # Both empty means everyone.
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), index=True
    )
    assignment_id: Mapped[int | None] = mapped_column(
        ForeignKey("subject_assignments.id", ondelete="CASCADE"), index=True
    )
    # The notice stays when its author's account is deleted.
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    department: Mapped[Department | None] = relationship()
    assignment: Mapped[SubjectAssignment | None] = relationship()
    author: Mapped[User | None] = relationship()


# Timetable


class TimetableSlot(Base):
    """A class takes place every week on this day in this period."""

    __tablename__ = "timetable_slots"
    __table_args__ = (
        UniqueConstraint("assignment_id", "weekday", "period"),
        CheckConstraint("weekday BETWEEN 1 AND 6", name="slot_weekday_range"),
        CheckConstraint("period BETWEEN 1 AND 10", name="slot_period_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("subject_assignments.id", ondelete="CASCADE")
    )
    weekday: Mapped[int]  # 1 is Monday, 6 is Saturday
    period: Mapped[int]
    room: Mapped[str | None] = mapped_column(String(20))

    assignment: Mapped[SubjectAssignment] = relationship()


# E-notes


class Note(Base):
    """A PDF that a teacher shares with a class.

    The file is kept in the database, so it is saved, backed up and deleted
    together with its row. Reading a note does not load the file unless asked.
    """

    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("subject_assignments.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(String(120))
    size: Mapped[int]  # in bytes
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    assignment: Mapped[SubjectAssignment] = relationship()


# Leave


class LeaveRequest(Base):
    """A student asks to be away for some days. The HOD decides."""

    __tablename__ = "leave_requests"
    __table_args__ = (
        CheckConstraint("ends_on >= starts_on", name="leave_dates"),
        CheckConstraint("(size IS NULL) = (content IS NULL)", name="leave_file"),
        CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)", name="leave_reject_reason"
        ),
        CheckConstraint("(status = 'pending') = (decided_at IS NULL)", name="leave_decided_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), index=True
    )
    starts_on: Mapped[dt.date]
    ends_on: Mapped[dt.date]  # the last day of the leave
    reason: Mapped[str] = mapped_column(String(200))
    # An optional PDF, such as a medical certificate
    size: Mapped[int | None]
    content: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    status: Mapped[RequestStatus] = mapped_column(
        Enum(
            RequestStatus,
            name="leave_status",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda statuses: [s.value for s in statuses],
        ),
        server_default="pending",
    )
    reject_reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    student: Mapped[Student] = relationship()
    decided_by: Mapped[User | None] = relationship()


# Bonafide and attendance certificates


class CertificateKind(str, enum.Enum):
    BONAFIDE = "bonafide"
    ATTENDANCE = "attendance"


class BonafideStatus(str, enum.Enum):
    PENDING = "pending"  # waiting for the HOD
    APPROVED = "approved"  # waiting for the admin
    ISSUED = "issued"
    REJECTED = "rejected"


class BonafideRequest(Base):
    """A student's application for a certificate, and the certificate itself."""

    __tablename__ = "bonafide_requests"
    __table_args__ = (
        CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)", name="bonafide_reject_reason"
        ),
        CheckConstraint("(status = 'issued') = (statement IS NOT NULL)", name="bonafide_statement"),
        CheckConstraint(
            "(status IN ('issued', 'rejected')) = (closed_at IS NOT NULL)",
            name="bonafide_closed_at",
        ),
        # One open application of each kind per student. Finished ones do not count.
        Index(
            "uq_bonafide_requests_open",
            "student_id",
            "kind",
            unique=True,
            postgresql_where=text("status IN ('pending', 'approved')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), index=True
    )
    kind: Mapped[CertificateKind] = mapped_column(
        Enum(
            CertificateKind,
            name="certificate_kind",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda kinds: [k.value for k in kinds],
        ),
        default=CertificateKind.BONAFIDE,
        server_default="bonafide",
    )
    purpose: Mapped[str] = mapped_column(String(120))
    status: Mapped[BonafideStatus] = mapped_column(
        Enum(
            BonafideStatus,
            name="bonafide_status",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda statuses: [s.value for s in statuses],
        ),
        server_default="pending",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    approved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by_id: Mapped[int | None] = mapped_column(  # who issued or rejected it
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    reject_reason: Mapped[str | None] = mapped_column(String(200))
    statement: Mapped[str | None] = mapped_column(Text)  # what the certificate says

    student: Mapped[Student] = relationship()
    approved_by: Mapped[User | None] = relationship(foreign_keys=approved_by_id)
    closed_by: Mapped[User | None] = relationship(foreign_keys=closed_by_id)

    @property
    def number(self) -> str:
        prefix = "AC" if self.kind == CertificateKind.ATTENDANCE else "BC"
        return f"{prefix}-{self.id:06}"


# Exams: Exam -> papers (the exam timetable) and forms (who writes which papers)


class Exam(Base):
    """An End Sem Exam, such as Winter 2026, for any number of courses."""

    __tablename__ = "exams"
    __table_args__ = (
        UniqueConstraint("name", "academic_year"),
        CheckConstraint("closes_on >= opens_on", name="exam_form_dates"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    academic_year: Mapped[str] = mapped_column(String(7))
    # Students can fill in the form from the first to the last of these days.
    opens_on: Mapped[dt.date]
    closes_on: Mapped[dt.date]
    # Once released, hall tickets can be downloaded and the timetable is fixed.
    released: Mapped[bool] = mapped_column(server_default=false())

    papers: Mapped[list["ExamPaper"]] = relationship(
        back_populates="exam",
        order_by="ExamPaper.date, ExamPaper.starts_at, ExamPaper.id",
        passive_deletes="all",
    )

    @property
    def state(self) -> str:
        """Whether students can fill in the form today"""
        today = dt.date.today()
        if today < self.opens_on:
            return "upcoming"
        return "open" if today <= self.closes_on else "closed"


class ExamPaper(Base):
    """The exam of one subject, for all sections together"""

    __tablename__ = "exam_papers"
    __table_args__ = (
        UniqueConstraint("exam_id", "subject_id"),
        CheckConstraint("ends_at > starts_at", name="exam_paper_times"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id", ondelete="CASCADE"))
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"), index=True
    )
    date: Mapped[dt.date]
    starts_at: Mapped[dt.time]
    ends_at: Mapped[dt.time]

    exam: Mapped[Exam] = relationship(back_populates="papers")
    subject: Mapped[Subject] = relationship()

    def overlaps(self, other: "ExamPaper") -> bool:
        return (
            self.date == other.date
            and self.starts_at < other.ends_at
            and other.starts_at < self.ends_at
        )


class ExamFormStatus(str, enum.Enum):
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"


class ExamForm(Base):
    """One student's application to write an exam"""

    __tablename__ = "exam_forms"
    __table_args__ = (
        UniqueConstraint("exam_id", "student_id"),
        CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)", name="exam_form_reject_reason"
        ),
        CheckConstraint(
            "exemption_reason IS NULL OR status = 'approved'", name="exam_form_exemption"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id", ondelete="RESTRICT"))
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[ExamFormStatus] = mapped_column(
        Enum(
            ExamFormStatus,
            name="exam_form_status",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda statuses: [s.value for s in statuses],
        ),
        server_default="submitted",
    )
    reject_reason: Mapped[str | None] = mapped_column(String(200))
    # Why it was approved despite low attendance or overdue fees
    exemption_reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    exam: Mapped[Exam] = relationship()
    student: Mapped[Student] = relationship()
    papers: Mapped[list["ExamFormPaper"]] = relationship(cascade="all, delete-orphan")

    @property
    def number(self) -> str:
        return f"HT-{self.id:06}"


class ExamFormPaper(Base):
    """A paper that the student writes"""

    __tablename__ = "exam_form_papers"
    __table_args__ = (UniqueConstraint("form_id", "paper_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    form_id: Mapped[int] = mapped_column(ForeignKey("exam_forms.id", ondelete="CASCADE"))
    paper_id: Mapped[int] = mapped_column(
        ForeignKey("exam_papers.id", ondelete="RESTRICT"), index=True
    )
    backlog: Mapped[bool]  # failed earlier and written again

    paper: Mapped[ExamPaper] = relationship()


# Homework. Users see it as "Assignments", but in the code an assignment is a class.


class Homework(Base):
    """Work that a teacher sets for a class"""

    __tablename__ = "homework"
    __table_args__ = (CheckConstraint("max_marks BETWEEN 1 AND 100", name="homework_max_marks"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("subject_assignments.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(String(120))
    instructions: Mapped[str] = mapped_column(Text)
    due_on: Mapped[dt.date]  # students can submit until the end of this day
    allow_late: Mapped[bool]
    max_marks: Mapped[int]

    assignment: Mapped[SubjectAssignment] = relationship()


class Submission(Base):
    """One student's PDF for one piece of homework, and the teacher's marks"""

    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("homework_id", "enrollment_id"),
        CheckConstraint("score BETWEEN 0 AND 100", name="submission_score_range"),
        CheckConstraint(
            "feedback IS NULL OR score IS NOT NULL", name="submission_feedback_with_score"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    homework_id: Mapped[int] = mapped_column(ForeignKey("homework.id", ondelete="RESTRICT"))
    enrollment_id: Mapped[int] = mapped_column(
        ForeignKey("enrollments.id", ondelete="RESTRICT"), index=True
    )
    size: Mapped[int]  # in bytes
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    score: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))  # NULL: not marked yet
    feedback: Mapped[str | None] = mapped_column(String(1000))

    homework: Mapped[Homework] = relationship()
    enrollment: Mapped[Enrollment] = relationship()

    @property
    def is_late(self) -> bool:
        return self.submitted_at.astimezone().date() > self.homework.due_on


# Teacher feedback


class FeedbackRound(Base):
    """The days on which students can give feedback, once per term"""

    __tablename__ = "feedback_rounds"
    __table_args__ = (
        UniqueConstraint("academic_year", "odd_semesters"),
        CheckConstraint("closes_on >= opens_on", name="feedback_round_dates"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    academic_year: Mapped[str] = mapped_column(String(7))
    odd_semesters: Mapped[bool]  # semesters 1, 3, 5… or else 2, 4, 6…
    opens_on: Mapped[dt.date]
    closes_on: Mapped[dt.date]  # the last day


class FeedbackReceipt(Base):
    """Who has given feedback for a class, so that nobody can do it twice.

    It must never be possible to match a receipt with a FeedbackResponse, so
    neither table may get a time, a running number or a link to the other.
    """

    __tablename__ = "feedback_receipts"

    round_id: Mapped[int] = mapped_column(
        ForeignKey("feedback_rounds.id", ondelete="RESTRICT"), primary_key=True
    )
    enrollment_id: Mapped[int] = mapped_column(
        ForeignKey("enrollments.id", ondelete="RESTRICT"), primary_key=True, index=True
    )


class FeedbackResponse(Base):
    """What one student said about a class, without saying who. See FeedbackReceipt."""

    __tablename__ = "feedback_responses"
    __table_args__ = tuple(
        CheckConstraint(f"{name} BETWEEN 1 AND 5", name=f"feedback_{name}_range")
        for name in ("clarity", "preparation", "pace", "support", "fairness")
    )

    # Random, because running numbers would show the order in which students answered.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    round_id: Mapped[int] = mapped_column(ForeignKey("feedback_rounds.id", ondelete="RESTRICT"))
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("subject_assignments.id", ondelete="RESTRICT"), index=True
    )
    # The questions are in app/feedback.py.
    clarity: Mapped[int] = mapped_column(SmallInteger)
    preparation: Mapped[int] = mapped_column(SmallInteger)
    pace: Mapped[int] = mapped_column(SmallInteger)
    support: Mapped[int] = mapped_column(SmallInteger)
    fairness: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(String(1000))


# Academic calendar


class EventKind(str, enum.Enum):
    HOLIDAY = "holiday"
    EXAM = "exam"
    EVENT = "event"


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    __table_args__ = (CheckConstraint("ends_on >= starts_on", name="calendar_event_dates"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[EventKind] = mapped_column(
        Enum(
            EventKind,
            name="event_kind",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda kinds: [k.value for k in kinds],
        )
    )
    starts_on: Mapped[dt.date]
    ends_on: Mapped[dt.date] = mapped_column(index=True)  # the last day

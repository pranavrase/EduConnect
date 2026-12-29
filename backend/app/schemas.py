from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

from app.grading import Component, Scheme
from app.models import BonafideStatus, CertificateKind, EventKind, ExamFormStatus, PaymentMethod, RequestStatus, Role

# Rules shared by several inputs
Id = Annotated[int, Field(ge=1, le=2_147_483_647)]  # PostgreSQL integer range
Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=2, max_length=120, pattern=r"^[^\x00-\x1f]+$"
    ),
]
# Saved in upper case, so "cse" and "CSE" count as the same code.
Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=2,
        max_length=20,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9 .-]*$",
    ),
]
Section = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9]{1,5}$"),
]
LongText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=5000, pattern=r"^[^\x00]+$"
    ),
]
Email = Annotated[EmailStr, Field(max_length=255), AfterValidator(str.lower)]
Mobile = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[6-9][0-9]{9}$")]
# An empty field in a form means that there is no number.
OptionalMobile = Annotated[Mobile | None, BeforeValidator(lambda value: value or None)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


def check_academic_year(value: str) -> str:
    first, second = value.split("-")
    if (int(first) + 1) % 100 != int(second):
        raise ValueError("must be two years in a row, such as 2026-27")
    return value


AcademicYear = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^20[0-9]{2}-[0-9]{2}$"),
    AfterValidator(check_academic_year),
]


class UserOut(BaseModel):
    """What the API reveals about a user. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: Role


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class DepartmentIn(BaseModel):
    name: Name
    code: Code


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str


class CourseIn(BaseModel):
    department_id: Id
    name: Name
    code: Code
    semester_count: Annotated[int, Field(ge=1, le=12)]


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    semester_count: int
    department: DepartmentOut


MinorName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)
]


class SubjectIn(BaseModel):
    semester_id: Id
    name: Name
    code: Code
    credits: Annotated[Decimal, Field(ge=0, le=20, multiple_of=Decimal("0.5"))]
    scheme: Scheme = Scheme.STANDARD
    minor: MinorName | None = None


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    semester_id: int
    name: str
    code: str
    credits: float
    scheme: Scheme
    minor: str | None


class SemesterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    subjects: list[SubjectOut]


class CourseDetailOut(CourseOut):
    semesters: list[SemesterOut]


# --- People ---


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    full_name: str
    email: str
    role: Role
    is_active: bool


class ContactOut(AccountOut):
    """With the mobile number. Only for the admin and the person."""

    mobile: str | None


class AccountIn(BaseModel):
    full_name: Name
    email: Email
    mobile: OptionalMobile = None


class FacultyBase(AccountIn):
    role: Literal[Role.FACULTY, Role.HOD]
    department_id: Id
    employee_code: Code


class FacultyCreate(FacultyBase):
    password: Password


class FacultyUpdate(FacultyBase):
    is_active: bool
    password: Password | None = None  # None keeps the current password


class FacultyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_code: str
    department: DepartmentOut
    user: ContactOut


class StaffCreate(AccountIn):
    password: Password


class StaffUpdate(AccountIn):
    is_active: bool
    password: Password | None = None


class StaffOut(ContactOut):
    id: int


class StudentBase(AccountIn):
    roll_number: Code
    course_id: Id
    semester_number: Annotated[int, Field(ge=1, le=12)]
    section: Section


class StudentCreate(StudentBase):
    password: Password


class StudentUpdate(StudentBase):
    is_active: bool
    password: Password | None = None


class CourseBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    department_id: int


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    roll_number: str
    section: str
    semester_number: int
    course: CourseBrief
    user: AccountOut


class StudentRecord(StudentOut):
    """A student as the admin sees them"""

    user: ContactOut


class StudentPage(BaseModel):
    items: list[StudentRecord]
    total: int
    page_size: int
    semesters: list[int]  # which occur in the whole list


# --- Registration ---

NamePart = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=59, pattern=r"^[^\x00-\x1f]+$"
    ),
]


class RegistrationCourse(CourseBrief):
    """What the public forms need to know about a course"""

    department: DepartmentOut
    semester_count: int


class NewStudentRequest(BaseModel):
    first_name: NamePart
    last_name: NamePart
    mobile: Mobile
    email: Email
    password: Password
    course_id: Id
    accept_terms: Literal[True]

    @property
    def semester_number(self) -> int:
        """Registration is open for semester 1 only, whatever is sent."""
        return 1


class ExistingStudentRequest(BaseModel):
    first_name: NamePart
    last_name: NamePart
    mobile: Mobile
    email: Email
    password: Password
    course_id: Id
    semester_number: Annotated[int, Field(ge=2, le=12)]
    roll_number: Code
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^[^\x00]*$")
    ] = ""
    accept_terms: Literal[True]


class AccountApproval(BaseModel):
    roll_number: Code
    section: Section


class AccountRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    mobile: str
    course: CourseBrief
    semester_number: int
    roll_number: str | None
    message: str | None
    status: RequestStatus
    reject_reason: str | None
    created_at: datetime
    already_used: bool = False  # another account has this email or mobile number


class AccountRequestPage(BaseModel):
    items: list[AccountRequestOut]
    total: int
    page_size: int
    semesters: list[int]  # which occur in the whole list


# --- Classes (subject assignments) and enrollments ---


class SubjectBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str


class SubjectListOut(SubjectBrief):
    semester_number: int
    course: CourseBrief


class AssignmentCreate(BaseModel):
    subject_id: Id
    faculty_id: Id
    section: Section
    academic_year: AcademicYear


class AssignmentUpdate(BaseModel):
    """Only the teacher can change. The rest identifies the class itself."""

    faculty_id: Id


class TeacherOut(BaseModel):
    id: int
    full_name: str


class AssignmentOut(BaseModel):
    id: int
    section: str
    academic_year: str
    semester_number: int
    student_count: int
    results_published: bool
    subject: SubjectBrief
    course: CourseBrief
    teacher: TeacherOut


class EnrolledStudentOut(BaseModel):
    enrollment_id: int
    roll_number: str
    full_name: str
    email: str


class AssignmentDetailOut(AssignmentOut):
    students: list[EnrolledStudentOut]


class EnrollmentIn(BaseModel):
    roll_number: Code


class EnrolledCount(BaseModel):
    added: int


# --- Attendance ---


class AttendanceStats(BaseModel):
    attended: int
    held: int  # without the classes missed on approved leave
    percentage: float | None  # None until the first session
    is_low: bool
    classes_needed: int  # classes to attend in a row to reach the minimum


class AttendanceMark(BaseModel):
    enrollment_id: Id
    present: bool


class SessionIn(BaseModel):
    date: date
    period: Annotated[int, Field(ge=1, le=10)]
    records: Annotated[list[AttendanceMark], Field(min_length=1, max_length=500)]


class SessionOut(BaseModel):
    id: int
    date: date
    period: int
    present: int
    on_leave: int
    total: int


class SessionStudentOut(BaseModel):
    enrollment_id: int
    roll_number: str
    full_name: str
    present: bool


class SessionDetailOut(BaseModel):
    id: int
    date: date
    period: int
    students: list[SessionStudentOut]


class StudentAttendanceOut(BaseModel):
    enrollment_id: int
    roll_number: str
    full_name: str
    stats: AttendanceStats


class ClassAttendanceOut(BaseModel):
    assignment: AssignmentOut
    minimum: int
    students: list[StudentAttendanceOut]
    sessions: list[SessionOut]


class MySubjectAttendance(BaseModel):
    assignment: AssignmentOut
    stats: AttendanceStats


class MyAttendanceOut(BaseModel):
    minimum: int
    subjects: list[MySubjectAttendance]


class MySessionOut(BaseModel):
    id: int
    date: date
    period: int
    present: bool
    on_leave: bool  # absent with approved leave, so it does not count


class MySubjectDetailOut(MySubjectAttendance):
    minimum: int
    sessions: list[MySessionOut]


# --- Marks and results ---


class MarkIn(BaseModel):
    """One cell of the marks sheet. No score and not absent clears the cell."""

    enrollment_id: Id
    component: Component
    score: Annotated[Decimal, Field(ge=0, multiple_of=Decimal("0.5"))] | None = None
    absent: bool = False

    @model_validator(mode="after")
    def check_score(self):
        if self.score is not None and self.absent:
            raise ValueError("an absent student cannot have marks")
        return self


class MarksIn(BaseModel):
    marks: Annotated[list[MarkIn], Field(min_length=1, max_length=2000)]


class ComponentOut(BaseModel):
    key: Component
    label: str
    maximum: int


class ScoreOut(ComponentOut):
    score: float | None
    absent: bool


class ResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total: float
    maximum: int
    pass_marks: float
    grade: str
    grade_point: float
    passed: bool
    official: bool  # declared elsewhere, so there may be no marks for the parts


class OfficialResultIn(BaseModel):
    total: Annotated[Decimal, Field(ge=0, le=200, multiple_of=Decimal("0.5"))]
    grade: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=3)]


class StatisticsOut(BaseModel):
    mean: float
    deviation: float


class StudentMarksOut(BaseModel):
    enrollment_id: int
    roll_number: str
    full_name: str
    marks: list[ScoreOut]
    result: ResultOut | None  # None until all marks are entered


class ClassMarksOut(BaseModel):
    assignment: AssignmentOut
    components: list[ComponentOut]
    maximum: int
    pass_marks: float
    grades: list[str]
    relative_from: int | None  # the class size from which grades are relative, if ever
    statistics: StatisticsOut | None  # set when the grades are relative
    students: list[StudentMarksOut]


class SubjectResultOut(BaseModel):
    subject: SubjectBrief
    credits: float
    academic_year: str
    marks: list[ScoreOut]
    result: ResultOut | None  # None until published


class SemesterResultOut(BaseModel):
    number: int
    subjects: list[SubjectResultOut]
    sgpa: float | None  # None until every subject is published
    percentage: float | None  # the same, as a percentage


class PercentageRule(BaseModel):
    """percentage = (SGPA or CGPA - deduction) x factor"""

    factor: float
    deduction: float


class StudentResultsOut(BaseModel):
    full_name: str
    roll_number: str
    course: CourseBrief
    semesters: list[SemesterResultOut]
    cgpa: float | None  # over the semesters that have an SGPA
    percentage: float | None
    percentage_rule: PercentageRule


# --- Fees ---
# Amounts are sent as text, such as "45000.00", so that they stay exact.

Money = Annotated[Decimal, Field(gt=0, le=10_000_000, decimal_places=2)]


def no_control_characters(value: str) -> str:
    if any(ord(character) < 32 for character in value):
        raise ValueError("contains characters that are not allowed")
    return value


class FeeUpdate(BaseModel):
    amount: Money
    due_date: date


class FeeCreate(FeeUpdate):
    course_id: Id
    semester_number: Annotated[int, Field(ge=1, le=12)]
    academic_year: AcademicYear


class FeeOut(BaseModel):
    id: int
    course: CourseBrief
    semester_number: int
    academic_year: str
    amount: Decimal
    due_date: date
    student_count: int
    collected: Decimal
    pending: Decimal


class ChargedCount(BaseModel):
    added: int


class StudentFeeOut(BaseModel):
    id: int
    roll_number: str
    full_name: str
    course: CourseBrief
    semester_number: int
    academic_year: str
    due_date: date
    amount: Decimal
    concession: Decimal
    paid: Decimal
    balance: Decimal
    status: Literal["paid", "partial", "unpaid", "overdue"]


class FeeDetailOut(BaseModel):
    fee: FeeOut
    students: list[StudentFeeOut]


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_number: str
    amount: Decimal
    method: PaymentMethod
    reference: str | None
    paid_on: date
    reverse_reason: str | None  # None unless the payment was reversed


class StudentFeeDetailOut(StudentFeeOut):
    payments: list[PaymentOut]


class ConcessionIn(BaseModel):
    concession: Annotated[Decimal, Field(ge=0, le=10_000_000, decimal_places=2)]


class PaymentIn(BaseModel):
    amount: Money
    method: PaymentMethod
    reference: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, max_length=60),
            AfterValidator(no_control_characters),
        ]
        | None
    ) = None
    paid_on: date


Reason = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=200),
    AfterValidator(no_control_characters),
]


class ReasonIn(BaseModel):
    reason: Reason


# --- Dashboards ---


class CourseCount(BaseModel):
    course: CourseBrief
    students: int


class MonthTotal(BaseModel):
    month: date  # the first day of the month
    amount: Decimal


class SemesterCount(BaseModel):
    semester_number: int
    students: int
    classes: int  # this year


class AdminSemester(SemesterCount):
    fees_pending: Decimal


class HodSemester(SemesterCount):
    attendance: float | None
    low_students: int


class ReceptionDashboard(BaseModel):
    academic_year: str
    waiting: int  # of both kinds
    waiting_attendance: int  # attendance certificates only
    issued_today: int
    issued_this_year: int


class AdminDashboard(BaseModel):
    academic_year: str
    account_requests: int  # waiting for the admin
    students: int
    faculty: int
    classes: int
    classes_published: int
    fees_pending: Decimal
    fees_overdue: Decimal
    students_overdue: int
    students_by_course: list[CourseCount]
    semesters: list[AdminSemester]
    collected_by_month: list[MonthTotal]


class ClassSummary(BaseModel):
    """How one class is doing. Percentages are None until there is data."""

    id: int
    subject: SubjectBrief
    course: CourseBrief
    semester_number: int
    section: str
    students: int
    attendance: float | None
    attendance_is_low: bool
    low_students: int
    last_session: date | None
    marks_complete: bool
    results_published: bool
    pass_rate: float | None


class LowAttendance(BaseModel):
    roll_number: str
    full_name: str
    subject: SubjectBrief
    percentage: float


class HodDashboard(BaseModel):
    academic_year: str
    department: DepartmentOut | None
    minimum: int
    students: int
    faculty: int
    attendance: float | None
    low_students: int
    low_attendance: list[LowAttendance]  # lowest first, at most 20
    semesters: list[HodSemester]
    classes: list[ClassSummary]


class FacultyDashboard(BaseModel):
    academic_year: str
    minimum: int
    students: int
    low_students: int
    classes: list[ClassSummary]


class SubjectAttendance(BaseModel):
    assignment_id: int
    subject: SubjectBrief
    stats: AttendanceStats


class SubjectTotal(BaseModel):
    subject: SubjectBrief
    total: float
    maximum: int
    pass_percent: float
    passed: bool


class StudentDashboard(BaseModel):
    academic_year: str
    minimum: int
    attendance: float | None
    cgpa: float | None
    fee_balance: Decimal
    fee_overdue: Decimal
    subjects: list[SubjectAttendance]
    results: list[SubjectTotal]  # the latest semester with published results
    results_semester: int | None


# --- Own profile ---


class ProfileOut(BaseModel):
    user: UserOut
    mobile: str | None
    student: StudentOut | None
    faculty: FacultyOut | None


class PasswordChange(BaseModel):
    current_password: Annotated[str, Field(max_length=128)]
    new_password: Password


class ForgotPassword(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class PasswordReset(BaseModel):
    token: Annotated[str, Field(max_length=1000)]
    new_password: Password


# --- Notices ---


class Audience(BaseModel):
    """Who a notice is for. Without a department or class it is for everyone."""

    label: str
    department_id: int | None = None
    assignment_id: int | None = None


class NoticeIn(BaseModel):
    title: Name
    body: LongText
    department_id: Id | None = None
    assignment_id: Id | None = None


class NoticeOut(BaseModel):
    id: int
    title: str
    body: str
    audience: str
    author: str | None  # None once the author's account is deleted
    created_at: datetime
    can_delete: bool


class NoticePage(BaseModel):
    items: list[NoticeOut]
    total: int
    page_size: int


# --- Timetable ---


class SlotIn(BaseModel):
    assignment_id: Id
    weekday: Annotated[int, Field(ge=1, le=6)]
    period: Annotated[int, Field(ge=1, le=10)]
    # Saved in upper case, so "lab 2" and "LAB 2" are the same room.
    room: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True,
                to_upper=True,
                max_length=20,
                pattern=r"^[A-Za-z0-9][A-Za-z0-9 .-]*$",
            ),
        ]
        | None
    ) = None


class SlotOut(BaseModel):
    id: int
    weekday: int
    period: int
    room: str | None
    assignment: AssignmentOut


class DaySlotOut(SlotOut):
    starts: str | None  # None if the college day was made shorter
    ends: str | None
    session_id: int | None = None  # for teachers: the attendance taken for it
    present: bool | None = None  # for students: None until attendance is taken
    on_leave: bool = False


class PeriodOut(BaseModel):
    number: int
    starts: str
    ends: str


class TimetableOut(BaseModel):
    periods: list[PeriodOut]
    slots: list[SlotOut]


class PlannedSemesterOut(BaseModel):
    """One semester of a course, with the sections that have classes this year"""

    id: int
    number: int
    course: CourseBrief
    department: DepartmentOut
    sections: list[str]


class SectionTimetableOut(TimetableOut):
    classes: list[AssignmentOut]


# --- E-notes ---


class NoteClassOut(AssignmentOut):
    can_upload: bool


class NoteOut(BaseModel):
    id: int
    title: str
    size: int
    created_at: datetime
    assignment: AssignmentOut
    can_delete: bool


class NotePage(BaseModel):
    items: list[NoteOut]
    total: int
    page_size: int
    semesters: list[int]  # which occur in the whole list


# --- Bonafide certificates ---


class LeaveOut(BaseModel):
    id: int
    starts_on: date
    ends_on: date
    reason: str
    has_file: bool
    status: RequestStatus
    reject_reason: str | None
    created_at: datetime
    decided_by: str | None
    student: StudentOut
    actions: list[str]  # what the logged-in user can do now


class LeavePage(BaseModel):
    items: list[LeaveOut]
    total: int
    page_size: int
    semesters: list[int]  # which occur in the whole list


class BonafideIn(BaseModel):
    kind: CertificateKind = CertificateKind.BONAFIDE
    purpose: Name


class BonafideOut(BaseModel):
    id: int
    kind: CertificateKind
    number: str | None  # None until it is issued
    purpose: str
    status: BonafideStatus
    created_at: datetime
    closed_at: datetime | None  # when it was issued or rejected
    reject_reason: str | None
    approved_by: str | None
    closed_by: str | None  # who issued or rejected it
    student: StudentOut
    actions: list[str]  # what the logged-in user can do now


class BonafidePage(BaseModel):
    items: list[BonafideOut]
    total: int
    page_size: int
    semesters: list[int]  # which occur in the whole list


# --- Exams ---


def check_clock_time(value: time) -> time:
    if value.tzinfo:
        raise ValueError("must be a time without a time zone, such as 10:00")
    return value.replace(second=0, microsecond=0)


ClockTime = Annotated[time, AfterValidator(check_clock_time)]


class ExamUpdate(BaseModel):
    name: Name
    opens_on: date
    closes_on: date

    @model_validator(mode="after")
    def check_dates(self):
        if self.closes_on < self.opens_on:
            raise ValueError("The form cannot close before it opens")
        return self


class ExamCreate(ExamUpdate):
    academic_year: AcademicYear


class ExamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    academic_year: str
    opens_on: date
    closes_on: date
    state: Literal["upcoming", "open", "closed"]
    released: bool


class ExamListOut(ExamOut):
    paper_count: int
    submitted: int  # forms that wait for the admin
    approved: int


class PaperUpdate(BaseModel):
    date: date
    starts_at: ClockTime
    ends_at: ClockTime

    @model_validator(mode="after")
    def check_times(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("The paper must end after it starts")
        return self


class PaperCreate(PaperUpdate):
    subject_id: Id


class PaperOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject: SubjectListOut
    date: date
    starts_at: time
    ends_at: time


class ExamTimetableOut(BaseModel):
    exam: ExamOut
    papers: list[PaperOut]


class ExamFormOut(BaseModel):
    id: int
    number: str  # of the hall ticket
    status: ExamFormStatus
    created_at: datetime
    reject_reason: str | None
    exemption_reason: str | None
    student: StudentOut
    subjects: list[str]
    backlogs: list[str]
    issues: list[str]  # low attendance and overdue fees


class ExamDetailOut(ExamTimetableOut):
    forms: list[ExamFormOut]


class ApproveIn(BaseModel):
    exemption_reason: Reason | None = None


class ExamFormIn(BaseModel):
    """Only the backlog papers are chosen. Regular papers are always included."""

    backlog_paper_ids: Annotated[list[Id], Field(max_length=100)] = []


class MyPaperOut(PaperOut):
    backlog: bool
    chosen: bool


class MyExamFormOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    status: ExamFormStatus
    reject_reason: str | None


class MyExamOut(BaseModel):
    exam: ExamOut
    papers: list[MyPaperOut]
    issues: list[str]
    form: MyExamFormOut | None
    can_apply: bool
    can_download: bool


# --- Homework ("Assignments" in the app) ---


class HomeworkUpdate(BaseModel):
    title: Name
    instructions: LongText
    due_on: date
    allow_late: bool
    max_marks: Annotated[int, Field(ge=1, le=100)]


class HomeworkCreate(HomeworkUpdate):
    assignment_id: Id


class SubmissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    size: int
    submitted_at: datetime
    is_late: bool
    score: float | None  # None until it is marked
    feedback: str | None


class HomeworkOut(BaseModel):
    id: int
    title: str
    instructions: str
    due_on: date
    allow_late: bool
    max_marks: int
    assignment: AssignmentOut
    is_over: bool  # the due date has passed
    can_change: bool
    submitted: int | None = None  # for staff
    to_mark: int | None = None  # for staff
    submission: SubmissionOut | None = None  # for students: their own
    can_submit: bool = False


class HomeworkPage(BaseModel):
    items: list[HomeworkOut]
    total: int
    page_size: int
    semesters: list[int]  # which occur in the whole list


class HomeworkStudentOut(BaseModel):
    enrollment_id: int
    roll_number: str
    full_name: str
    submission: SubmissionOut | None


class HomeworkDetailOut(BaseModel):
    homework: HomeworkOut
    students: list[HomeworkStudentOut]


class SubmissionMarkIn(BaseModel):
    """No score takes the marks back, so that the student can submit again."""

    score: Annotated[Decimal, Field(ge=0, le=100, multiple_of=Decimal("0.5"))] | None
    feedback: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, max_length=1000, pattern=r"^[^\x00]*$"),
        ]
        | None
    ) = None
    # Which file the teacher marked, in case the student has replaced it since.
    submitted_at: datetime


# --- Teacher feedback ---


class FeedbackRoundUpdate(BaseModel):
    opens_on: date
    closes_on: date

    @model_validator(mode="after")
    def check_dates(self):
        if self.closes_on < self.opens_on:
            raise ValueError("The last day cannot be before the first day")
        return self


class FeedbackRoundCreate(FeedbackRoundUpdate):
    academic_year: AcademicYear
    odd_semesters: bool


class FeedbackRoundOut(BaseModel):
    id: int
    academic_year: str
    odd_semesters: bool
    opens_on: date
    closes_on: date
    status: Literal["planned", "open", "closed"]


class QuestionOut(BaseModel):
    key: str
    text: str


Rating = Annotated[int, Field(ge=1, le=5)]


class FeedbackIn(BaseModel):
    round_id: Id
    assignment_id: Id
    clarity: Rating
    preparation: Rating
    pace: Rating
    support: Rating
    fairness: Rating
    comment: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, max_length=1000, pattern=r"^[^\x00]*$"),
        ]
        | None
    ) = None


class FeedbackClassOut(BaseModel):
    round_id: int
    closes_on: date
    assignment: AssignmentOut
    given: bool


class MyFeedbackOut(BaseModel):
    questions: list[QuestionOut]
    min_responses: int
    classes: list[FeedbackClassOut]


class AverageOut(QuestionOut):
    average: float


class FeedbackResultOut(BaseModel):
    assignment: AssignmentOut
    responses: int
    # Empty until the round is closed and there are enough answers
    averages: list[AverageOut]
    overall: float | None
    comments: list[str]


class FeedbackResultsOut(BaseModel):
    round: FeedbackRoundOut
    min_responses: int
    classes: list[FeedbackResultOut]


# --- Academic calendar ---


class CalendarEventIn(BaseModel):
    title: Name
    kind: EventKind
    starts_on: date
    ends_on: date

    @model_validator(mode="after")
    def check_dates(self):
        if self.ends_on < self.starts_on:
            raise ValueError("The last day cannot be before the first day")
        if self.ends_on - self.starts_on > timedelta(days=366):
            raise ValueError("An event can be at most one year long")
        return self


class CalendarEventOut(CalendarEventIn):
    model_config = ConfigDict(from_attributes=True)

    id: int

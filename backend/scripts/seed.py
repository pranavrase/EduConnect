"""Create demo accounts and a small sample college.

Safe to run more than once.

Run from the backend folder:  python -m scripts.seed
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.academic import current_academic_year, year_dates
from app.config import settings
from app.database import SessionLocal
from app.grading import SCHEMES, Scheme
from app.models import (
    BonafideRequest,
    BonafideStatus,
    CalendarEvent,
    EventKind,
    Exam,
    ExamPaper,
    FeedbackReceipt,
    FeedbackResponse,
    FeedbackRound,
    Homework,
    Submission,
    Note,
    AttendanceRecord,
    ClassSession,
    Course,
    Department,
    Enrollment,
    Faculty,
    FeeStructure,
    Mark,
    Notice,
    Payment,
    PaymentMethod,
    Role,
    Semester,
    Student,
    StudentFee,
    Subject,
    SubjectAssignment,
    TimetableSlot,
    User,
)
from app.security import hash_password
from scripts.cse_scheme import add_cse_subjects

DEMO_USERS = [
    (settings.admin_email.lower(), "Demo Admin", Role.ADMIN),
    ("hod@educonnect.demo", "Demo HOD", Role.HOD),
    ("faculty@educonnect.demo", "Demo Faculty", Role.FACULTY),
    ("student@educonnect.demo", "Demo Student", Role.STUDENT),
    ("receptionist@educonnect.demo", "Demo Receptionist", Role.RECEPTIONIST),
]

# The departments of an engineering college: (name, code, [(course, code, semesters)]).
# The subjects of B.Tech CSE are in cse_scheme.py. The admin adds the others.
DEMO_STRUCTURE = [
    ("Computer Science & Engineering", "CSE", [
        ("B.Tech Computer Science & Engineering", "BTECH-CSE", 8),
    ]),
    ("Computer Science & Engineering (AIML)", "AIML", [
        ("B.Tech Computer Science & Engineering (AIML)", "BTECH-AIML", 8),
    ]),
    ("Artificial Intelligence & Data Science", "AIDS", [
        ("B.Tech Artificial Intelligence & Data Science", "BTECH-AIDS", 8),
    ]),
    ("Electronics & Telecommunication Engineering", "ENTC", [
        ("B.Tech Electronics & Telecommunication Engineering", "BTECH-ENTC", 8),
    ]),
    ("Electrical Engineering", "EE", [
        ("B.Tech Electrical Engineering", "BTECH-EE", 8),
    ]),
    ("Mechanical Engineering", "ME", [
        ("B.Tech Mechanical Engineering", "BTECH-ME", 8),
    ]),
    ("Civil Engineering", "CE", [
        ("B.Tech Civil Engineering", "BTECH-CE", 8),
    ]),
]


# Department code -> the word in the emails of its staff
DEMO_STAFF = {
    "AIML": "aiml", "AIDS": "aids", "ENTC": "entc", "EE": "electrical", "ME": "mechanical",
    "CE": "civil",
}


def seed_structure(db: Session) -> None:
    """Add sample data only to an empty college, never on top of real entries."""
    if db.scalar(select(Department).limit(1)):
        print("exists   college structure")
        return
    for department_name, department_code, courses in DEMO_STRUCTURE:
        department = Department(name=department_name, code=department_code)
        db.add(department)
        for name, code, semester_count in courses:
            course = Course(name=name, code=code, department=department)
            db.add(course)
            course.set_semester_count(semester_count)
            if code == "BTECH-CSE":
                add_cse_subjects(db, course)
    print("created  college structure")


# The semester 1 subjects that get a class: two theory subjects and a lab
DEMO_CLASSES = ["CS103", "CS102", "CS108"]
DEMO_CLASSMATES = ["Aarav Shah", "Diya Patel", "Kabir Singh", "Meera Iyer", "Rohan Das"]


def seed_people(db: Session) -> None:
    """Give the demo accounts a department, course, classes and classmates."""
    if db.scalar(select(Faculty).limit(1)) or db.scalar(select(Student).limit(1)):
        print("exists   people")
        return
    department = db.scalar(select(Department).where(Department.code == "CSE"))
    semester = db.scalar(
        select(Semester).join(Course).where(Course.code == "BTECH-CSE", Semester.number == 1)
    )
    if not department or not semester:
        print("skipped  people (the sample CSE department or its B.Tech course is missing)")
        return

    users = {
        user.role: user
        for user in db.scalars(select(User).where(User.email.in_([u[0] for u in DEMO_USERS])))
    }
    hod = Faculty(user=users[Role.HOD], department=department, employee_code="EMP001")
    teacher = Faculty(user=users[Role.FACULTY], department=department, employee_code="EMP002")
    password = hash_password(settings.demo_password)
    accounts = [users[Role.STUDENT]]
    for name in DEMO_CLASSMATES:
        email = f"{name.lower().replace(' ', '.')}@educonnect.demo"
        accounts.append(
            db.scalar(select(User).where(User.email == email))
            or User(
                email=email, full_name=name, role=Role.STUDENT, hashed_password=password
            )
        )
    students = [
        Student(user=account, semester=semester, section="A", roll_number=f"BCA{number:03}")
        for number, account in enumerate(accounts, start=1)
    ]
    db.add_all([hod, teacher, *students])
    # The HOD teaches the second subject; the demo faculty teaches the others.
    subjects = {subject.code: subject for subject in semester.subjects}
    for index, subject in enumerate(subjects[c] for c in DEMO_CLASSES if c in subjects):
        assignment = SubjectAssignment(
            subject=subject,
            faculty=hod if index == 1 else teacher,
            section="A",
            academic_year=current_academic_year(),
        )
        db.add_all(Enrollment(assignment=assignment, student=student) for student in students)
    print("created  people and classes")


def seed_department_staff(db: Session) -> None:
    """An HOD and a teacher for every sample department except CSE, which has them.

    Their emails are such as hod.civil@educonnect.demo. A department that already
    has staff is left alone.
    """
    password = hash_password(settings.demo_password)
    number = 2  # EMP001 and EMP002 are the CSE staff
    for code, word in DEMO_STAFF.items():
        department = db.scalar(select(Department).where(Department.code == code))
        codes = [f"EMP{number + 1:03}", f"EMP{number + 2:03}"]
        number += 2
        if not department:
            print(f"skipped  staff of {code} (no such department)")
            continue
        if db.scalar(select(Faculty.id).where(Faculty.department_id == department.id).limit(1)):
            print(f"exists   staff of {code}")
            continue
        for role, title, employee_code in zip((Role.HOD, Role.FACULTY), ("HOD", "Faculty"), codes):
            user = User(
                email=f"{role.value}.{word}@educonnect.demo", full_name=f"{code} {title}",
                role=role, hashed_password=password,
            )
            db.add(Faculty(user=user, department=department, employee_code=employee_code))
        print(f"created  staff of {code}")


def demo_assignments(db: Session) -> list[SubjectAssignment]:
    """This year's classes of the demo teachers that the demo student is in.

    The demo teachers may also have real classes, which must not get sample data.
    """
    demo_student = (
        select(Enrollment.assignment_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(User, User.id == Student.user_id)
        .where(User.email == "student@educonnect.demo")
    )
    return db.scalars(
        select(SubjectAssignment)
        .join(SubjectAssignment.faculty)
        .join(Faculty.user)
        .where(
            User.email.in_([u[0] for u in DEMO_USERS]),
            SubjectAssignment.academic_year == current_academic_year(),
            SubjectAssignment.id.in_(demo_student),
        )
        .order_by(SubjectAssignment.id)
    ).all()


def seed_attendance(db: Session) -> None:
    """Add 20 weekdays of attendance to the demo teachers' classes."""
    if db.scalar(select(ClassSession).limit(1)):
        print("exists   attendance")
        return
    assignments = demo_assignments(db)
    days, day = [], date.today()
    while len(days) < 20:
        day -= timedelta(days=1)
        if day.weekday() < 5:
            days.append(day)

    for index, assignment in enumerate(assignments):
        enrollments = db.scalars(
            select(Enrollment)
            .where(Enrollment.assignment_id == assignment.id)
            .order_by(Enrollment.student_id)
        ).all()
        for number, day in enumerate(reversed(days)):
            session = ClassSession(assignment=assignment, date=day, period=index % 10 + 1)
            for position, enrollment in enumerate(enrollments):
                # A fixed pattern: most students miss 1 class in 7. The first
                # student misses 2 in 5 of the second subject, to show the warning.
                if index == 1 and position == 0:
                    present = number % 5 not in (1, 3)
                else:
                    present = (number + position + index) % 7 != 0
                session.records.append(AttendanceRecord(enrollment=enrollment, present=present))
            if session.records:
                db.add(session)
    print("created  attendance" if assignments else "skipped  attendance (no demo classes)")


# One row per student with the marks of each class, in the order of its scheme
DEMO_MARKS = [
    [(8, 12, 13, 45), (7, 8, 9.5, 31), (22, 22)],
    [(9, 13, 12, 48), (8, 11, 12, 40), (21, 22)],
    [(7, 10, 11, 36), (6, 9, 8, 30), (18, 19.5)],
    [(10, 14, 15, 55), (9, 13, 14, 53), (24, 24)],
    [(6, 8, 7, 24), (5, 6, None, 18), (14, 15.5)],  # absent once, and fails
    [(8, 11, 10, 41), (7, 10, 9, 34), (19, 20.5)],
]


def seed_marks(db: Session) -> None:
    """Add published results to the demo teachers' classes."""
    if db.scalar(select(Mark).limit(1)):
        print("exists   marks")
        return
    assignments = demo_assignments(db)
    for index, assignment in enumerate(assignments[:3]):
        enrollments = db.scalars(
            select(Enrollment)
            .where(Enrollment.assignment_id == assignment.id)
            .order_by(Enrollment.student_id)
        ).all()
        for position, enrollment in enumerate(enrollments):
            scores = DEMO_MARKS[position % len(DEMO_MARKS)][index]
            db.add_all(
                Mark(
                    enrollment_id=enrollment.id,
                    component=component,
                    score=None if score is None else Decimal(str(score)),
                )
                for component, score in zip(SCHEMES[assignment.subject.scheme].parts, scores)
            )
        assignment.results_published = bool(enrollments)
    print("created  marks" if assignments else "skipped  marks (no demo classes)")


# (concession, payment) for each demo student. The fee is 45,000.
DEMO_PAYMENTS = [(0, 25000), (0, 45000), (5000, 40000), (0, None), (0, 45000), (0, 10000)]


def seed_fees(db: Session) -> None:
    """Charge the demo student's semester fee, some of it paid."""
    if db.scalar(select(FeeStructure).limit(1)):
        print("exists   fees")
        return
    admin = find_admin(db)
    demo = db.scalar(
        select(Student).join(Student.user).where(User.email == "student@educonnect.demo")
    )
    if not admin or not demo:
        print("skipped  fees (no demo admin or student)")
        return
    today = date.today()
    fee = FeeStructure(
        semester=demo.semester,
        academic_year=current_academic_year(),
        amount=Decimal(45000),
        due_date=today - timedelta(days=10),
    )
    students = db.scalars(
        select(Student)
        .join(Student.user)
        .where(Student.semester_id == demo.semester_id, User.email.like("%@educonnect.demo"))
        .order_by(Student.roll_number)
    ).all()
    for student, (concession, paid) in zip(students, DEMO_PAYMENTS):
        student_fee = StudentFee(
            fee_structure=fee, student=student, concession=Decimal(concession)
        )
        db.add(student_fee)
        if paid:
            db.add(
                Payment(
                    student_fee=student_fee,
                    amount=Decimal(paid),
                    method=PaymentMethod.UPI,
                    reference=f"DEMO-{student.roll_number}",
                    paid_on=today - timedelta(days=20),
                    recorded_by=admin,
                )
            )
    print("created  fees")


def seed_notices(db: Session) -> None:
    """One notice for each kind of audience."""
    if db.scalar(select(Notice).limit(1)):
        print("exists   notices")
        return
    admin = find_admin(db)
    hod = db.scalar(select(Faculty).join(Faculty.user).where(User.email == "hod@educonnect.demo"))
    teacher = select(Faculty.id).join(Faculty.user).where(User.email == "faculty@educonnect.demo")
    taught = db.scalar(
        select(SubjectAssignment)
        .where(SubjectAssignment.faculty_id.in_(teacher))
        .order_by(SubjectAssignment.id)
    )
    if not admin or not hod or not taught:
        print("skipped  notices (no demo accounts or classes)")
        return
    now = datetime.now(timezone.utc)
    db.add_all(
        [
            Notice(
                title="Library open until 8 pm",
                body="The library stays open until 8 pm during the exam weeks.",
                author=admin,
                created_at=now - timedelta(days=3),
            ),
            Notice(
                title="Project topics due on Friday",
                body="Final year students, please give your project topic to your guide by Friday.",
                department=hod.department,
                author=hod.user,
                created_at=now - timedelta(days=2),
            ),
            Notice(
                title="Unit Test 2 syllabus",
                body="Unit Test 2 covers:\n- Arrays and strings\n- Functions\n- Pointers",
                assignment=taught,
                author=taught.faculty.user,
                created_at=now - timedelta(days=1),
            ),
        ]
    )
    print("created  notices")


# For each demo class: its room and its (weekday, periods). Monday is 1.
DEMO_TIMETABLE = [
    ("101", [(1, [1]), (2, [2]), (3, [1]), (4, [3]), (5, [1]), (6, [1])]),
    ("101", [(1, [2]), (2, [1]), (3, [3]), (4, [1]), (5, [2]), (6, [2])]),
    ("LAB 1", [(1, [3, 4]), (3, [5, 6]), (5, [3, 4])]),
]


def seed_timetable(db: Session) -> None:
    if db.scalar(select(TimetableSlot).limit(1)):
        print("exists   timetable")
        return
    assignments = demo_assignments(db)
    # Other classes could clash, so use only the classes that the seed made.
    if len(assignments) != len(DEMO_TIMETABLE):
        print("skipped  timetable (the demo classes were changed)")
        return
    for assignment, (room, days) in zip(assignments, DEMO_TIMETABLE):
        db.add_all(
            TimetableSlot(assignment=assignment, weekday=weekday, period=period, room=room)
            for weekday, day_periods in days
            for period in day_periods
        )
    print("created  timetable")


def sample_pdf(title: str) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.multi_cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(0, 8, "This is a sample file. Teachers upload their own notes here.")
    return bytes(pdf.output())


def seed_notes(db: Session) -> None:
    if db.scalar(select(Note.id).limit(1)):
        print("exists   e-notes")
        return
    for assignment in demo_assignments(db):
        content = sample_pdf(f"{assignment.subject.name}: unit 1")
        db.add(
            Note(
                assignment=assignment, title="Unit 1 introduction", size=len(content),
                content=content,
            )
        )
    print("created  e-notes")


def seed_bonafide(db: Session) -> None:
    """One application for the HOD to approve and one for the receptionist to issue."""
    if db.scalar(select(BonafideRequest.id).limit(1)):
        print("exists   bonafide applications")
        return
    hod = db.scalar(select(User).where(User.email == "hod@educonnect.demo"))
    samples = [
        ("Bank account opening", BonafideStatus.PENDING, None),
        ("Scholarship form", BonafideStatus.APPROVED, hod),
    ]
    for name, (purpose, status, approver) in zip(DEMO_CLASSMATES, samples):
        student = db.scalar(select(Student).join(Student.user).where(User.full_name == name))
        if student:
            db.add(
                BonafideRequest(
                    student=student, purpose=purpose, status=status, approved_by=approver
                )
            )
    print("created  bonafide applications")


def seed_exam(db: Session) -> None:
    """An open exam: semester 2 for the demo students, with semester 1 as backlogs."""
    if db.scalar(select(Exam.id).limit(1)):
        print("exists   exam")
        return
    year = current_academic_year()
    subjects = db.scalars(
        select(Subject)
        .join(Subject.semester)
        .join(Semester.course)
        .where(
            Course.code == "BTECH-CSE",
            Semester.number.in_([1, 2]),
            # Labs have no paper.
            Subject.scheme.in_([Scheme.THEORY_100, Scheme.THEORY_50]),
        )
        .order_by(Semester.number.desc(), Subject.code)
    ).all()
    teacher = db.scalar(
        select(Faculty).join(Faculty.user).where(User.email == "faculty@educonnect.demo")
    )
    students = db.scalars(
        select(Student)
        .join(Student.user)
        .join(Student.semester)
        .join(Semester.course)
        .where(Course.code == "BTECH-CSE", User.email.like("%@educonnect.demo"))
    ).all()
    if not teacher or not students or not any(s.semester_number == 2 for s in subjects):
        print("skipped  exam (the sample course or people are missing)")
        return
    for subject in subjects:
        taught = db.scalar(
            select(SubjectAssignment.id).where(
                SubjectAssignment.subject_id == subject.id,
                SubjectAssignment.academic_year == year,
            )
        )
        if subject.semester_number == 2 and not taught:
            assignment = SubjectAssignment(
                subject=subject, faculty=teacher, section="A", academic_year=year
            )
            db.add_all(Enrollment(assignment=assignment, student=s) for s in students)
    today = date.today()
    exam = Exam(
        name="End Sem Exam", academic_year=year, opens_on=today,
        closes_on=today + timedelta(days=14),
    )
    # From three weeks from now, every second day, but never on a Sunday
    days = (today + timedelta(days=21 + 2 * index) for index in range(2 * len(subjects)))
    exam.papers = [
        ExamPaper(subject=subject, date=day, starts_at=time(10), ends_at=time(13))
        for subject, day in zip(subjects, (day for day in days if day.isoweekday() != 7))
    ]
    db.add(exam)
    print("created  exam")


def seed_homework(db: Session) -> None:
    """One assignment that is open and one with work to mark."""
    if db.scalar(select(Homework.id).limit(1)):
        print("exists   assignments")
        return
    teaching = [
        a for a in demo_assignments(db) if a.faculty.user.email == "faculty@educonnect.demo"
    ]
    if not teaching:
        print("skipped  assignments (no demo classes)")
        return
    today = date.today()
    db.add(
        Homework(
            assignment=teaching[0], title="Loops and patterns",
            instructions="Write programs 1 to 5 from the lab manual.\n"
            "Upload one PDF with the code and the output.",
            due_on=today + timedelta(days=7), allow_late=True, max_marks=10,
        )
    )
    past = Homework(
        assignment=teaching[0], title="Variables and data types",
        instructions="Answer the questions at the end of unit 1.",
        due_on=today - timedelta(days=3), allow_late=True, max_marks=10,
    )
    db.add(past)
    enrollments = db.scalars(
        select(Enrollment)
        .where(Enrollment.assignment_id == teaching[0].id)
        .order_by(Enrollment.student_id)
    ).all()
    now = datetime.now(timezone.utc)
    # (days ago, marks, feedback) for the first students. The others sent nothing.
    samples = [(5, 8, "Good. Explain question 4 in more detail."), (4, None, None), (1, None, None)]
    for enrollment, (days, score, feedback) in zip(enrollments, samples):
        content = sample_pdf("Variables and data types: answers")
        db.add(
            Submission(
                homework=past, enrollment=enrollment, content=content, size=len(content),
                submitted_at=now - timedelta(days=days), score=score, feedback=feedback,
            )
        )
    print("created  assignments")


# clarity, preparation, pace, support, fairness and a comment
DEMO_FEEDBACK = [
    (5, 5, 4, 5, 4, "The examples in class make hard topics easy."),
    (4, 5, 3, 4, 4, "Please go a little slower before the unit tests."),
    (4, 4, 4, 5, 5, None),
    (3, 4, 3, 4, 4, "More practice questions would help."),
    (5, 4, 4, 4, 5, None),
]


def seed_feedback(db: Session) -> None:
    """A closed round with results for semester 1 and an open one for semester 2"""
    if db.scalar(select(FeedbackRound.id).limit(1)):
        print("exists   feedback")
        return
    today = date.today()
    year = current_academic_year()
    closed = FeedbackRound(
        academic_year=year, odd_semesters=True,
        opens_on=today - timedelta(days=20), closes_on=today - timedelta(days=6),
    )
    db.add(closed)
    db.add(
        FeedbackRound(
            academic_year=year, odd_semesters=False,
            opens_on=today, closes_on=today + timedelta(days=14),
        )
    )
    db.flush()
    enrollments = db.scalars(
        select(Enrollment)
        .join(Enrollment.assignment)
        .join(SubjectAssignment.subject)
        .join(Subject.semester)
        .join(Semester.course)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Student.user)
        .where(
            Course.code == "BTECH-CSE",
            Semester.number == 1,
            SubjectAssignment.academic_year == year,
            User.email.in_(
                [f"{name.lower().replace(' ', '.')}@educonnect.demo" for name in DEMO_CLASSMATES]
            ),
        )
    ).all()
    answers: dict[int, int] = {}  # how many so far for each class
    for enrollment in enrollments:
        class_id = enrollment.assignment_id
        number = answers.get(class_id, 0)
        answers[class_id] = number + 1
        clarity, preparation, pace, support, fairness, comment = DEMO_FEEDBACK[
            number % len(DEMO_FEEDBACK)
        ]
        # Not the same numbers for every class
        order = list(answers).index(class_id) % 3
        clarity -= order == 1
        fairness -= order == 2
        db.add(FeedbackReceipt(round_id=closed.id, enrollment_id=enrollment.id))
        db.add(
            FeedbackResponse(
                round_id=closed.id, assignment_id=class_id, clarity=clarity,
                preparation=preparation, pace=pace, support=support, fairness=fairness,
                comment=comment,
            )
        )
    print("created  feedback")


def seed_calendar(db: Session) -> None:
    if db.scalar(select(CalendarEvent.id).limit(1)):
        print("exists   calendar")
        return
    year = current_academic_year()
    first, last = year_dates(year)
    # Only holidays with the same date every year
    days = [
        ("Independence Day", EventKind.HOLIDAY, date(first.year, 8, 15), 1),
        ("Gandhi Jayanti", EventKind.HOLIDAY, date(first.year, 10, 2), 1),
        ("Christmas", EventKind.HOLIDAY, date(first.year, 12, 25), 1),
        ("Even semesters begin", EventKind.EVENT, date(last.year, 1, 4), 1),
        ("Republic Day", EventKind.HOLIDAY, date(last.year, 1, 26), 1),
        ("Tech fest", EventKind.EVENT, date(last.year, 2, 18), 3),
        ("Maharashtra Day", EventKind.HOLIDAY, date(last.year, 5, 1), 1),
    ]
    db.add_all(
        CalendarEvent(title=t, kind=kind, starts_on=day, ends_on=day + timedelta(days=length - 1))
        for t, kind, day, length in days
    )
    exam = db.scalar(select(Exam).where(Exam.academic_year == year).limit(1))
    if exam and exam.papers:
        dates = [paper.date for paper in exam.papers]
        db.add(
            CalendarEvent(
                title=exam.name, kind=EventKind.EXAM, starts_on=min(dates), ends_on=max(dates)
            )
        )
    print("created  calendar")


def find_admin(db: Session) -> User | None:
    return db.scalar(select(User).where(User.role == Role.ADMIN).order_by(User.id).limit(1))


def main() -> None:
    if not settings.demo_password:
        raise SystemExit("Set DEMO_PASSWORD in backend/.env first.")
    with SessionLocal() as db:
        for email, name, role in DEMO_USERS:
            # The admin may have changed the email. A second admin must not appear.
            found = User.role == role if role == Role.ADMIN else User.email == email
            if user := db.scalar(select(User).where(found).limit(1)):
                print(f"exists   {user.email}")
                continue
            db.add(
                User(
                    email=email,
                    full_name=name,
                    role=role,
                    hashed_password=hash_password(settings.demo_password),
                )
            )
            print(f"created  {email}")
        seed_structure(db)
        db.flush()
        seed_people(db)
        db.flush()
        seed_department_staff(db)
        seed_attendance(db)
        seed_marks(db)
        seed_fees(db)
        seed_notices(db)
        seed_timetable(db)
        seed_notes(db)
        seed_bonafide(db)
        seed_exam(db)
        seed_homework(db)
        seed_feedback(db)
        seed_calendar(db)
        db.commit()


if __name__ == "__main__":
    main()

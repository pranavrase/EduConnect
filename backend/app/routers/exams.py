"""Exams: the exam timetable, exam forms and hall tickets.

1. The admin creates an exam with papers, and the days the form is open.
2. Students send the form. Regular papers are always in it, backlogs are chosen.
3. The admin approves or rejects each form.
4. After the form closes, the admin releases the hall tickets.

Every change first locks the exam's row, so changes to one exam happen one
after the other and always see each other's result.
"""

from collections import Counter
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import Select, func, select, true
from sqlalchemy.orm import Session, joinedload, selectinload

from app.crud import get_or_404, save
from app.deps import CurrentUser, DbSession, require_roles
from app.exams import find_issues, find_overlap, subjects_to_write
from app.halltickets import build_hall_ticket
from app.models import (
    Course,
    Enrollment,
    Exam,
    ExamForm,
    ExamFormPaper,
    ExamFormStatus,
    ExamPaper,
    Faculty,
    Role,
    Semester,
    Student,
    Subject,
    SubjectAssignment,
    User,
)
from app.pdf import pdf_response
from app.routers.fees import conflict
from app.schemas import (
    ApproveIn,
    ExamCreate,
    ExamDetailOut,
    ExamFormIn,
    ExamFormOut,
    ExamListOut,
    ExamOut,
    ExamTimetableOut,
    ExamUpdate,
    Id,
    MyExamFormOut,
    MyExamOut,
    MyPaperOut,
    PaperCreate,
    PaperOut,
    PaperUpdate,
    ReasonIn,
    StudentOut,
)

router = APIRouter(tags=["Exams"])
admin_only = Depends(require_roles(Role.ADMIN))

SUBMITTED = ExamFormStatus.SUBMITTED
APPROVED = ExamFormStatus.APPROVED
REJECTED = ExamFormStatus.REJECTED
EXAM_DUPLICATE = "This academic year already has an exam with this name"
RELEASED = "The hall tickets are released. Take them back before changing the exam."

with_course = joinedload(ExamPaper.subject).joinedload(Subject.semester).joinedload(Semester.course)


def lock_exam(db: Session, exam_id: int) -> Exam:
    exam = get_or_404(db, Exam, exam_id)
    db.refresh(exam, with_for_update=True)
    return exam


def lock_unreleased(db: Session, exam_id: int) -> Exam:
    exam = lock_exam(db, exam_id)
    if exam.released:
        raise conflict(RELEASED)
    return exam


def form_query() -> Select[tuple[ExamForm]]:
    return select(ExamForm).options(
        joinedload(ExamForm.student).options(
            joinedload(Student.user),
            joinedload(Student.semester).joinedload(Semester.course),
        ),
        selectinload(ExamForm.papers).joinedload(ExamFormPaper.paper).options(with_course),
    )


def form_issues(db: Session, exam: Exam, forms: list[ExamForm]) -> dict[int, list[str]]:
    """{student id: issues} for the forms of one exam"""
    return find_issues(
        db,
        exam,
        {
            form.student_id: {p.paper.subject_id for p in form.papers if not p.backlog}
            for form in forms
        },
    )


# --- Exams (admin) ---


@router.get("/exams", dependencies=[admin_only])
def list_exams(db: DbSession, department_id: Id | None = None) -> list[ExamListOut]:
    """Every exam. With a department, only its papers and its students' forms are counted."""
    in_department = true() if department_id is None else Course.department_id == department_id
    papers = Counter(
        db.scalars(
            select(ExamPaper.exam_id)
            .join(ExamPaper.subject)
            .join(Subject.semester)
            .join(Semester.course)
            .where(in_department)
        )
    )
    forms = {
        (exam_id, form_status): count
        for exam_id, form_status, count in db.execute(
            select(ExamForm.exam_id, ExamForm.status, func.count())
            .join(ExamForm.student)
            .join(Student.semester)
            .join(Semester.course)
            .where(in_department)
            .group_by(ExamForm.exam_id, ExamForm.status)
        )
    }
    return [
        ExamListOut(
            **ExamOut.model_validate(exam).model_dump(),
            paper_count=papers[exam.id],
            submitted=forms.get((exam.id, SUBMITTED), 0),
            approved=forms.get((exam.id, APPROVED), 0),
        )
        for exam in db.scalars(select(Exam).order_by(Exam.opens_on.desc(), Exam.id.desc()))
    ]


@router.post("/exams", status_code=status.HTTP_201_CREATED, dependencies=[admin_only])
def create_exam(data: ExamCreate, db: DbSession) -> ExamOut:
    exam = Exam(**data.model_dump())
    db.add(exam)
    save(db, duplicate=EXAM_DUPLICATE)
    return ExamOut.model_validate(exam)


@router.get("/exams/timetable")
def exam_timetables(
    db: DbSession, user: User = Depends(require_roles(Role.HOD, Role.FACULTY))
) -> list[ExamTimetableOut]:
    """The papers of the teacher's own department, newest exam first."""
    papers = db.scalars(
        select(ExamPaper)
        .join(ExamPaper.exam)
        .join(ExamPaper.subject)
        .join(Subject.semester)
        .join(Semester.course)
        .where(
            Course.department_id.in_(
                select(Faculty.department_id).where(Faculty.user_id == user.id)
            )
        )
        .options(with_course, joinedload(ExamPaper.exam))
        .order_by(Exam.opens_on.desc(), Exam.id.desc(), ExamPaper.date, ExamPaper.starts_at)
    )
    exams: dict[Exam, list[ExamPaper]] = {}
    for paper in papers:
        exams.setdefault(paper.exam, []).append(paper)
    return [
        ExamTimetableOut(
            exam=ExamOut.model_validate(exam),
            papers=[PaperOut.model_validate(paper) for paper in rows],
        )
        for exam, rows in exams.items()
    ]


@router.get("/exams/{exam_id}", dependencies=[admin_only])
def get_exam(exam_id: Id, db: DbSession) -> ExamDetailOut:
    exam = get_or_404(db, Exam, exam_id)
    papers = db.scalars(
        select(ExamPaper)
        .where(ExamPaper.exam_id == exam.id)
        .options(with_course)
        .order_by(ExamPaper.date, ExamPaper.starts_at, ExamPaper.id)
    )
    forms = db.scalars(
        form_query()
        .join(ExamForm.student)
        .where(ExamForm.exam_id == exam.id)
        .order_by(Student.roll_number)
    ).all()
    issues = form_issues(db, exam, forms)
    return ExamDetailOut(
        exam=ExamOut.model_validate(exam),
        papers=[PaperOut.model_validate(paper) for paper in papers],
        forms=[form_out(form, issues.get(form.student_id, [])) for form in forms],
    )


@router.put("/exams/{exam_id}", dependencies=[admin_only])
def update_exam(exam_id: Id, data: ExamUpdate, db: DbSession) -> ExamOut:
    exam = lock_unreleased(db, exam_id)
    first_paper = min((paper.date for paper in exam.papers), default=None)
    if first_paper and data.closes_on >= first_paper:
        raise conflict(f"The form must close before the first paper on {first_paper:%d %b %Y}")
    for field, value in data.model_dump().items():
        setattr(exam, field, value)
    save(db, duplicate=EXAM_DUPLICATE)
    return ExamOut.model_validate(exam)


@router.delete(
    "/exams/{exam_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[admin_only]
)
def delete_exam(exam_id: Id, db: DbSession) -> None:
    db.delete(lock_exam(db, exam_id))
    save(db, in_use="Students have sent forms for this exam, so it cannot be deleted.")


@router.post("/exams/{exam_id}/release", dependencies=[admin_only])
def release_hall_tickets(exam_id: Id, db: DbSession) -> ExamOut:
    """Let students with an approved form download their hall ticket."""
    exam = lock_exam(db, exam_id)
    if exam.state != "closed":
        raise conflict("Hall tickets can be released after the form has closed")
    if not exam.papers:
        raise conflict("Add the papers first")
    exam.released = True
    save(db)
    return ExamOut.model_validate(exam)


@router.post("/exams/{exam_id}/take-back", dependencies=[admin_only])
def take_back_hall_tickets(exam_id: Id, db: DbSession) -> ExamOut:
    """Stop the downloads, for example to correct the timetable."""
    exam = lock_exam(db, exam_id)
    exam.released = False
    save(db)
    return ExamOut.model_validate(exam)


# --- Papers (admin) ---


def check_time(db: Session, exam: Exam, paper: ExamPaper) -> None:
    """The paper must be after the form closes, and clash with nobody's papers."""
    if paper.date <= exam.closes_on:
        raise conflict(f"Papers must be after the form closes on {exam.closes_on:%d %b %Y}")
    # "2026-27" covers dates in 2026 and 2027. This catches a mistyped year.
    if paper.date.year - int(exam.academic_year[:4]) not in (0, 1):
        raise conflict(f"This exam belongs to the year {exam.academic_year}")
    for other in exam.papers:
        if other is paper or not other.overlaps(paper):
            continue
        if other.subject.semester_id == paper.subject.semester_id:
            raise conflict(f"{other.subject.name} of the same semester is at this time")
        # Another semester matters only if somebody writes both.
        writers = [
            select(ExamForm.student_id)
            .join(ExamForm.papers)
            .where(ExamFormPaper.paper_id == item.id, ExamForm.status != REJECTED)
            for item in (paper, other)
        ]
        if db.scalar(writers[0].intersect(writers[1]).limit(1)):
            raise conflict(f"Some students also write {other.subject.name} at this time")


@router.post(
    "/exams/{exam_id}/papers", status_code=status.HTTP_201_CREATED, dependencies=[admin_only]
)
def add_paper(exam_id: Id, data: PaperCreate, db: DbSession) -> PaperOut:
    exam = lock_unreleased(db, exam_id)
    subject = get_or_404(db, Subject, data.subject_id)
    applied = select(ExamForm.student_id).where(
        ExamForm.exam_id == exam.id, ExamForm.status != REJECTED
    )
    if db.scalar(
        select(Enrollment.id)
        .join(Enrollment.assignment)
        .where(
            Enrollment.student_id.in_(applied),
            SubjectAssignment.subject_id == subject.id,
            SubjectAssignment.academic_year == exam.academic_year,
            SubjectAssignment.results_published.is_(False),
        )
        .limit(1)
    ):
        raise conflict(
            "Students of this subject have already sent the form without this paper. "
            "Reject their forms first, so that they apply again."
        )
    paper = ExamPaper(**data.model_dump(exclude={"subject_id"}), subject=subject)
    check_time(db, exam, paper)
    paper.exam_id = exam.id
    db.add(paper)
    save(db, duplicate="This subject already has a paper in this exam")
    return PaperOut.model_validate(paper)


@router.put("/exam-papers/{paper_id}", dependencies=[admin_only])
def move_paper(paper_id: Id, data: PaperUpdate, db: DbSession) -> PaperOut:
    paper = find_paper(db, paper_id)
    exam = lock_unreleased(db, paper.exam_id)
    for field, value in data.model_dump().items():
        setattr(paper, field, value)
    with db.no_autoflush:
        check_time(db, exam, paper)
    save(db)
    return PaperOut.model_validate(paper)


@router.delete(
    "/exam-papers/{paper_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[admin_only]
)
def delete_paper(paper_id: Id, db: DbSession) -> None:
    paper = find_paper(db, paper_id)
    lock_unreleased(db, paper.exam_id)
    db.delete(paper)
    save(db, in_use="Students have sent forms with this paper, so it cannot be deleted.")


def find_paper(db: Session, paper_id: int) -> ExamPaper:
    paper = db.get(ExamPaper, paper_id)
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")
    return paper


# --- Forms (admin) ---


def form_out(form: ExamForm, issues: list[str]) -> ExamFormOut:
    papers = sorted(form.papers, key=lambda p: (p.paper.date, p.paper.starts_at))
    return ExamFormOut(
        id=form.id,
        number=form.number,
        status=form.status,
        created_at=form.created_at,
        reject_reason=form.reject_reason,
        exemption_reason=form.exemption_reason,
        student=StudentOut.model_validate(form.student),
        subjects=[p.paper.subject.name for p in papers if not p.backlog],
        backlogs=[p.paper.subject.name for p in papers if p.backlog],
        issues=issues,
    )


def find_form(db: Session, form_id: int) -> ExamForm:
    form = db.scalar(form_query().where(ExamForm.id == form_id))
    if form is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exam form not found")
    return form


def lock_form(db: Session, form_id: int) -> ExamForm:
    form = find_form(db, form_id)
    lock_exam(db, form.exam_id)
    # It may have changed while waiting for the lock.
    db.refresh(form, ["status", "papers"])
    return form


@router.post("/exam-forms/{form_id}/approve", dependencies=[admin_only])
def approve_form(form_id: Id, data: ApproveIn, db: DbSession) -> ExamFormOut:
    """Approve a form. If something stands in the way, a written reason is needed."""
    form = lock_form(db, form_id)
    if form.status == APPROVED:
        raise conflict("This form is already approved")
    issues = form_issues(db, form.exam, [form]).get(form.student_id, [])
    if issues and not data.exemption_reason:
        raise conflict(f"{'. '.join(issues)}. Give a reason to approve the form anyway.")
    if clash := find_overlap(p.paper for p in form.papers):
        raise conflict(f"{clash[0].subject.name} and {clash[1].subject.name} are at the same time")
    form.status = APPROVED
    form.reject_reason = None
    form.exemption_reason = data.exemption_reason if issues else None
    save(db)
    return form_out(form, issues)


@router.post("/exam-forms/{form_id}/reject", dependencies=[admin_only])
def reject_form(form_id: Id, data: ReasonIn, db: DbSession) -> ExamFormOut:
    """Reject a form. The student can correct it and send it again while it is open."""
    form = lock_form(db, form_id)
    if form.status == REJECTED:
        raise conflict("This form is already rejected")
    if form.status == APPROVED and form.exam.released:
        raise conflict("The student may already have the hall ticket. Take them back first.")
    form.status = REJECTED
    form.reject_reason = data.reason
    form.exemption_reason = None
    save(db)
    return form_out(form, form_issues(db, form.exam, [form]).get(form.student_id, []))


# --- Students ---


def get_student(db: DbSession, user: User = Depends(require_roles(Role.STUDENT))) -> Student:
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Your student record is not set up yet")
    return student


def my_exam(db: Session, exam: Exam, student: Student) -> MyExamOut | None:
    """The exam as this student sees it, or None if it is not for them."""
    form = db.scalar(
        form_query().where(ExamForm.exam_id == exam.id, ExamForm.student_id == student.id)
    )
    chosen = {p.paper_id: p.backlog for p in form.papers} if form else {}
    if form and (form.status == APPROVED or exam.state == "closed"):
        offered = chosen
    else:
        subjects = subjects_to_write(db, exam, student.id)
        offered = {
            paper.id: subjects[paper.subject_id]
            for paper in exam.papers
            if paper.subject_id in subjects
        }
    papers = [paper for paper in exam.papers if paper.id in offered]
    # Without a form, an exam that is over is not worth showing.
    if not papers or (form is None and papers[-1].date < date.today()):
        return None
    regular = {paper.subject_id for paper in papers if not offered[paper.id]}
    is_approved = form is not None and form.status == APPROVED
    return MyExamOut(
        exam=ExamOut.model_validate(exam),
        papers=[
            MyPaperOut(
                **PaperOut.model_validate(paper).model_dump(),
                backlog=offered[paper.id],
                chosen=paper.id in chosen,
            )
            for paper in papers
        ],
        issues=[]
        if is_approved
        else find_issues(db, exam, {student.id: regular}).get(student.id, []),
        form=MyExamFormOut.model_validate(form) if form else None,
        can_apply=exam.state == "open" and not is_approved,
        can_download=is_approved and exam.released,
    )


@router.get("/my/exams")
def my_exams(db: DbSession, student: Student = Depends(get_student)) -> list[MyExamOut]:
    """The exams the logged-in student can write, newest first."""
    exams = db.scalars(
        select(Exam)
        .options(selectinload(Exam.papers).options(with_course))
        .order_by(Exam.opens_on.desc(), Exam.id.desc())
    )
    return [mine for exam in exams if (mine := my_exam(db, exam, student))]


@router.put("/my/exams/{exam_id}/form")
def send_form(
    exam_id: Id, data: ExamFormIn, db: DbSession, student: Student = Depends(get_student)
) -> MyExamOut:
    """Send the exam form, or send it again with other backlog papers."""
    exam = lock_exam(db, exam_id)
    subjects = subjects_to_write(db, exam, student.id)
    offered = {p.id: p for p in exam.papers if p.subject_id in subjects}
    if not offered:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exam not found")
    if exam.state != "open":
        raise conflict("The form is not open today")
    backlogs = {id_ for id_, paper in offered.items() if subjects[paper.subject_id]}
    if not backlogs.issuperset(data.backlog_paper_ids):
        raise conflict("One of these papers is not your backlog. Reload the page.")
    # Regular papers are added here, so a student cannot leave one out.
    chosen = (offered.keys() - backlogs) | set(data.backlog_paper_ids)
    if not chosen:
        raise conflict("Choose at least one paper")
    if clash := find_overlap(offered[id_] for id_ in chosen):
        raise conflict(
            f"{clash[0].subject.name} and {clash[1].subject.name} are at the same time. "
            "Ask the college office."
        )
    form = db.scalar(
        select(ExamForm).where(ExamForm.exam_id == exam.id, ExamForm.student_id == student.id)
    )
    if form is None:
        form = ExamForm(exam=exam, student=student)
        db.add(form)
    elif form.status == APPROVED:
        raise conflict("Your form is already approved")
    form.status = SUBMITTED
    form.reject_reason = None
    kept = {item.paper_id: item for item in form.papers if item.paper_id in chosen}
    for id_, item in kept.items():
        item.backlog = id_ in backlogs
    form.papers = [
        *kept.values(),
        *(
            ExamFormPaper(paper=offered[id_], backlog=id_ in backlogs)
            for id_ in chosen - kept.keys()
        ),
    ]
    save(db)
    return my_exam(db, exam, student)


@router.get("/exam-forms/{form_id}/hall-ticket")
def download_hall_ticket(form_id: Id, db: DbSession, user: CurrentUser) -> Response:
    """The hall ticket as a PDF, for the admin or the student it belongs to."""
    form = db.scalar(form_query().where(ExamForm.id == form_id))
    if form is None or (user.role != Role.ADMIN and form.student.user_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hall ticket not found")
    if form.status != APPROVED or not form.exam.released:
        raise conflict("This hall ticket is not released yet")
    return pdf_response(build_hall_ticket(form), f"{form.number}.pdf")

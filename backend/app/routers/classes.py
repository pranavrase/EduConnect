"""Classes (subject assignments) and the students enrolled in them.

The admin manages every class. Faculty and HODs can open only the classes they
teach, and students see only the classes they are enrolled in.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session, joinedload

from app.crud import get_or_404, save
from app.deps import CurrentUser, DbSession, require_roles
from app.models import (
    Course,
    Enrollment,
    Faculty,
    Role,
    Semester,
    Student,
    Subject,
    SubjectAssignment,
    User,
)
from app.schemas import (
    AssignmentCreate,
    AssignmentDetailOut,
    AssignmentOut,
    AssignmentUpdate,
    CourseBrief,
    EnrolledCount,
    EnrolledStudentOut,
    EnrollmentIn,
    Id,
    SubjectBrief,
    TeacherOut,
)
from app.timetable import check_new_teacher, lock_timetable

router = APIRouter(tags=["Classes"])
admin_only = Depends(require_roles(Role.ADMIN))
CLASS_NOT_FOUND = "Class not found"


def assignment_query() -> Select[tuple[SubjectAssignment]]:
    """Classes with everything needed to show them, newest year first."""
    return (
        select(SubjectAssignment)
        .join(SubjectAssignment.subject)
        .join(Subject.semester)
        .join(Semester.course)
        .options(
            joinedload(SubjectAssignment.subject)
            .joinedload(Subject.semester)
            .joinedload(Semester.course),
            joinedload(SubjectAssignment.faculty).joinedload(Faculty.user),
        )
        .order_by(
            SubjectAssignment.academic_year.desc(),
            Course.code,
            Semester.number,
            Subject.code,
            SubjectAssignment.section,
        )
    )


def assignment_out(assignment: SubjectAssignment) -> AssignmentOut:
    return AssignmentOut(
        id=assignment.id,
        section=assignment.section,
        academic_year=assignment.academic_year,
        semester_number=assignment.semester_number,
        student_count=assignment.student_count,
        results_published=assignment.results_published,
        subject=SubjectBrief.model_validate(assignment.subject),
        course=CourseBrief.model_validate(assignment.course),
        teacher=TeacherOut(
            id=assignment.faculty.id, full_name=assignment.faculty.user.full_name
        ),
    )


# --- Lists: each role gets its own ---


@router.get("/assignments", dependencies=[admin_only])
def list_assignments(db: DbSession) -> list[AssignmentOut]:
    """Every class in the college."""
    return [assignment_out(a) for a in db.scalars(assignment_query())]


@router.get("/my/classes")
def my_classes(
    db: DbSession, user: User = Depends(require_roles(Role.FACULTY, Role.HOD))
) -> list[AssignmentOut]:
    """The classes the logged-in faculty member or HOD teaches."""
    query = (
        assignment_query()
        .join(SubjectAssignment.faculty)
        .where(Faculty.user_id == user.id)
    )
    return [assignment_out(a) for a in db.scalars(query)]


@router.get("/my/subjects")
def my_subjects(
    db: DbSession, user: User = Depends(require_roles(Role.STUDENT))
) -> list[AssignmentOut]:
    """The classes the logged-in student is enrolled in."""
    query = (
        assignment_query()
        .join(Enrollment, Enrollment.assignment_id == SubjectAssignment.id)
        .join(Enrollment.student)
        .where(Student.user_id == user.id)
    )
    return [assignment_out(a) for a in db.scalars(query)]


# --- One class ---


def can_open(assignment: SubjectAssignment, user: User) -> bool:
    """Ownership check: the admin, or the teacher of this very class."""
    return user.role == Role.ADMIN or assignment.faculty.user_id == user.id


def get_visible_assignment(
    assignment_id: Id, db: DbSession, user: CurrentUser
) -> SubjectAssignment:
    """Load a class that this user may open.

    Everyone else gets the same 404 as for a class that does not exist, so
    changing the id in the URL reveals nothing.
    """
    assignment = get_or_404(db, SubjectAssignment, assignment_id)
    if not can_open(assignment, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, CLASS_NOT_FOUND)
    return assignment


@router.get("/assignments/{assignment_id}")
def get_assignment(
    db: DbSession, assignment: SubjectAssignment = Depends(get_visible_assignment)
) -> AssignmentDetailOut:
    """Return a class with its enrolled students."""
    rows = db.execute(
        select(Enrollment.id, Student.roll_number, User.full_name, User.email)
        .join(Enrollment.student)
        .join(Student.user)
        .where(Enrollment.assignment_id == assignment.id)
        .order_by(Student.roll_number)
    )
    return AssignmentDetailOut(
        **assignment_out(assignment).model_dump(),
        students=[
            EnrolledStudentOut(enrollment_id=id_, roll_number=roll, full_name=name, email=email)
            for id_, roll, name, email in rows
        ],
    )


@router.post(
    "/assignments", dependencies=[admin_only], status_code=status.HTTP_201_CREATED
)
def create_assignment(data: AssignmentCreate, db: DbSession) -> AssignmentOut:
    assignment = SubjectAssignment(
        subject=get_or_404(db, Subject, data.subject_id),
        faculty=get_or_404(db, Faculty, data.faculty_id),
        section=data.section,
        academic_year=data.academic_year,
    )
    db.add(assignment)
    save(db, duplicate="This subject already has a class for this section and year")
    return assignment_out(assignment)


@router.put("/assignments/{assignment_id}", dependencies=[admin_only])
def change_teacher(assignment_id: Id, data: AssignmentUpdate, db: DbSession) -> AssignmentOut:
    lock_timetable(db)
    assignment = get_or_404(db, SubjectAssignment, assignment_id)
    faculty = get_or_404(db, Faculty, data.faculty_id)
    check_new_teacher(db, assignment, faculty.id)
    assignment.faculty = faculty
    save(db)
    return assignment_out(assignment)


@router.delete(
    "/assignments/{assignment_id}",
    dependencies=[admin_only],
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_assignment(assignment_id: Id, db: DbSession) -> None:
    """Delete a class. Its enrollments are deleted with it."""
    db.delete(get_or_404(db, SubjectAssignment, assignment_id))
    save(
        db,
        in_use="This class has attendance, marks, e-notes, assignments or feedback, so it cannot be deleted.",
    )


# --- Enrollments ---


def lock_unpublished(db: Session, assignment: SubjectAssignment) -> None:
    """Make sure that the results are not published, and stay so until we save."""
    db.refresh(assignment, with_for_update=True)
    if assignment.results_published:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "The results of this class are published. The admin must unpublish them first.",
        )


def enroll(
    db: Session, assignment: SubjectAssignment, students: Select[tuple[Student]]
) -> int:
    """Enroll the selected students, skipping any who already take the subject.

    A student may take a subject only once a year, in whichever section. The
    student rows are locked, so two requests cannot both enroll the same one.
    """
    lock_unpublished(db, assignment)
    locked = db.scalars(students.with_for_update(of=Student)).all()
    already_taking = set(
        db.scalars(
            select(Enrollment.student_id)
            .join(Enrollment.assignment)
            .where(
                SubjectAssignment.subject_id == assignment.subject_id,
                SubjectAssignment.academic_year == assignment.academic_year,
            )
        )
    )
    new = [student for student in locked if student.id not in already_taking]
    db.add_all(Enrollment(assignment=assignment, student=student) for student in new)
    save(db)
    return len(new)


@router.post("/assignments/{assignment_id}/enroll-section", dependencies=[admin_only])
def enroll_section(assignment_id: Id, db: DbSession) -> EnrolledCount:
    """Enroll every active student of the class's semester and section."""
    assignment = get_or_404(db, SubjectAssignment, assignment_id)
    students = (
        select(Student)
        .join(Student.user)
        .where(
            Student.semester_id == assignment.subject.semester_id,
            Student.section == assignment.section,
            User.is_active,
        )
    )
    return EnrolledCount(added=enroll(db, assignment, students))


@router.post(
    "/assignments/{assignment_id}/enrollments",
    dependencies=[admin_only],
    status_code=status.HTTP_201_CREATED,
)
def enroll_student(assignment_id: Id, data: EnrollmentIn, db: DbSession) -> EnrolledCount:
    """Enroll one student, who may be in another semester or section.

    This covers students who are repeating a subject.
    """
    assignment = get_or_404(db, SubjectAssignment, assignment_id)
    query = select(Student).where(Student.roll_number == data.roll_number)
    student = db.scalar(query)
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No student has this roll number")
    if student.course.id != assignment.course.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "This student is in a different course")
    if enroll(db, assignment, query) == 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This student already takes this subject this year"
        )
    return EnrolledCount(added=1)


@router.delete(
    "/enrollments/{enrollment_id}",
    dependencies=[admin_only],
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_enrollment(enrollment_id: Id, db: DbSession) -> None:
    db.delete(get_or_404(db, Enrollment, enrollment_id))
    save(
        db,
        in_use="This student has attendance, marks, submitted work or feedback here, so they cannot be removed.",
    )

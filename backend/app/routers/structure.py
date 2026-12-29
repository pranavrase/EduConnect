"""College structure: departments, courses, semesters and subjects. Admin only.

Semesters have no endpoints of their own. They are created and removed through
the course's `semester_count`.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager, joinedload, selectinload

from app.crud import get_or_404, save
from app.deps import DbSession, require_roles
from app.models import (
    Course,
    Department,
    Enrollment,
    Mark,
    OfficialResult,
    Role,
    Semester,
    Subject,
    SubjectAssignment,
)
from app.schemas import (
    CourseDetailOut,
    CourseIn,
    CourseOut,
    DepartmentIn,
    DepartmentOut,
    Id,
    SubjectIn,
    SubjectListOut,
    SubjectOut,
)

router = APIRouter(
    tags=["College structure"], dependencies=[Depends(require_roles(Role.ADMIN))]
)

# --- Departments ---

DEPARTMENT_DUPLICATE = "A department with this name or code already exists"


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: DbSession):
    return db.scalars(select(Department).order_by(Department.name)).all()


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(data: DepartmentIn, db: DbSession):
    department = Department(**data.model_dump())
    db.add(department)
    save(db, duplicate=DEPARTMENT_DUPLICATE)
    return department


@router.put("/departments/{department_id}", response_model=DepartmentOut)
def update_department(department_id: Id, data: DepartmentIn, db: DbSession):
    department = get_or_404(db, Department, department_id)
    department.name = data.name
    department.code = data.code
    save(db, duplicate=DEPARTMENT_DUPLICATE)
    return department


@router.delete("/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(department_id: Id, db: DbSession) -> None:
    db.delete(get_or_404(db, Department, department_id))
    save(db, in_use="This department has courses or faculty. Delete or move them first.")


# --- Courses ---

COURSE_DUPLICATE = "A course with this code already exists"


@router.get("/courses", response_model=list[CourseOut])
def list_courses(db: DbSession, department_id: Id | None = None):
    query = (
        select(Course)
        .options(joinedload(Course.department), selectinload(Course.semesters))
        .order_by(Course.name)
    )
    if department_id is not None:
        query = query.where(Course.department_id == department_id)
    return db.scalars(query).all()


@router.get("/courses/{course_id}", response_model=CourseDetailOut)
def get_course(course_id: Id, db: DbSession):
    """Return one course with all its semesters and subjects."""
    return get_or_404(db, Course, course_id)


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(data: CourseIn, db: DbSession):
    department = get_or_404(db, Department, data.department_id)
    course = Course(name=data.name, code=data.code, department=department)
    course.set_semester_count(data.semester_count)
    db.add(course)
    save(db, duplicate=COURSE_DUPLICATE)
    return course


@router.put("/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: Id, data: CourseIn, db: DbSession):
    course = get_or_404(db, Course, course_id)
    course.department = get_or_404(db, Department, data.department_id)
    course.name = data.name
    course.code = data.code
    course.set_semester_count(data.semester_count)
    save(
        db,
        duplicate=COURSE_DUPLICATE,
        in_use="The semesters you are removing have subjects, students, fees or account requests. "
        "Delete or move them first.",
    )
    return course


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: Id, db: DbSession) -> None:
    db.delete(get_or_404(db, Course, course_id))
    save(
        db,
        in_use="This course has subjects, students, fees or account requests. "
        "Delete or move them first.",
    )


# --- Subjects ---

SUBJECT_DUPLICATE = "This semester already has a subject with this code"


@router.get("/subjects", response_model=list[SubjectListOut])
def list_subjects(db: DbSession):
    query = (
        select(Subject)
        .join(Subject.semester)
        .join(Semester.course)
        .options(contains_eager(Subject.semester).contains_eager(Semester.course))
        .order_by(Course.code, Semester.number, Subject.code)
    )
    return db.scalars(query).all()


@router.post("/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(data: SubjectIn, db: DbSession):
    get_or_404(db, Semester, data.semester_id)
    subject = Subject(**data.model_dump())
    db.add(subject)
    save(db, duplicate=SUBJECT_DUPLICATE)
    return subject


def check_scheme_is_free(db: Session, subject: Subject) -> None:
    """Marks that are already entered would not fit another scheme."""
    # The lock keeps teachers from saving marks until this change is saved.
    classes = db.scalars(
        select(SubjectAssignment.id)
        .where(SubjectAssignment.subject_id == subject.id)
        .with_for_update()
    ).all()
    for model in (Mark, OfficialResult):
        if db.scalar(
            select(model.enrollment_id)
            .join(Enrollment, Enrollment.id == model.enrollment_id)
            .where(Enrollment.assignment_id.in_(classes))
            .limit(1)
        ):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "This subject already has marks, so its marks system cannot change",
            )


@router.put("/subjects/{subject_id}", response_model=SubjectOut)
def update_subject(subject_id: Id, data: SubjectIn, db: DbSession):
    subject = get_or_404(db, Subject, subject_id)
    get_or_404(db, Semester, data.semester_id)
    if data.scheme != subject.scheme:
        check_scheme_is_free(db, subject)
    for field, value in data.model_dump().items():
        setattr(subject, field, value)
    save(db, duplicate=SUBJECT_DUPLICATE)
    return subject


@router.delete("/subjects/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subject(subject_id: Id, db: DbSession) -> None:
    db.delete(get_or_404(db, Subject, subject_id))
    save(db, in_use="This subject has classes or exam papers. Delete them first.")

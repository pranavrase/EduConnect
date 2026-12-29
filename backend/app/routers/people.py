"""Faculty (including HODs), office staff and students. Admin only."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import StringConstraints
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, contains_eager, joinedload

from app.crud import get_or_404, save
from app.deps import DbSession, require_roles
from app.models import Department, Faculty, Role, Semester, Student, User
from app.schemas import (
    ExistingStudentRequest,
    FacultyCreate,
    FacultyOut,
    FacultyUpdate,
    FeeCreate,
    Id,
    NewStudentRequest,
    StaffCreate,
    StaffOut,
    StaffUpdate,
    StudentCreate,
    StudentPage,
    StudentRecord,
    StudentUpdate,
)
from app.security import hash_password, set_password
from app.semesters import Semesters, semester_numbers

router = APIRouter(tags=["People"], dependencies=[Depends(require_roles(Role.ADMIN))])

PAGE_SIZE = 25


def new_user(data: FacultyCreate | StaffCreate | StudentCreate, role: Role) -> User:
    return User(
        full_name=data.full_name,
        email=data.email,
        mobile=data.mobile,
        role=role,
        hashed_password=hash_password(data.password),
    )


def update_user(user: User, data: FacultyUpdate | StaffUpdate | StudentUpdate) -> None:
    user.full_name = data.full_name
    user.email = data.email
    user.mobile = data.mobile
    user.is_active = data.is_active
    if data.password is not None:
        set_password(user, data.password)


# --- Faculty ---

FACULTY_DUPLICATE = "This email, mobile number or employee code is already used"


@router.get("/faculty", response_model=list[FacultyOut])
def list_faculty(db: DbSession):
    query = (
        select(Faculty)
        .join(Faculty.user)
        .options(contains_eager(Faculty.user), joinedload(Faculty.department))
        .order_by(User.full_name, Faculty.id)
    )
    return db.scalars(query).all()


@router.post("/faculty", response_model=FacultyOut, status_code=status.HTTP_201_CREATED)
def create_faculty(data: FacultyCreate, db: DbSession):
    """Create a faculty member or HOD together with their login account."""
    faculty = Faculty(
        user=new_user(data, data.role),
        department=get_or_404(db, Department, data.department_id),
        employee_code=data.employee_code,
    )
    db.add(faculty)
    save(db, duplicate=FACULTY_DUPLICATE)
    return faculty


@router.put("/faculty/{faculty_id}", response_model=FacultyOut)
def update_faculty(faculty_id: Id, data: FacultyUpdate, db: DbSession):
    faculty = get_or_404(db, Faculty, faculty_id)
    faculty.department = get_or_404(db, Department, data.department_id)
    faculty.employee_code = data.employee_code
    faculty.user.role = data.role
    update_user(faculty.user, data)
    save(db, duplicate=FACULTY_DUPLICATE)
    return faculty


@router.delete("/faculty/{faculty_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_faculty(faculty_id: Id, db: DbSession) -> None:
    db.delete(get_or_404(db, Faculty, faculty_id))
    save(db, in_use="This person teaches classes. Change the teacher or disable the account.")


# --- Receptionists. They need nothing more than a login account. ---

STAFF_DUPLICATE = "This email or mobile number is already used"


def find_receptionist(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or user.role != Role.RECEPTIONIST:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Receptionist not found")
    return user


@router.get("/receptionists", response_model=list[StaffOut])
def list_receptionists(db: DbSession):
    return db.scalars(
        select(User).where(User.role == Role.RECEPTIONIST).order_by(User.full_name, User.id)
    ).all()


@router.post("/receptionists", response_model=StaffOut, status_code=status.HTTP_201_CREATED)
def create_receptionist(data: StaffCreate, db: DbSession):
    user = new_user(data, Role.RECEPTIONIST)
    db.add(user)
    save(db, duplicate=STAFF_DUPLICATE)
    return user


@router.put("/receptionists/{user_id}", response_model=StaffOut)
def update_receptionist(user_id: Id, data: StaffUpdate, db: DbSession):
    user = find_receptionist(db, user_id)
    update_user(user, data)
    save(db, duplicate=STAFF_DUPLICATE)
    return user


@router.delete("/receptionists/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_receptionist(user_id: Id, db: DbSession) -> None:
    """The certificates they issued stay."""
    db.delete(find_receptionist(db, user_id))
    save(db)


# --- Students ---

STUDENT_DUPLICATE = "This email, mobile number or roll number is already used"
SearchText = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[^\x00]{0,100}$")]


def find_semester(
    db: Session,
    data: StudentCreate | StudentUpdate | FeeCreate | NewStudentRequest | ExistingStudentRequest,
) -> Semester:
    semester = db.scalar(
        select(Semester).where(
            Semester.course_id == data.course_id, Semester.number == data.semester_number
        )
    )
    if semester is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This course has no such semester")
    return semester


@router.get("/students", response_model=StudentPage)
def list_students(
    db: DbSession,
    choice: Semesters,
    search: SearchText = "",
    course_id: Id | None = None,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
):
    """List students by roll number. `search` looks in names and roll numbers."""
    query = select(Student).join(Student.user).join(Student.semester)
    semesters = semester_numbers(db, query)
    query = query.where(choice.condition)
    if search:
        query = query.where(
            or_(
                User.full_name.icontains(search, autoescape=True),
                Student.roll_number.icontains(search, autoescape=True),
            )
        )
    if course_id is not None:
        query = query.where(Semester.course_id == course_id)

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.options(
            contains_eager(Student.user),
            contains_eager(Student.semester).joinedload(Semester.course),
        )
        .order_by(Student.roll_number)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    ).all()
    return {"items": items, "total": total, "page_size": PAGE_SIZE, "semesters": semesters}


@router.post("/students", response_model=StudentRecord, status_code=status.HTTP_201_CREATED)
def create_student(data: StudentCreate, db: DbSession):
    """Create a student together with their login account."""
    student = Student(
        user=new_user(data, Role.STUDENT),
        semester=find_semester(db, data),
        section=data.section,
        roll_number=data.roll_number,
    )
    db.add(student)
    save(db, duplicate=STUDENT_DUPLICATE)
    return student


@router.put("/students/{student_id}", response_model=StudentRecord)
def update_student(student_id: Id, data: StudentUpdate, db: DbSession):
    student = get_or_404(db, Student, student_id)
    student.semester = find_semester(db, data)
    student.section = data.section
    student.roll_number = data.roll_number
    update_user(student.user, data)
    save(db, duplicate=STUDENT_DUPLICATE)
    return student


@router.delete("/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(student_id: Id, db: DbSession) -> None:
    db.delete(get_or_404(db, Student, student_id))
    save(db, in_use="This student has classes, fees or applications. Disable the account instead.")

"""Semester fees, payments and receipts.

The admin sets fees, charges students and records payments. Students see only
their own fees and receipts. There is no online payment: a payment here is a
record of money the college has already received.
"""

from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import ColumnElement, Subquery, func, select
from sqlalchemy.orm import Session, joinedload

from app.crud import get_or_404, save
from app.deps import CurrentUser, DbSession, require_roles
from app.models import (
    Course,
    FeeStructure,
    Payment,
    Role,
    Semester,
    Student,
    StudentFee,
    User,
)
from app.pdf import pdf_response
from app.receipts import build_receipt
from app.routers.people import find_semester
from app.schemas import (
    ChargedCount,
    ConcessionIn,
    CourseBrief,
    FeeCreate,
    FeeDetailOut,
    FeeOut,
    FeeUpdate,
    Id,
    PaymentIn,
    PaymentOut,
    ReasonIn,
    StudentFeeDetailOut,
    StudentFeeOut,
)

router = APIRouter(tags=["Fees"])
admin_only = Depends(require_roles(Role.ADMIN))

ZERO = Decimal(0)


def conflict(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


# --- Reading: what each student was charged, has paid and still owes ---


def fee_status(balance: Decimal, paid: Decimal, due_date: date) -> str:
    if balance <= 0:
        return "paid"
    if due_date < date.today():
        return "overdue"
    return "partial" if paid else "unpaid"


def paid_totals() -> Subquery:
    """What has been paid on each student fee, without reversed payments."""
    return (
        select(Payment.student_fee_id, func.sum(Payment.amount).label("total"))
        .where(Payment.reversed_at.is_(None))
        .group_by(Payment.student_fee_id)
        .subquery()
    )


def student_fees(db: Session, *conditions: ColumnElement[bool]) -> list[StudentFeeOut]:
    paid = paid_totals()
    query = (
        select(StudentFee, func.coalesce(paid.c.total, ZERO))
        .join(StudentFee.student)
        .join(StudentFee.fee_structure)
        .join(FeeStructure.semester)
        .outerjoin(paid, paid.c.student_fee_id == StudentFee.id)
        .where(*conditions)
        .options(
            joinedload(StudentFee.student).joinedload(Student.user),
            joinedload(StudentFee.fee_structure)
            .joinedload(FeeStructure.semester)
            .joinedload(Semester.course),
        )
        .order_by(FeeStructure.academic_year.desc(), Semester.number.desc(), Student.roll_number)
    )
    result = []
    for item, paid_amount in db.execute(query):
        fee = item.fee_structure
        balance = fee.amount - item.concession - paid_amount
        result.append(
            StudentFeeOut(
                id=item.id,
                roll_number=item.student.roll_number,
                full_name=item.student.user.full_name,
                course=CourseBrief.model_validate(fee.semester.course),
                semester_number=fee.semester.number,
                academic_year=fee.academic_year,
                due_date=fee.due_date,
                amount=fee.amount,
                concession=item.concession,
                paid=paid_amount,
                balance=balance,
                status=fee_status(balance, paid_amount, fee.due_date),
            )
        )
    return result


def student_fee_detail(db: Session, student_fee_id: int) -> StudentFeeDetailOut:
    payments = db.scalars(
        select(Payment)
        .where(Payment.student_fee_id == student_fee_id)
        .order_by(Payment.paid_on, Payment.id)
    )
    return StudentFeeDetailOut(
        **student_fees(db, StudentFee.id == student_fee_id)[0].model_dump(),
        payments=[PaymentOut.model_validate(payment) for payment in payments],
    )


def fee_out(fee: FeeStructure, students: list[StudentFeeOut]) -> FeeOut:
    return FeeOut(
        id=fee.id,
        course=CourseBrief.model_validate(fee.semester.course),
        semester_number=fee.semester.number,
        academic_year=fee.academic_year,
        amount=fee.amount,
        due_date=fee.due_date,
        student_count=len(students),
        collected=sum((s.paid for s in students), ZERO),
        pending=sum((s.balance for s in students), ZERO),
    )


# --- Semester fees ---


def lock(db: Session, item: FeeStructure | StudentFee) -> None:
    """Re-read a row and hold it until we save.

    Two requests about the same fee then run one after the other, so for
    example two payments cannot both use up the same balance.
    """
    db.refresh(item, with_for_update=True)


def is_charged(db: Session, fee: FeeStructure) -> bool:
    query = select(StudentFee.id).where(StudentFee.fee_structure_id == fee.id).limit(1)
    return db.scalar(query) is not None


def one_fee_out(db: Session, fee: FeeStructure) -> FeeOut:
    return fee_out(fee, student_fees(db, StudentFee.fee_structure_id == fee.id))


@router.get("/fees", dependencies=[admin_only])
def list_fees(db: DbSession) -> list[FeeOut]:
    totals = (
        select(
            StudentFee.fee_structure_id,
            func.count(StudentFee.id).label("students"),
            func.sum(StudentFee.concession).label("concessions"),
        )
        .group_by(StudentFee.fee_structure_id)
        .subquery()
    )
    collected = (
        select(StudentFee.fee_structure_id, func.sum(Payment.amount).label("total"))
        .join(Payment, Payment.student_fee_id == StudentFee.id)
        .where(Payment.reversed_at.is_(None))
        .group_by(StudentFee.fee_structure_id)
        .subquery()
    )
    query = (
        select(
            FeeStructure,
            func.coalesce(totals.c.students, 0),
            func.coalesce(totals.c.concessions, ZERO),
            func.coalesce(collected.c.total, ZERO),
        )
        .join(FeeStructure.semester)
        .join(Semester.course)
        .outerjoin(totals, totals.c.fee_structure_id == FeeStructure.id)
        .outerjoin(collected, collected.c.fee_structure_id == FeeStructure.id)
        .options(joinedload(FeeStructure.semester).joinedload(Semester.course))
        .order_by(FeeStructure.academic_year.desc(), Course.code, Semester.number)
    )
    return [
        FeeOut(
            id=fee.id,
            course=CourseBrief.model_validate(fee.semester.course),
            semester_number=fee.semester.number,
            academic_year=fee.academic_year,
            amount=fee.amount,
            due_date=fee.due_date,
            student_count=count,
            collected=total,
            pending=fee.amount * count - concessions - total,
        )
        for fee, count, concessions, total in db.execute(query)
    ]


@router.post("/fees", dependencies=[admin_only], status_code=status.HTTP_201_CREATED)
def create_fee(data: FeeCreate, db: DbSession) -> FeeOut:
    fee = FeeStructure(
        semester=find_semester(db, data),
        academic_year=data.academic_year,
        amount=data.amount,
        due_date=data.due_date,
    )
    db.add(fee)
    save(db, duplicate="This semester already has a fee for this academic year")
    return one_fee_out(db, fee)


@router.get("/fees/{fee_id}", dependencies=[admin_only])
def get_fee(fee_id: Id, db: DbSession) -> FeeDetailOut:
    """Return a fee with every student charged and what they still owe."""
    fee = get_or_404(db, FeeStructure, fee_id)
    students = student_fees(db, StudentFee.fee_structure_id == fee.id)
    return FeeDetailOut(fee=fee_out(fee, students), students=students)


@router.put("/fees/{fee_id}", dependencies=[admin_only])
def update_fee(fee_id: Id, data: FeeUpdate, db: DbSession) -> FeeOut:
    """The due date can always change, but the amount only before charging."""
    fee = get_or_404(db, FeeStructure, fee_id)
    lock(db, fee)
    if data.amount != fee.amount and is_charged(db, fee):
        raise conflict(
            "Students have already been charged this amount. "
            "Give single students a concession instead."
        )
    fee.amount = data.amount
    fee.due_date = data.due_date
    save(db)
    return one_fee_out(db, fee)


@router.delete(
    "/fees/{fee_id}", dependencies=[admin_only], status_code=status.HTTP_204_NO_CONTENT
)
def delete_fee(fee_id: Id, db: DbSession) -> None:
    db.delete(get_or_404(db, FeeStructure, fee_id))
    save(db, in_use="Students have been charged this fee. Remove them from it first.")


@router.post("/fees/{fee_id}/charge", dependencies=[admin_only])
def charge_students(fee_id: Id, db: DbSession) -> ChargedCount:
    """Charge every active student now in the semester. Nobody is charged twice."""
    fee = get_or_404(db, FeeStructure, fee_id)
    lock(db, fee)
    charged = select(StudentFee.student_id).where(StudentFee.fee_structure_id == fee.id)
    new = db.scalars(
        select(Student.id)
        .join(Student.user)
        .where(
            Student.semester_id == fee.semester_id, User.is_active, Student.id.not_in(charged)
        )
    ).all()
    db.add_all(StudentFee(fee_structure_id=fee.id, student_id=id_) for id_ in new)
    save(db)
    return ChargedCount(added=len(new))


# --- One student's fee ---


def visible_student_fee(student_fee_id: Id, db: DbSession, user: CurrentUser) -> StudentFee:
    """Ownership check: the admin, or the student who was charged."""
    item = db.get(StudentFee, student_fee_id)
    if item is None or (user.role != Role.ADMIN and item.student.user_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fee not found")
    return item


@router.get("/my/fees")
def my_fees(
    db: DbSession, user: User = Depends(require_roles(Role.STUDENT))
) -> list[StudentFeeOut]:
    """The logged-in student's fees, newest first."""
    return student_fees(db, Student.user_id == user.id)


@router.get("/student-fees/{student_fee_id}")
def get_student_fee(
    db: DbSession, item: StudentFee = Depends(visible_student_fee)
) -> StudentFeeDetailOut:
    return student_fee_detail(db, item.id)


def paid_so_far(db: Session, item: StudentFee) -> Decimal:
    query = select(func.sum(Payment.amount)).where(
        Payment.student_fee_id == item.id, Payment.reversed_at.is_(None)
    )
    return db.scalar(query) or ZERO


@router.put("/student-fees/{student_fee_id}/concession", dependencies=[admin_only])
def set_concession(student_fee_id: Id, data: ConcessionIn, db: DbSession) -> StudentFeeDetailOut:
    """Reduce the fee for one student, for example for a scholarship."""
    item = get_or_404(db, StudentFee, student_fee_id)
    lock(db, item)
    if data.concession > item.fee_structure.amount - paid_so_far(db, item):
        raise conflict("The concession is more than the amount still unpaid")
    item.concession = data.concession
    save(db)
    return student_fee_detail(db, item.id)


@router.delete(
    "/student-fees/{student_fee_id}",
    dependencies=[admin_only],
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_student_fee(student_fee_id: Id, db: DbSession) -> None:
    """Undo a charge made by mistake."""
    db.delete(get_or_404(db, StudentFee, student_fee_id))
    save(db, in_use="This fee has payments, so it cannot be removed.")


# --- Payments ---


@router.post(
    "/student-fees/{student_fee_id}/payments",
    dependencies=[admin_only],
    status_code=status.HTTP_201_CREATED,
)
def record_payment(
    student_fee_id: Id, data: PaymentIn, db: DbSession, user: CurrentUser
) -> StudentFeeDetailOut:
    if data.paid_on > date.today():
        raise conflict("The payment date cannot be in the future")
    item = get_or_404(db, StudentFee, student_fee_id)
    lock(db, item)
    balance = item.fee_structure.amount - item.concession - paid_so_far(db, item)
    if data.amount > balance:
        raise conflict(f"The payment is more than the balance of {balance:.2f}")
    db.add(
        Payment(
            student_fee_id=item.id,
            amount=data.amount,
            method=data.method,
            reference=data.reference or None,
            paid_on=data.paid_on,
            recorded_by_id=user.id,
        )
    )
    save(db)
    return student_fee_detail(db, item.id)


@router.post("/payments/{payment_id}/reverse", dependencies=[admin_only])
def reverse_payment(payment_id: Id, data: ReasonIn, db: DbSession) -> StudentFeeDetailOut:
    """Take back a payment entered by mistake. It stays on record with the reason."""
    payment = get_or_404(db, Payment, payment_id)
    db.refresh(payment, with_for_update=True)
    if payment.reversed_at:
        raise conflict("This payment has already been reversed")
    payment.reversed_at = datetime.now(timezone.utc)
    payment.reverse_reason = data.reason
    save(db)
    return student_fee_detail(db, payment.student_fee_id)


@router.get("/payments/{payment_id}/receipt", response_class=Response)
def download_receipt(payment_id: Id, db: DbSession, user: CurrentUser) -> Response:
    """The receipt as a PDF, for the admin or the student who paid."""
    payment = db.get(Payment, payment_id)
    if payment is None or (
        user.role != Role.ADMIN and payment.student_fee.student.user_id != user.id
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Receipt not found")
    balance = student_fees(db, StudentFee.id == payment.student_fee_id)[0].balance
    return pdf_response(build_receipt(payment, balance), f"{payment.receipt_number}.pdf")

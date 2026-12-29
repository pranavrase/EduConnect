"""Marks entry, publishing, and student results with SGPA and CGPA.

Teachers enter marks for their own classes and publish them. Published marks
are locked: only the admin can unpublish a class so that it can be corrected.
"""

from collections import defaultdict
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload

from app.crud import get_or_404, save
from app.deps import DbSession, require_roles
from app.grading import (
    PERCENTAGE_DEDUCTION,
    PERCENTAGE_FACTOR,
    RELATIVE_CLASS_SIZE,
    SCHEMES,
    ClassStatistics,
    Component,
    Result,
    SchemeRules,
    grade_average,
    is_relative,
    make_result,
    subject_result,
    to_percentage,
)
from app.models import (
    Enrollment,
    Mark,
    OfficialResult,
    Role,
    Semester,
    Student,
    Subject,
    SubjectAssignment,
    User,
)
from app.routers.classes import (
    admin_only,
    assignment_out,
    get_visible_assignment,
    lock_unpublished,
)
from app.schemas import (
    ClassMarksOut,
    ComponentOut,
    CourseBrief,
    Id,
    MarksIn,
    OfficialResultIn,
    PercentageRule,
    ResultOut,
    ScoreOut,
    SemesterResultOut,
    StatisticsOut,
    StudentMarksOut,
    StudentResultsOut,
    SubjectBrief,
    SubjectResultOut,
)

router = APIRouter(tags=["Results"])

Scores = dict[Component, Decimal | None]


def load_scores(db: Session, enrollment_ids: list[int]) -> dict[int, Scores]:
    """Return {enrollment id: {component: score}}. A score of None means absent."""
    scores: dict[int, Scores] = defaultdict(dict)
    for mark in db.scalars(select(Mark).where(Mark.enrollment_id.in_(enrollment_ids))):
        scores[mark.enrollment_id][mark.component] = mark.score
    return scores


def class_statistics(db: Session, assignment_ids: set[int]) -> dict[int, ClassStatistics]:
    """The average and standard deviation of the totals in each class.

    Only students whose marks are complete count.
    """
    parts = case(
        {scheme: len(rules.parts) for scheme, rules in SCHEMES.items()}, value=Subject.scheme
    )
    totals = (
        select(
            Enrollment.assignment_id,
            func.sum(func.coalesce(Mark.score, 0)).label("total"),
        )
        .join(Mark, Mark.enrollment_id == Enrollment.id)
        .join(Enrollment.assignment)
        .join(SubjectAssignment.subject)
        .where(Enrollment.assignment_id.in_(assignment_ids))
        .group_by(Enrollment.id, Subject.scheme)
        .having(func.count(Mark.id) == parts)
        .subquery()
    )
    rows = db.execute(
        select(
            totals.c.assignment_id,
            func.count(),
            func.avg(totals.c.total),
            func.coalesce(func.stddev_samp(totals.c.total), 0),
        ).group_by(totals.c.assignment_id)
    )
    return {id_: ClassStatistics(size, mean, sd) for id_, size, mean, sd in rows}


def load_results(
    db: Session, enrollment_ids: list[int], scores: dict[int, Scores]
) -> dict[int, Result | None]:
    """The result of each enrollment, or None while its marks are not complete."""
    rows = db.execute(
        select(
            Enrollment.id,
            Enrollment.assignment_id,
            Subject.scheme,
            OfficialResult.total,
            OfficialResult.grade,
        )
        .join(Enrollment.assignment)
        .join(SubjectAssignment.subject)
        .outerjoin(OfficialResult, OfficialResult.enrollment_id == Enrollment.id)
        .where(Enrollment.id.in_(enrollment_ids))
    ).all()
    statistics = class_statistics(
        db, {row.assignment_id for row in rows if SCHEMES[row.scheme].relative}
    )
    results = {}
    for row in rows:
        rules = SCHEMES[row.scheme]
        if row.grade is not None:
            results[row.id] = make_result(rules, row.total, row.grade, official=True)
        else:
            results[row.id] = subject_result(
                scores.get(row.id, {}), rules, statistics.get(row.assignment_id)
            )
    return results


def components_out(rules: SchemeRules) -> list[ComponentOut]:
    return [
        ComponentOut(key=key, label=part.label, maximum=part.maximum)
        for key, part in rules.parts.items()
    ]


def scores_out(rules: SchemeRules, scores: Scores) -> list[ScoreOut]:
    return [
        ScoreOut(
            **component.model_dump(),
            score=scores[component.key],
            absent=scores[component.key] is None,
        )
        for component in components_out(rules)
        if component.key in scores
    ]


def result_out(result: Result | None) -> ResultOut | None:
    return ResultOut.model_validate(result) if result else None


# --- Marks of one class ---


def class_marks(db: Session, assignment: SubjectAssignment) -> ClassMarksOut:
    rows = db.execute(
        select(Enrollment.id, Student.roll_number, User.full_name)
        .join(Enrollment.student)
        .join(Student.user)
        .where(Enrollment.assignment_id == assignment.id)
        .order_by(Student.roll_number)
    ).all()
    rules = SCHEMES[assignment.subject.scheme]
    ids = [row.id for row in rows]
    scores = load_scores(db, ids)
    results = load_results(db, ids, scores)
    statistics = class_statistics(db, {assignment.id}).get(assignment.id)
    return ClassMarksOut(
        assignment=assignment_out(assignment),
        components=components_out(rules),
        maximum=rules.maximum,
        pass_marks=rules.pass_marks,
        grades=list(rules.points),
        relative_from=RELATIVE_CLASS_SIZE if rules.relative else None,
        statistics=StatisticsOut(
            mean=round(statistics.mean, 2), deviation=round(statistics.deviation, 2)
        )
        if is_relative(rules, statistics)
        else None,
        students=[
            StudentMarksOut(
                enrollment_id=id_,
                roll_number=roll,
                full_name=name,
                marks=scores_out(rules, scores.get(id_, {})),
                result=result_out(results[id_]),
            )
            for id_, roll, name in rows
        ],
    )


def check_scores(data: MarksIn, rules: SchemeRules) -> None:
    for item in data.marks:
        part = rules.parts.get(item.component)
        if part is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "This subject has no such marks"
            )
        if item.score is not None and item.score > part.maximum:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"{part.label} is out of {part.maximum}"
            )


@router.get("/assignments/{assignment_id}/marks")
def get_marks(
    db: DbSession, assignment: SubjectAssignment = Depends(get_visible_assignment)
) -> ClassMarksOut:
    return class_marks(db, assignment)


@router.put("/assignments/{assignment_id}/marks")
def save_marks(
    data: MarksIn,
    db: DbSession,
    assignment: SubjectAssignment = Depends(get_visible_assignment),
) -> ClassMarksOut:
    """Save the cells that are sent and leave all others as they are."""
    lock_unpublished(db, assignment)
    check_scores(data, SCHEMES[assignment.subject.scheme])
    enrolled = set(
        db.scalars(select(Enrollment.id).where(Enrollment.assignment_id == assignment.id))
    )
    if any(item.enrollment_id not in enrolled for item in data.marks):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "The student list has changed. Reload the page and enter the marks again.",
        )
    existing = {
        (mark.enrollment_id, mark.component): mark
        for mark in db.scalars(select(Mark).where(Mark.enrollment_id.in_(enrolled)))
    }
    # As a dict, so that if a cell is sent twice the last value counts.
    cells = {(item.enrollment_id, item.component): item for item in data.marks}
    for key, item in cells.items():
        mark = existing.get(key)
        if item.score is None and not item.absent:
            if mark:
                db.delete(mark)
        elif mark:
            mark.score = item.score
        else:
            db.add(Mark(enrollment_id=key[0], component=key[1], score=item.score))
    save(db)
    return class_marks(db, assignment)


@router.post("/assignments/{assignment_id}/publish")
def publish_results(
    db: DbSession, assignment: SubjectAssignment = Depends(get_visible_assignment)
) -> ClassMarksOut:
    """Show the results to students and lock the marks."""
    lock_unpublished(db, assignment)
    marks = class_marks(db, assignment)
    if not marks.students or any(student.result is None for student in marks.students):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Enter all marks for every student before publishing"
        )
    assignment.results_published = True
    save(db)
    marks.assignment.results_published = True
    return marks


@router.post("/assignments/{assignment_id}/unpublish", dependencies=[admin_only])
def unpublish_results(assignment_id: Id, db: DbSession) -> ClassMarksOut:
    """Hide the results from students so that the marks can be corrected."""
    assignment = get_or_404(db, SubjectAssignment, assignment_id)
    assignment.results_published = False
    save(db)
    return class_marks(db, assignment)


# --- Official results ---


def find_unpublished(db: Session, enrollment_id: int) -> Enrollment:
    enrollment = get_or_404(db, Enrollment, enrollment_id)
    lock_unpublished(db, enrollment.assignment)
    return enrollment


@router.put("/enrollments/{enrollment_id}/official-result", dependencies=[admin_only])
def save_official_result(
    enrollment_id: Id, data: OfficialResultIn, db: DbSession
) -> ClassMarksOut:
    """Enter a total and grade that were declared outside EduConnect."""
    enrollment = find_unpublished(db, enrollment_id)
    rules = SCHEMES[enrollment.assignment.subject.scheme]
    if data.grade not in rules.points:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"The grade must be one of {', '.join(rules.points)}",
        )
    if data.total > rules.maximum:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"The total is out of {rules.maximum}"
        )
    official = db.get(OfficialResult, enrollment_id)
    if official is None:
        db.add(OfficialResult(enrollment_id=enrollment_id, **data.model_dump()))
    else:
        official.total, official.grade = data.total, data.grade
    save(db, duplicate="Someone else has just entered this result. Reload the page.")
    return class_marks(db, enrollment.assignment)


@router.delete("/enrollments/{enrollment_id}/official-result", dependencies=[admin_only])
def delete_official_result(enrollment_id: Id, db: DbSession) -> ClassMarksOut:
    """Go back to the result worked out from the marks."""
    enrollment = find_unpublished(db, enrollment_id)
    db.delete(get_or_404(db, OfficialResult, enrollment_id))
    save(db)
    return class_marks(db, enrollment.assignment)


# --- Results of one student ---


def student_results(db: Session, student: Student) -> StudentResultsOut:
    enrollments = db.scalars(
        select(Enrollment)
        .join(Enrollment.assignment)
        .where(Enrollment.student_id == student.id)
        .options(
            joinedload(Enrollment.assignment)
            .joinedload(SubjectAssignment.subject)
            .joinedload(Subject.semester)
        )
        .order_by(SubjectAssignment.academic_year)
    ).all()
    # Marks of unpublished classes are never even loaded here.
    published = [e.id for e in enrollments if e.assignment.results_published]
    scores = load_scores(db, published)
    results = load_results(db, published, scores)

    # A subject that was repeated counts once, with the student's best result.
    best: dict[int, tuple[Enrollment, Result | None]] = {}
    for enrollment in enrollments:
        result = results.get(enrollment.id)
        subject_id = enrollment.assignment.subject_id
        previous = best.get(subject_id, (None, None))[1]
        if previous is None or (result is not None and result.total > previous.total):
            best[subject_id] = (enrollment, result)

    semesters: dict[Semester, list[tuple[Enrollment, Result | None]]] = defaultdict(list)
    for enrollment, result in best.values():
        semesters[enrollment.assignment.subject.semester].append((enrollment, result))

    semesters_out = []
    counted: list[tuple[Decimal, Decimal]] = []  # what goes into the CGPA
    for semester in sorted(semesters, key=lambda s: s.number):
        rows = sorted(semesters[semester], key=lambda row: row[0].assignment.subject.code)
        sgpa = None
        if all(result for _, result in rows):
            points = [(e.assignment.subject.credits, r.grade_point) for e, r in rows]
            sgpa = grade_average(points)
            counted += points
        semesters_out.append(
            SemesterResultOut(
                number=semester.number,
                sgpa=sgpa,
                percentage=to_percentage(sgpa),
                subjects=[
                    SubjectResultOut(
                        subject=SubjectBrief.model_validate(e.assignment.subject),
                        credits=e.assignment.subject.credits,
                        academic_year=e.assignment.academic_year,
                        marks=scores_out(
                            SCHEMES[e.assignment.subject.scheme], scores.get(e.id, {})
                        )
                        if result and not result.official
                        else [],
                        result=result_out(result),
                    )
                    for e, result in rows
                ],
            )
        )
    cgpa = grade_average(counted)
    return StudentResultsOut(
        full_name=student.user.full_name,
        roll_number=student.roll_number,
        course=CourseBrief.model_validate(student.course),
        semesters=semesters_out,
        cgpa=cgpa,
        percentage=to_percentage(cgpa),
        percentage_rule=PercentageRule(
            factor=PERCENTAGE_FACTOR, deduction=PERCENTAGE_DEDUCTION
        ),
    )


@router.get("/my/results")
def my_results(
    db: DbSession, user: User = Depends(require_roles(Role.STUDENT))
) -> StudentResultsOut:
    """The logged-in student's published results."""
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Your student record is not set up yet")
    return student_results(db, student)


@router.get("/students/{student_id}/results", dependencies=[admin_only])
def results_of_student(student_id: Id, db: DbSession) -> StudentResultsOut:
    """Any student's published results, for the admin."""
    return student_results(db, get_or_404(db, Student, student_id))

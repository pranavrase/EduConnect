"""The college's marks and grading rules. To change a rule, change it here.

Each subject follows one scheme, which says how its marks are split, what is
needed to pass and which grades there are.

STANDARD has fixed limits: 80 marks are always an A+. The other schemes follow
the draft Exam Process Manual of P. R. Pote Patil College of Engineering, where
a class of 25 or more is graded relative to its own average.
"""

import enum
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


class Component(str, enum.Enum):
    ASSIGNMENT = "assignment"
    UNIT_TEST_1 = "unit_test_1"
    UNIT_TEST_2 = "unit_test_2"
    END_SEM = "end_sem"
    CONTINUOUS = "continuous"


class Scheme(str, enum.Enum):
    STANDARD = "standard"
    THEORY_100 = "theory_100"
    THEORY_50 = "theory_50"
    PRACTICAL_50 = "practical_50"
    CONTINUOUS_50 = "continuous_50"
    PROJECT_200 = "project_200"
    THEORY_CONTINUOUS_50 = "theory_continuous_50"
    INTERNSHIP_300 = "internship_300"


@dataclass(frozen=True)
class Part:
    label: str
    maximum: int


@dataclass(frozen=True)
class SchemeRules:
    label: str
    parts: Mapping[Component, Part]  # in the order in which they are shown
    pass_percent: int
    points: Mapping[str, Decimal]  # every grade with its grade points, best first
    fail_grade: str
    limits: tuple[tuple[int, str], ...]  # (lowest percentage, grade), best first
    relative: bool  # grade a large class relative to its average

    @property
    def maximum(self) -> int:
        return sum(part.maximum for part in self.parts.values())

    @property
    def pass_marks(self) -> Decimal:
        return Decimal(self.maximum * self.pass_percent) / 100


STANDARD_LIMITS = (
    (90, "O"), (80, "A+"), (70, "A"), (60, "B+"), (50, "B"), (45, "C"), (40, "P"),
)
STANDARD_POINTS = {
    grade: Decimal(point)
    for grade, point in [
        ("O", 10), ("A+", 9), ("A", 8), ("B+", 7), ("B", 6), ("C", 5), ("P", 4), ("F", 0),
    ]
}

THEORY_LIMITS = ((90, "AA"), (80, "AB"), (70, "BA"), (60, "BB"), (50, "CA"), (40, "CB"))
PRACTICAL_LIMITS = ((95, "AA"), (90, "AB"), (80, "BA"), (70, "BB"), (60, "CA"), (50, "CB"))
COLLEGE_POINTS = {
    grade: Decimal(point)
    for grade, point in [
        ("AA", "10"), ("AB", "9"), ("BA", "8.25"), ("BB", "7.5"),
        ("CA", "6.75"), ("CB", "6"), ("CC", "5"), ("FF", "0"),
    ]
}

# Relative grading: how many standard deviations above or below the class average
# the marks must at least be. Anyone below the last row who has passed gets
# LOWEST_PASS_GRADE.
RELATIVE_LIMITS = (
    (Decimal("1.5"), "AA"), (Decimal("1"), "AB"), (Decimal("0.5"), "BA"),
    (Decimal("0"), "BB"), (Decimal("-0.5"), "CA"), (Decimal("-1"), "CB"),
)
LOWEST_PASS_GRADE = "CC"
RELATIVE_CLASS_SIZE = 25  # smaller classes use the fixed limits


def college_scheme(label: str, parts: Mapping[Component, Part], *, theory: bool) -> SchemeRules:
    return SchemeRules(
        label=label,
        parts=parts,
        pass_percent=40 if theory else 50,
        points=COLLEGE_POINTS,
        fail_grade="FF",
        limits=THEORY_LIMITS if theory else PRACTICAL_LIMITS,
        relative=True,
    )


SCHEMES = {
    Scheme.STANDARD: SchemeRules(
        label="Standard, 100 marks",
        parts={
            Component.ASSIGNMENT: Part("Assignment", 10),
            Component.UNIT_TEST_1: Part("Unit Test 1", 15),
            Component.UNIT_TEST_2: Part("Unit Test 2", 15),
            Component.END_SEM: Part("End Sem Exam", 60),
        },
        pass_percent=40,
        points=STANDARD_POINTS,
        fail_grade="F",
        limits=STANDARD_LIMITS,
        relative=False,
    ),
    Scheme.THEORY_100: college_scheme(
        "College theory, 100 marks",
        {
            Component.ASSIGNMENT: Part("Teacher's Assessment", 10),
            Component.UNIT_TEST_1: Part("MSE-1", 15),
            Component.UNIT_TEST_2: Part("MSE-2", 15),
            Component.END_SEM: Part("End Sem Exam", 60),
        },
        theory=True,
    ),
    Scheme.THEORY_50: college_scheme(
        "College theory, 50 marks",
        {
            Component.CONTINUOUS: Part("Continuous Evaluation", 20),
            Component.END_SEM: Part("End Sem Exam", 30),
        },
        theory=True,
    ),
    Scheme.PRACTICAL_50: college_scheme(
        "College practical, 50 marks",
        {
            Component.CONTINUOUS: Part("Continuous Evaluation", 25),
            Component.END_SEM: Part("Practical Exam", 25),
        },
        theory=False,
    ),
    Scheme.CONTINUOUS_50: college_scheme(
        "College continuous evaluation, 50 marks",
        {Component.CONTINUOUS: Part("Continuous Evaluation", 50)},
        theory=False,
    ),
    Scheme.PROJECT_200: college_scheme(
        "College major project, 200 marks",
        {
            Component.CONTINUOUS: Part("Continuous Evaluation", 100),
            Component.END_SEM: Part("Project Exam", 100),
        },
        theory=False,
    ),
    Scheme.THEORY_CONTINUOUS_50: college_scheme(
        "College theory without an exam, 50 marks",
        {Component.CONTINUOUS: Part("Continuous Evaluation", 50)},
        theory=True,
    ),
    Scheme.INTERNSHIP_300: college_scheme(
        "College internship, 300 marks",
        {Component.CONTINUOUS: Part("Continuous Evaluation", 300)},
        theory=False,
    ),
}

# Percentage = (SGPA - 0.75) x 10, as printed on the college's grade report. The app
# uses it for the CGPA too. Universities differ, so check the mark sheet.
PERCENTAGE_FACTOR = Decimal("10")
PERCENTAGE_DEDUCTION = Decimal("0.75")


@dataclass(frozen=True)
class Result:
    total: Decimal
    maximum: int
    pass_marks: Decimal
    grade: str
    grade_point: Decimal
    passed: bool
    official: bool = False  # declared elsewhere, not worked out here


@dataclass(frozen=True)
class ClassStatistics:
    """The totals of a class in numbers, for relative grading"""

    size: int
    mean: Decimal
    deviation: Decimal


def make_result(rules: SchemeRules, total: Decimal, grade: str, official=False) -> Result:
    return Result(
        total=total,
        maximum=rules.maximum,
        pass_marks=rules.pass_marks,
        grade=grade,
        grade_point=rules.points[grade],
        passed=grade != rules.fail_grade,
        official=official,
    )


def is_relative(rules: SchemeRules, statistics: ClassStatistics | None) -> bool:
    return (
        rules.relative
        and statistics is not None
        and statistics.size >= RELATIVE_CLASS_SIZE
        and statistics.deviation > 0  # if everyone has the same marks, nobody is better
    )


def subject_result(
    scores: Mapping[Component, Decimal | None],
    rules: SchemeRules = SCHEMES[Scheme.STANDARD],
    statistics: ClassStatistics | None = None,
) -> Result | None:
    """Work out a subject's result, or None while any marks are missing.

    A score of None means the student was absent, which counts as 0.
    """
    if any(component not in scores for component in rules.parts):
        return None
    total = sum((scores[component] or Decimal(0) for component in rules.parts), Decimal(0))
    if total < rules.pass_marks:
        grade = rules.fail_grade
    elif is_relative(rules, statistics):
        grade = next(
            (
                grade
                for steps, grade in RELATIVE_LIMITS
                if total >= statistics.mean + steps * statistics.deviation
            ),
            LOWEST_PASS_GRADE,
        )
    else:
        percent = total * 100 / rules.maximum
        grade = next(grade for lowest, grade in rules.limits if percent >= lowest)
    return make_result(rules, total, grade)


def grade_average(subjects: Iterable[tuple[Decimal, Decimal]]) -> Decimal | None:
    """SGPA or CGPA from (credits, grade point) pairs.

    sum(credits x grade point) / sum(credits), so a subject with more credits
    counts for more. Subjects with 0 credits do not count at all.
    """
    subjects = list(subjects)
    credits = sum((c for c, _ in subjects), Decimal(0))
    if credits == 0:
        return None
    points = sum((c * point for c, point in subjects), Decimal(0))
    return (points / credits).quantize(Decimal("0.01"), ROUND_HALF_UP)


def to_percentage(average: Decimal | None) -> Decimal | None:
    """An SGPA or CGPA as a percentage"""
    if average is None:
        return None
    percentage = (average - PERCENTAGE_DEDUCTION) * PERCENTAGE_FACTOR
    return max(percentage, Decimal(0)).quantize(Decimal("0.01"), ROUND_HALF_UP)

"""The college's own marks system: other maximum marks, AA to FF and relative grades"""

from decimal import Decimal

import pytest

from app.grading import SCHEMES, ClassStatistics, Component, Scheme, subject_result

THEORY = SCHEMES[Scheme.THEORY_100]
PRACTICAL = SCHEMES[Scheme.PRACTICAL_50]


def theory(total, statistics=None):
    """A result with this total: 40 internal marks at most, the rest from the exam"""
    total = Decimal(str(total))
    internal = min(total, Decimal(40))
    scores = {
        Component.ASSIGNMENT: internal / 4,
        Component.UNIT_TEST_1: internal * 3 / 8,
        Component.UNIT_TEST_2: internal * 3 / 8,
        Component.END_SEM: total - internal,
    }
    return subject_result(scores, THEORY, statistics)


# --- Rules ---


@pytest.mark.parametrize(
    ("scheme", "maximum", "pass_marks"),
    [
        ("standard", 100, 40), ("theory_100", 100, 40), ("theory_50", 50, 20),
        ("practical_50", 50, 25), ("continuous_50", 50, 25), ("project_200", 200, 100),
        ("theory_continuous_50", 50, 20), ("internship_300", 300, 150),
    ],
)
def test_maximum_and_pass_marks(scheme, maximum, pass_marks):
    rules = SCHEMES[Scheme(scheme)]
    assert (rules.maximum, rules.pass_marks) == (maximum, pass_marks)


def test_every_grade_has_points():
    for rules in SCHEMES.values():
        assert {grade for _, grade in rules.limits} | {rules.fail_grade} <= set(rules.points)
        assert rules.limits[-1][0] == rules.pass_percent


@pytest.mark.parametrize(
    ("total", "grade", "point"),
    [
        (90, "AA", "10"), (89.5, "AB", "9"), (70, "BA", "8.25"), (60, "BB", "7.5"),
        (50, "CA", "6.75"), (40, "CB", "6"), (39.5, "FF", "0"),
    ],
)
def test_small_class_has_fixed_limits(total, grade, point):
    small = ClassStatistics(size=24, mean=Decimal(20), deviation=Decimal(5))
    for statistics in (None, small):
        result = theory(total, statistics)
        assert (result.grade, result.grade_point) == (grade, Decimal(point))


@pytest.mark.parametrize(
    ("internal", "exam", "grade"),
    [(25, 22.5, "AA"), (20, 20, "BA"), (12, 13, "CB"), (12, 12.5, "FF"), (None, 25, "CB")],
)
def test_practicals_need_half(internal, exam, grade):
    scores = {
        Component.CONTINUOUS: None if internal is None else Decimal(internal),
        Component.END_SEM: Decimal(str(exam)),
    }
    assert subject_result(scores, PRACTICAL).grade == grade


@pytest.mark.parametrize(
    ("total", "grade"),
    [
        (75, "AA"), (74.5, "AB"), (70, "AB"), (65, "BA"), (60, "BB"), (59.5, "CA"),
        (55, "CA"), (50, "CB"), (49.5, "CC"), (40, "CC"), (39.5, "FF"),
    ],
)
def test_large_class_is_graded_relative_to_its_average(total, grade):
    large = ClassStatistics(size=25, mean=Decimal(60), deviation=Decimal(10))
    assert theory(total, large).grade == grade


def test_same_marks_for_everyone_use_the_fixed_limits():
    same = ClassStatistics(size=30, mean=Decimal(45), deviation=Decimal(0))
    assert theory(45, same).grade == "CB"


# --- API ---


@pytest.fixture
def add_subject(admin, college):
    semester = admin.get(f"/courses/{college['BCA']}").json()["semesters"][0]["id"]

    def _add(code, scheme, credits=3):
        data = {
            "semester_id": semester, "name": f"Subject {code}", "code": code,
            "credits": credits, "scheme": scheme,
        }
        return admin.post("/subjects", json=data)

    return _add


@pytest.fixture
def make_class(admin, add_subject, add_faculty, add_class):
    teacher = add_faculty("EMP1").json()["id"]

    def _make(code, scheme, rolls, credits=3):
        subject = add_subject(code, scheme, credits).json()
        id_ = add_class(teacher, subject_id=subject["id"]).json()["id"]
        for roll in rolls:
            admin.post(f"/assignments/{id_}/enrollments", json={"roll_number": roll})
        students = admin.get(f"/assignments/{id_}").json()["students"]
        return {
            "url": f"/assignments/{id_}", "subject": subject,
            "ids": {s["roll_number"]: s["enrollment_id"] for s in students},
        }

    return _make


def put_marks(client, class_, rows):
    """`rows` is {roll number: {component: score}}."""
    marks = [
        {"enrollment_id": class_["ids"][roll], "component": key, "score": score}
        for roll, scores in rows.items()
        for key, score in scores.items()
    ]
    return client.put(f"{class_['url']}/marks", json={"marks": marks})


def test_internship_has_300_marks(admin, add_student, make_class):
    add_student("S1")
    internship = make_class("INT", "internship_300", ["S1"], credits=12)
    assert put_marks(admin, internship, {"S1": {"continuous": 300.5}}).status_code == 422
    saved = put_marks(admin, internship, {"S1": {"continuous": 300}}).json()
    result = saved["students"][0]["result"]
    assert (result["total"], result["pass_marks"], result["grade"]) == (300, 150, "AA")


def test_marks_follow_the_scheme(admin, add_student, make_class):
    add_student("S1")
    lab = make_class("LAB", "practical_50", ["S1"])
    sheet = admin.get(f"{lab['url']}/marks").json()
    assert [(c["key"], c["maximum"]) for c in sheet["components"]] == [
        ("continuous", 25), ("end_sem", 25),
    ]
    assert (sheet["maximum"], sheet["pass_marks"], sheet["statistics"]) == (50, 25, None)

    assert put_marks(admin, lab, {"S1": {"end_sem": 25.5}}).status_code == 422
    assert put_marks(admin, lab, {"S1": {"unit_test_1": 5}}).status_code == 422
    saved = put_marks(admin, lab, {"S1": {"continuous": 22, "end_sem": 20}}).json()
    result = saved["students"][0]["result"]
    assert (result["total"], result["maximum"], result["grade"]) == (42, 50, "BA")


def test_scheme_is_fixed_once_there_are_marks(admin, add_student, make_class):
    add_student("S1")
    class_ = make_class("LAB", "practical_50", ["S1"])
    url = f"/subjects/{class_['subject']['id']}"
    changed = admin.put(url, json={**class_["subject"], "scheme": "theory_50"})
    assert changed.json()["scheme"] == "theory_50"
    put_marks(admin, class_, {"S1": {"continuous": 5}})
    assert admin.put(url, json=class_["subject"]).status_code == 409
    # Everything else can still change.
    renamed = admin.put(url, json={**changed.json(), "name": "New name"})
    assert renamed.json()["name"] == "New name"


def test_relative_grades_in_a_class_of_25(client, admin, add_student, make_class, as_user):
    rolls = [f"S{number:02}" for number in range(1, 26)]
    for roll in rolls:
        add_student(roll)
    class_ = make_class("LAB", "practical_50", rolls)
    # 12 students with 30, 12 with 40 and one with 35: the average is 35.
    totals = dict(zip(rolls, [30] * 12 + [40] * 12 + [35]))

    def enter(some):
        rows = {r: {"continuous": totals[r] - 15, "end_sem": 15} for r in some}
        sheet = put_marks(admin, class_, rows).json()
        return sheet, {s["roll_number"]: s["result"] for s in sheet["students"]}

    sheet, results = enter(rolls[:24])
    assert sheet["statistics"] is None  # 24 complete results are still a small class
    assert results["S13"]["grade"] == "BA"  # 80%

    sheet, results = enter(rolls[24:])
    assert sheet["statistics"] == {"mean": 35, "deviation": 5}
    assert (results["S01"]["grade"], results["S13"]["grade"], results["S25"]["grade"]) == (
        "CB", "AB", "BB",
    )
    # The student gets the same grade, although only their own marks are sent.
    admin.post(f"{class_['url']}/publish")
    mine = client.get("/my/results", headers=as_user("s13@college.demo")).json()
    subject = next(
        s for s in mine["semesters"][0]["subjects"] if s["subject"]["code"] == "LAB"
    )
    assert subject["result"]["grade"] == "AB"
    assert [m["score"] for m in subject["marks"]] == [25, 15]


def test_official_result(client, admin, add_student, make_class, as_user):
    add_student("S1")
    class_ = make_class("T1", "theory_100", ["S1"], credits=3)
    url = f"/enrollments/{class_['ids']['S1']}/official-result"
    assert admin.delete(url).status_code == 404

    for wrong in ({"total": 100.5, "grade": "AA"}, {"total": 70, "grade": "A+"}):
        assert admin.put(url, json=wrong).status_code == 422
    for code in ("emp1", "s1"):
        headers = as_user(f"{code}@college.demo")
        data = {"total": 71, "grade": "BB"}
        assert client.put(url, json=data, headers=headers).status_code == 403
        assert client.delete(url, headers=headers).status_code == 403

    admin.put(url, json={"total": 60, "grade": "ca"})
    sheet = admin.put(url, json={"total": 71, "grade": "bb"}).json()
    result = sheet["students"][0]["result"]
    assert (result["total"], result["grade"], result["official"]) == (71, "BB", True)

    lab = make_class("LAB", "practical_50", ["S1"], credits=1)
    put_marks(admin, lab, {"S1": {"continuous": 25, "end_sem": 25}})
    for each in (class_, lab):
        assert admin.post(f"{each['url']}/publish").status_code == 200
    [semester] = client.get("/my/results", headers=as_user("s1@college.demo")).json()["semesters"]
    assert semester["sgpa"] == 8.13  # (3 x 7.5 + 1 x 10) / 4 = 8.125
    assert semester["percentage"] == 73.8  # (8.13 - 0.75) x 10
    assert [s["marks"] == [] for s in semester["subjects"]] == [False, True]

    # Locked together with the marks once published.
    assert admin.put(url, json={"total": 71, "grade": "BB"}).status_code == 409
    assert admin.delete(url).status_code == 409
    admin.post(f"{class_['url']}/unpublish")
    assert admin.delete(url).json()["students"][0]["result"] is None


def test_dashboard_has_the_maximum(client, admin, add_student, make_class, as_user):
    add_student("S1")
    lab = make_class("LAB", "practical_50", ["S1"])
    put_marks(admin, lab, {"S1": {"continuous": 20, "end_sem": 20}})
    admin.post(f"{lab['url']}/publish")
    [row] = client.get("/dashboard/student", headers=as_user("s1@college.demo")).json()["results"]
    assert (row["total"], row["maximum"], row["pass_percent"]) == (40, 50, 50)

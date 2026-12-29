from decimal import Decimal

import pytest

from app import grading
from app.grading import SCHEMES, Component, Scheme, grade_average, subject_result

STANDARD = SCHEMES[Scheme.STANDARD]
PARTS = [c.value for c in STANDARD.parts]


# --- Grading rules ---


def result_for(*scores):
    return subject_result(
        {c: None if s is None else Decimal(str(s)) for c, s in zip(Component, scores)}
    )


def test_marks_add_up_to_100_with_40_internal():
    assert STANDARD.maximum == 100
    assert STANDARD.parts[Component.END_SEM].maximum == 60
    assert STANDARD.pass_marks == 40 == STANDARD.limits[-1][0]


@pytest.mark.parametrize(
    ("scores", "total", "grade", "point", "passed"),
    [
        ((10, 15, 15, 60), 100, "O", 10, True),
        ((10, 15, 15, 50), 90, "O", 10, True),
        ((10, 15, 14.5, 50), 89.5, "A+", 9, True),
        ((5, 5, 5, 25), 40, "P", 4, True),  # exactly 40 passes
        ((5, 5, 5, 24.5), 39.5, "F", 0, False),
        ((8, 10, None, 30), 48, "C", 5, True),  # absent counts as 0
        ((None, None, None, None), 0, "F", 0, False),
    ],
)
def test_subject_result(scores, total, grade, point, passed):
    result = result_for(*scores)
    assert result.total == Decimal(str(total))
    assert (result.grade, result.grade_point, result.passed) == (grade, point, passed)


def test_no_result_until_all_marks_are_entered():
    assert result_for(10, 15, 15) is None


def test_grade_average_uses_credits():
    # (4 x 8 + 4 x 6 + 1.5 x 10) / 9.5 = 71 / 9.5 = 7.4736...
    subjects = [(Decimal(4), 8), (Decimal(4), 6), (Decimal("1.5"), 10)]
    assert grade_average(subjects) == Decimal("7.47")
    assert grade_average([(Decimal(4), 8), (Decimal(0), 0)]) == 8
    assert grade_average([(Decimal(8), 6), (Decimal(8), 7), (Decimal(8), 7)]) == Decimal("6.67")
    assert grade_average([]) is None


# --- API ---


@pytest.fixture
def school_class(admin, add_faculty, add_student, add_class):
    """A class of EMP1 with BCA1 and BCA2, plus another teacher, EMP2."""
    add_student("BCA1")
    add_student("BCA2")
    add_faculty("EMP2")
    faculty = add_faculty("EMP1").json()["id"]
    id_ = add_class(faculty).json()["id"]
    admin.post(f"/assignments/{id_}/enroll-section")
    students = admin.get(f"/assignments/{id_}").json()["students"]
    return {
        "id": id_, "url": f"/assignments/{id_}", "faculty": faculty,
        "enrollments": {s["roll_number"]: s["enrollment_id"] for s in students},
    }


@pytest.fixture
def teacher(school_class, as_user):
    return as_user("emp1@college.demo")


def cells(enrollment_id, *scores):
    """Marks in the order Assignment, Unit Test 1, Unit Test 2, End Sem. "AB" = absent."""
    return [
        {"enrollment_id": enrollment_id, "component": part, "absent": True}
        if score == "AB"
        else {"enrollment_id": enrollment_id, "component": part, "score": score}
        for part, score in zip(PARTS, scores)
    ]


@pytest.fixture
def enter(client, school_class, teacher):
    def _enter(roll, *scores, headers=None):
        marks = cells(school_class["enrollments"][roll], *scores)
        return client.put(
            f"{school_class['url']}/marks", json={"marks": marks}, headers=headers or teacher
        )

    return _enter


def test_enter_change_and_clear_marks(client, school_class, teacher, enter):
    assert enter("BCA1", 8, 12.5).status_code == 200
    first, second = enter("BCA2", 5, "AB", 6, 20).json()["students"]
    assert [m["score"] for m in first["marks"]] == [8, 12.5]
    assert first["result"] is None
    assert second["marks"][1] == {
        "key": "unit_test_1", "label": "Unit Test 1", "maximum": 15, "score": None, "absent": True,
    }
    assert second["result"] == {
        "total": 31, "maximum": 100, "pass_marks": 40, "grade": "F", "grade_point": 0,
        "passed": False, "official": False,
    }

    first = enter("BCA1", 9, None, 10, 45).json()["students"][0]  # clears Unit Test 1
    assert [m["key"] for m in first["marks"]] == ["assignment", "unit_test_2", "end_sem"]
    first = enter("BCA1", 9, 12).json()["students"][0]
    assert (first["result"]["total"], first["result"]["grade"]) == (76, "A")
    saved = client.get(f"{school_class['url']}/marks", headers=teacher).json()
    assert saved["students"] == [first, second]


@pytest.mark.parametrize(
    "scores", [(10.5,), (0, 15.5), (0, 0, 16), (0, 0, 0, 60.5), (-1,), (7.3,)]
)
def test_impossible_marks_are_rejected(enter, scores):
    assert enter("BCA1", *scores).status_code == 422


def test_marks_need_an_enrolled_student(client, school_class, teacher):
    url = f"{school_class['url']}/marks"
    response = client.put(url, json={"marks": cells(999_999, 5)}, headers=teacher)
    assert response.status_code == 409
    both = {**cells(1, 5)[0], "absent": True}
    assert client.put(url, json={"marks": [both]}, headers=teacher).status_code == 422


def test_publish_needs_all_marks_then_locks(
    client, admin, school_class, teacher, enter, add_student, as_user
):
    url, student = school_class["url"], as_user("bca1@college.demo")

    def my_subject():
        return client.get("/my/results", headers=student).json()["semesters"][0]["subjects"][0]

    enter("BCA1", 8, 12, 13, 45)
    assert client.post(f"{url}/publish", headers=teacher).status_code == 409
    enter("BCA2", 5, 5, 5, 25)
    # Complete but not published: the student sees no marks at all.
    assert (my_subject()["result"], my_subject()["marks"]) == (None, [])

    published = client.post(f"{url}/publish", headers=teacher)
    assert published.json()["assignment"]["results_published"] is True
    assert my_subject()["result"]["total"] == 78
    assert [m["score"] for m in my_subject()["marks"]] == [8, 12, 13, 45]

    # Locked for everyone, and nobody can join without marks.
    assert enter("BCA1", 10).status_code == 409
    assert admin.put(f"{url}/marks", json={"marks": cells(1, 5)}).status_code == 409
    add_student("BCA3")
    assert admin.post(f"{url}/enroll-section").status_code == 409
    assert (
        admin.post(f"{url}/enrollments", json={"roll_number": "BCA3"}).status_code == 409
    )

    assert client.post(f"{url}/unpublish", headers=teacher).status_code == 403
    assert admin.post(f"{url}/unpublish").status_code == 200
    assert my_subject()["result"] is None
    assert enter("BCA1", 10).status_code == 200


def test_only_the_teacher_and_admin_open_marks(client, admin, school_class, as_user):
    url = school_class["url"]
    body = {"marks": cells(1, 5)}
    for email in ("emp2@college.demo", "bca1@college.demo"):
        headers = as_user(email)
        assert client.get(f"{url}/marks", headers=headers).status_code == 404
        assert client.put(f"{url}/marks", json=body, headers=headers).status_code == 404
        assert client.post(f"{url}/publish", headers=headers).status_code == 404
        assert client.post(f"{url}/unpublish", headers=headers).status_code == 403
    assert client.get(f"{url}/marks", headers={"Authorization": ""}).status_code == 401
    assert admin.get(f"{url}/marks").status_code == 200


def test_results_pages_are_limited_by_role(client, admin, school_class, teacher, as_user):
    students = admin.get("/students").json()["items"]
    first = as_user("bca1@college.demo")
    assert client.get("/my/results", headers=first).json()["roll_number"] == "BCA1"
    assert client.get("/my/results", headers=teacher).status_code == 403
    for student in students:
        url = f"/students/{student['id']}/results"
        assert admin.get(url).json()["roll_number"] == student["roll_number"]
        assert client.get(url, headers=first).status_code == 403
        assert client.get(url, headers=teacher).status_code == 403


def test_marks_protect_the_enrollment_and_class(admin, school_class, enter):
    enter("BCA1", 5)
    enrollment = school_class["enrollments"]["BCA1"]
    assert admin.delete(f"/enrollments/{enrollment}").status_code == 409
    assert admin.delete(school_class["url"]).status_code == 409


def test_sgpa_and_cgpa(client, admin, college, school_class, add_class, as_user):
    """Two semesters with different credits, worked out by hand."""
    semesters = admin.get(f"/courses/{college['BCA']}").json()["semesters"]
    student = as_user("bca1@college.demo")

    def add_result(semester, code, credits, *scores, publish=True, **changes):
        subject = admin.post(
            "/subjects",
            json={"semester_id": semester["id"], "name": code, "code": code, "credits": credits},
        ).json()["id"]
        return add_attempt(subject, *scores, publish=publish, **changes)

    def add_attempt(subject, *scores, publish=True, **changes):
        id_ = add_class(school_class["faculty"], subject_id=subject, **changes).json()["id"]
        url = f"/assignments/{id_}"
        admin.post(f"{url}/enrollments", json={"roll_number": "BCA1"})
        enrollment = admin.get(url).json()["students"][0]["enrollment_id"]
        admin.put(f"{url}/marks", json={"marks": cells(enrollment, *scores)})
        if publish:
            assert admin.post(f"{url}/publish").status_code == 200
        return url

    def results():
        data = client.get("/my/results", headers=student).json()
        return [s["sgpa"] for s in data["semesters"]], data["cgpa"]

    # Semester 1 still has the C1 subject (4 credits) of the class without marks.
    add_result(semesters[0], "M1", 1.5, 10, 15, 15, 50)  # 90 -> O, 10 points
    second = add_result(semesters[1], "D2", 3, 5, 5, 5, 20)  # 35 -> F, 0 points
    add_result(semesters[1], "E2", 3, 8, 12, 10, 40)  # 70 -> A, 8 points
    # Semester 1 is incomplete, so only semester 2 counts: (3x0 + 3x8) / 6 = 4
    assert results() == ([None, 4.0], 4.0)

    for roll, enrollment in school_class["enrollments"].items():
        admin.put(
            f"{school_class['url']}/marks", json={"marks": cells(enrollment, 5, 10, 10, 30)}
        )  # 55 -> B, 6 points
    admin.post(f"{school_class['url']}/publish")
    # Semester 1: (4x6 + 1.5x10) / 5.5 = 7.09.  Overall: (39 + 24) / 11.5 = 5.48
    assert results() == ([7.09, 4.0], 5.48)
    data = client.get("/my/results", headers=student).json()
    assert [s["percentage"] for s in data["semesters"]] == [63.4, 32.5]
    assert data["percentage"] == 47.3
    assert data["percentage_rule"] == {"factor": 10.0, "deduction": 0.75}

    # The failed subject is repeated next year and passed: 60 -> B+, 7 points.
    subject = admin.get(second).json()["subject"]["id"]
    repeat = add_attempt(subject, 8, 10, 10, 32, publish=False, academic_year="2027-28")
    assert results() == ([7.09, 4.0], 5.48)  # the old result stays until publication
    admin.post(f"{repeat}/publish")
    # Semester 2: (3x7 + 3x8) / 6 = 7.5.  Overall: (39 + 45) / 11.5 = 7.30
    assert results() == ([7.09, 7.5], 7.3)


def test_percentage_follows_the_rule():
    assert grading.to_percentage(Decimal("7.75")) == Decimal("70.00")
    assert grading.to_percentage(Decimal("0.5")) == 0  # never below 0
    assert grading.to_percentage(None) is None

from datetime import date, timedelta

import pytest

from app.academic import current_academic_year
from app.attendance import attendance_stats

TODAY = date.today()
YEAR = current_academic_year()


# --- Calculations ---


@pytest.mark.parametrize(
    ("attended", "held", "percentage", "is_low", "needed"),
    [
        (0, 0, None, False, 0),
        (3, 4, 75.0, False, 0),  # exactly 75% is enough
        (2, 3, 66.6, True, 1),
        (12, 20, 60.0, True, 12),
        (0, 1, 0.0, True, 3),
        (2249, 3000, 74.9, True, 4),  # 74.97% must not show as 75%
        (10, 10, 100.0, False, 0),
    ],
)
def test_attendance_stats(attended, held, percentage, is_low, needed):
    stats = attendance_stats(attended, held, 75)
    assert (stats.percentage, stats.is_low, stats.classes_needed) == (percentage, is_low, needed)


def test_classes_needed_is_the_smallest_number_that_works():
    for held in range(1, 60):
        for attended in range(held + 1):
            stats = attendance_stats(attended, held, 75)
            n = stats.classes_needed
            assert not attendance_stats(attended + n, held + n, 75).is_low
            if stats.is_low:
                assert attendance_stats(attended + n - 1, held + n - 1, 75).is_low


# --- API ---


@pytest.fixture
def school_class(admin, add_faculty, add_student, add_class):
    """A class taught by EMP1 with students BCA1 and BCA2, and another by EMP2."""
    add_student("BCA1")
    add_student("BCA2")
    own = add_class(add_faculty("EMP1").json()["id"], academic_year=YEAR).json()["id"]
    other = add_class(
        add_faculty("EMP2").json()["id"], academic_year=YEAR, section="B"
    ).json()["id"]
    admin.post(f"/assignments/{own}/enroll-section")
    students = admin.get(f"/assignments/{own}").json()["students"]
    return {
        "id": own,
        "other": other,
        "enrollments": {s["roll_number"]: s["enrollment_id"] for s in students},
    }


@pytest.fixture
def teacher(school_class, as_user):
    return as_user("emp1@college.demo")


@pytest.fixture
def take(client, school_class, teacher):
    """Take attendance as the teacher; `present` lists the roll numbers."""

    def _take(present=("BCA1", "BCA2"), day=TODAY, period=1, headers=None, **changes):
        data = {
            "date": str(day),
            "period": period,
            "records": [
                {"enrollment_id": id_, "present": roll in present}
                for roll, id_ in school_class["enrollments"].items()
            ],
            **changes,
        }
        return client.post(
            f"/assignments/{school_class['id']}/sessions", json=data, headers=headers or teacher
        )

    return _take


def test_teacher_takes_and_views_attendance(client, school_class, teacher, take):
    created = take(present=["BCA1"])
    assert created.status_code == 201
    assert (created.json()["present"], created.json()["total"]) == (1, 2)
    take(period=2)
    take(day=TODAY - timedelta(days=1), present=["BCA1"])

    report = client.get(f"/assignments/{school_class['id']}/attendance", headers=teacher).json()
    assert report["minimum"] == 75
    assert [(s["date"], s["period"]) for s in report["sessions"]] == [
        (str(TODAY), 2), (str(TODAY), 1), (str(TODAY - timedelta(days=1)), 1),
    ]
    first, second = (s["stats"] for s in report["students"])
    assert (first["attended"], first["held"], first["is_low"]) == (3, 3, False)
    assert (second["attended"], second["percentage"], second["is_low"]) == (1, 33.3, True)


def test_same_period_cannot_be_taken_twice(take):
    assert take().status_code == 201
    assert take().status_code == 409
    assert take(period=2).status_code == 201


def test_dates_are_checked(take):
    assert take(day=TODAY + timedelta(days=1)).status_code == 409
    assert take(day=TODAY.replace(year=TODAY.year - 2, day=1)).status_code == 409
    assert take(period=0).status_code == 422
    assert take(period=11).status_code == 422


def test_every_student_is_marked_exactly_once(school_class, take):
    first, second = (
        {"enrollment_id": id_, "present": True} for id_ in school_class["enrollments"].values()
    )
    stranger = {"enrollment_id": 999_999, "present": True}
    for records in ([first], [first, first], [first, stranger], [first, second, second]):
        assert take(records=records).status_code == 409
    assert take(records=[]).status_code == 422
    assert take(records=[first, second]).status_code == 201


def test_correct_and_delete_a_session(client, teacher, take):
    session = take(present=["BCA1"]).json()["id"]
    take(period=2)
    url = f"/sessions/{session}"
    detail = client.get(url, headers=teacher).json()
    assert [s["present"] for s in detail["students"]] == [True, False]

    def correct(period):
        records = [
            {"enrollment_id": s["enrollment_id"], "present": True} for s in detail["students"]
        ]
        data = {"date": str(TODAY), "period": period, "records": records}
        return client.put(url, json=data, headers=teacher)

    assert correct(period=2).status_code == 409
    assert correct(period=3).json()["present"] == 2
    assert client.delete(url, headers=teacher).status_code == 204
    assert client.get(url, headers=teacher).status_code == 404


def test_late_joiner_is_not_marked_absent_for_earlier_sessions(
    client, admin, school_class, teacher, take, add_student
):
    session = take().json()["id"]
    add_student("BCA3")
    admin.post(f"/assignments/{school_class['id']}/enroll-section")
    # The page the teacher had open no longer matches the class.
    assert take(period=2).status_code == 409
    report = client.get(f"/assignments/{school_class['id']}/attendance", headers=teacher).json()
    assert [s["stats"]["held"] for s in report["students"]] == [1, 1, 0]
    assert len(client.get(f"/sessions/{session}", headers=teacher).json()["students"]) == 2


def test_only_the_teacher_and_admin_have_access(
    client, admin, school_class, take, as_user
):
    session = take().json()["id"]
    paths = [
        ("GET", f"/assignments/{school_class['id']}/attendance"),
        ("POST", f"/assignments/{school_class['id']}/sessions"),
        ("GET", f"/sessions/{session}"),
        ("PUT", f"/sessions/{session}"),
        ("DELETE", f"/sessions/{session}"),
    ]
    body = {
        "date": str(TODAY), "period": 5, "records": [{"enrollment_id": 1, "present": True}],
    }
    others = [as_user("emp2@college.demo"), as_user("bca1@college.demo")]
    for method, path in paths:
        for headers in others:
            response = client.request(method, path, headers=headers, json=body)
            assert response.status_code == 404
        no_login = client.request(method, path, headers={"Authorization": ""}, json=body)
        assert no_login.status_code == 401
        if method == "GET":
            assert admin.get(path).status_code == 200


def test_student_sees_only_their_own_attendance(client, school_class, teacher, take, as_user):
    take(present=["BCA2"])
    take(present=["BCA2"], period=2)
    first, second = as_user("bca1@college.demo"), as_user("bca2@college.demo")

    mine = client.get("/my/attendance", headers=first).json()
    assert mine["minimum"] == 75
    assert [s["assignment"]["id"] for s in mine["subjects"]] == [school_class["id"]]
    assert mine["subjects"][0]["stats"] == {
        "attended": 0, "held": 2, "percentage": 0.0, "is_low": True, "classes_needed": 6,
    }
    detail = client.get(f"/my/attendance/{school_class['id']}", headers=second).json()
    assert [s["present"] for s in detail["sessions"]] == [True, True]
    assert detail["stats"]["percentage"] == 100

    assert client.get(f"/my/attendance/{school_class['other']}", headers=first).status_code == 404
    assert client.get("/my/attendance", headers=teacher).status_code == 403


def test_attendance_protects_class_and_enrollment(admin, school_class, teacher, take, client):
    session = take().json()["id"]
    enrollment = f"/enrollments/{school_class['enrollments']['BCA1']}"
    class_url = f"/assignments/{school_class['id']}"
    assert admin.delete(enrollment).status_code == 409
    assert admin.delete(class_url).status_code == 409
    client.delete(f"/sessions/{session}", headers=teacher)
    assert admin.delete(enrollment).status_code == 204
    assert admin.delete(class_url).status_code == 204

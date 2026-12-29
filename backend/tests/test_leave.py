from datetime import date, timedelta

import pytest

from app.academic import current_academic_year
from app.models import BonafideRequest

TODAY = date.today()
YEAR = current_academic_year()
PDF = b"%PDF-1.4 medical"


def day(offset):
    return str(TODAY + timedelta(days=offset))


@pytest.fixture
def people(admin, add_faculty, add_student, add_class, as_user):
    """EMP1 teaches S1 and S2. HOD1 leads their department, HOD2 another one."""
    other = admin.post("/departments", json={"name": "Civil", "code": "CIV"}).json()["id"]
    teacher = add_faculty("EMP1").json()["id"]
    add_faculty("HOD1", role="hod")
    add_faculty("HOD2", role="hod", department_id=other)
    add_student("S1")
    add_student("S2")
    class_id = add_class(teacher, academic_year=YEAR).json()["id"]
    admin.post(f"/assignments/{class_id}/enroll-section")
    students = admin.get(f"/assignments/{class_id}").json()["students"]
    codes = ("EMP1", "HOD1", "HOD2", "S1", "S2")
    return {
        **{code: as_user(f"{code}@college.demo") for code in codes},
        "class": class_id,
        "enrollments": {s["roll_number"]: s["enrollment_id"] for s in students},
    }


@pytest.fixture
def apply(client, people):
    def _apply(first=-1, last=0, code="S1", reason="Fever", file=None):
        return client.post(
            "/leave",
            data={"starts_on": day(first), "ends_on": day(last), "reason": reason},
            files={"file": ("m.pdf", file)} if file else None,
            headers=people[code],
        )

    return _apply


@pytest.fixture
def act(client, people):
    def _act(leave_id, action, code="HOD1", reason=None):
        return client.post(
            f"/leave/{leave_id}/{action}",
            json={"reason": reason} if reason else None,
            headers=people[code] if code else None,  # None is the admin
        )

    return _act


@pytest.fixture
def take(client, people):
    """Attendance for one day: S2 is always present."""

    def _take(offset, s1_present):
        ids = people["enrollments"]
        records = [
            {"enrollment_id": ids["S1"], "present": s1_present},
            {"enrollment_id": ids["S2"], "present": True},
        ]
        data = {"date": day(offset), "period": 1, "records": records}
        url = f"/assignments/{people['class']}/sessions"
        response = client.post(url, json=data, headers=people["EMP1"])
        assert response.status_code == 201
        return response.json()

    return _take


def test_approved_leave_does_not_count(client, admin, people, apply, act, take):
    take(-4, True)
    take(-3, False)  # absent without leave
    take(-1, False)
    take(0, True)  # came to class although on leave

    def mine():
        data = client.get(f"/my/attendance/{people['class']}", headers=people["S1"]).json()
        stats = data["stats"]
        days = {s["date"]: (s["present"], s["on_leave"]) for s in data["sessions"]}
        return (stats["attended"], stats["held"], stats["percentage"]), days

    assert mine()[0] == (2, 4, 50.0)
    leave = apply().json()["id"]
    assert mine()[0] == (2, 4, 50.0)  # not before the approval
    assert act(leave, "approve").status_code == 200
    stats, days = mine()
    assert stats == (2, 3, 66.6)
    assert days == {
        day(-4): (True, False), day(-3): (False, False), day(-1): (False, True), day(0): (True, False),
    }

    # The same numbers for the teacher, the HOD and the student's dashboard
    data = client.get(f"/assignments/{people['class']}/attendance", headers=people["EMP1"]).json()
    by_roll = {s["roll_number"]: s["stats"]["held"] for s in data["students"]}
    assert by_roll == {"S1": 3, "S2": 4}
    assert [(s["present"], s["on_leave"], s["total"]) for s in data["sessions"]] == [
        (2, 0, 2), (1, 1, 2), (1, 0, 2), (2, 0, 2),
    ]
    assert client.get("/dashboard/student", headers=people["S1"]).json()["attendance"] == 66.6
    hod = client.get("/dashboard/hod", headers=people["HOD1"]).json()
    assert [r["percentage"] for r in hod["low_attendance"]] == [66.6]

    # Taking the approval back restores the absence.
    assert act(leave, "reject", reason="Wrong dates").json()["status"] == "rejected"
    assert mine()[0] == (2, 4, 50.0)


def test_only_leave_days_means_no_percentage(client, people, apply, act, take):
    take(0, False)
    act(apply(0, 0).json()["id"], "approve")
    [row] = client.get("/my/attendance", headers=people["S1"]).json()["subjects"]
    assert (row["stats"]["held"], row["stats"]["percentage"], row["stats"]["is_low"]) == (0, None, False)


def test_teacher_sees_who_is_on_leave(client, people, apply, act):
    leave = apply(1, 2).json()["id"]

    def on_leave(offset, code="EMP1"):
        url = f"/assignments/{people['class']}/on-leave?on={day(offset)}"
        return client.get(url, headers=people[code])

    assert on_leave(1).json() == []
    act(leave, "approve")
    assert [on_leave(offset).json() for offset in (0, 1, 2, 3)] == [
        [], [people["enrollments"]["S1"]], [people["enrollments"]["S1"]], [],
    ]
    assert on_leave(1, "S1").status_code == 404
    assert on_leave(1, "HOD2").status_code == 404
    assert client.get("/leave", headers=people["EMP1"]).status_code == 403


def test_who_decides(client, people, apply, act):
    leave = apply().json()
    assert (leave["status"], leave["actions"], leave["has_file"]) == ("pending", ["cancel"], False)
    for code, expected in ((None, 403), ("S1", 403), ("EMP1", 403), ("HOD2", 404)):
        assert act(leave["id"], "approve", code).status_code == expected
        assert act(leave["id"], "reject", code, reason="Not now").status_code == expected
    assert act(leave["id"], "reject").status_code == 422  # needs a reason
    approved = act(leave["id"], "approve").json()
    assert (approved["status"], approved["decided_by"]) == ("approved", "Teacher HOD1")
    assert act(leave["id"], "approve").status_code == 409
    url = f"/leave/{leave['id']}"
    assert client.delete(url, headers=people["S1"]).status_code == 409  # already approved
    assert act(leave["id"], "reject", reason="Mistake").status_code == 200
    assert act(leave["id"], "approve").status_code == 409


def test_cancel(client, people, apply):
    url = f"/leave/{apply().json()['id']}"
    assert client.delete(url, headers=people["S2"]).status_code == 404
    assert client.delete(url, headers=people["HOD1"]).status_code == 403
    assert client.delete(url, headers=people["S1"]).status_code == 204
    assert apply().status_code == 201


@pytest.mark.parametrize(
    ("first", "last", "status"),
    [
        (0, 0, 201), (0, 29, 201), (-30, -30, 201), (90, 90, 201),
        (1, 0, 409), (0, 30, 409), (-31, -31, 409), (91, 91, 409),
    ],
)
def test_dates(apply, first, last, status):
    assert apply(first, last).status_code == status


def test_leaves_do_not_overlap(apply, act):
    first = apply(5, 8).json()["id"]
    for days in ((5, 8), (8, 9), (3, 5), (6, 7), (1, 20)):
        assert apply(*days).status_code == 409
    assert apply(9, 9).status_code == 201
    assert apply(5, 8, code="S2").status_code == 201
    act(first, "reject", reason="Exam week")
    assert apply(5, 8).status_code == 201


def test_file(client, admin, people, apply):
    assert apply(file=b"not a pdf").status_code == 415
    leave = apply(file=PDF).json()
    assert leave["has_file"] is True
    url = f"/leave/{leave['id']}/file"
    for headers in (people["S1"], people["HOD1"], None):
        assert client.get(url, headers=headers).content == PDF
    for code, expected in (("EMP1", 403), ("HOD2", 404), ("S2", 404)):
        assert client.get(url, headers=people[code]).status_code == expected
    without = apply(5, 5).json()["id"]
    assert client.get(f"/leave/{without}/file").status_code == 404


def test_reason_is_required(apply):
    for reason in ("", "  ", "x" * 201):
        assert apply(reason=reason).status_code == 422


def test_lists(client, admin, college, people, apply, act):
    first, second = apply().json()["id"], apply(code="S2").json()["id"]
    act(first, "approve")

    def ids(headers=None, query=""):
        data = client.get(f"/leave{query}", headers=headers).json()
        assert data["total"] == len(data["items"])
        return [item["id"] for item in data["items"]]

    assert ids() == ids(people["HOD1"]) == [second, first]
    assert ids(query="?status=pending") == [second]
    assert ids(query="?semester=2") == []
    assert ids(query=f"?department_id={college['department']}") == [second, first]
    assert ids(people["S1"]) == [first]
    assert ids(people["HOD2"]) == []


def test_login_is_required(client):
    for path in ("leave", "leave/1/file", f"assignments/1/on-leave?on={TODAY}"):
        assert client.get(f"/{path}").status_code == 401


# --- Attendance certificate ---


def test_attendance_certificate(client, admin, login, people, apply, act, take):
    office = login("receptionist")
    data = {"kind": "attendance", "purpose": "Scholarship"}

    def ask(code="S1"):
        return client.post("/bonafide", json=data, headers=people[code])

    assert ask().status_code == 409  # no attendance yet
    take(-3, False)
    take(-2, True)
    take(-1, False)
    act(apply(-1, -1).json()["id"], "approve")

    request = ask().json()
    assert (request["kind"], request["status"]) == ("attendance", "pending")
    assert ask().status_code == 409  # one open application of a kind
    bonafide = client.post("/bonafide", json={"purpose": "Bank"}, headers=people["S1"])
    assert (bonafide.status_code, bonafide.json()["kind"]) == (201, "bonafide")

    url = f"/bonafide/{request['id']}"
    assert client.post(f"{url}/approve", headers=people["HOD1"]).status_code == 200
    board = client.get("/dashboard/receptionist", headers=office).json()
    assert (board["waiting"], board["waiting_attendance"]) == (1, 1)
    issued = client.post(f"{url}/issue", headers=office).json()
    assert issued["number"] == f"AC-{request['id']:06}"
    pdf = client.get(f"{url}/certificate", headers=people["S1"])
    assert pdf.content.startswith(b"%PDF-")
    assert client.get(f"{url}/certificate", headers=people["S2"]).status_code == 404

    lists = {
        kind: [r["id"] for r in client.get(f"/bonafide?kind={kind}").json()["items"]]
        for kind in ("bonafide", "attendance")
    }
    assert lists == {"bonafide": [bonafide.json()["id"]], "attendance": [request["id"]]}


def test_attendance_statement_is_saved(client, db, login, people, act, take):
    take(-3, False)
    take(-2, True)
    data = {"kind": "attendance", "purpose": "Scholarship"}
    request = client.post("/bonafide", json=data, headers=people["S1"]).json()["id"]
    client.post(f"/bonafide/{request}/approve", headers=people["HOD1"])
    client.post(f"/bonafide/{request}/issue", headers=login("receptionist"))
    before = db.get(BonafideRequest, request).statement
    assert "attended 1 of 2 classes, which is 50.0%" in before
    assert before.endswith("C Language: 1 of 2, 50.0%")
    take(-1, True)
    db.expire_all()
    assert db.get(BonafideRequest, request).statement == before

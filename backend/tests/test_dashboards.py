from datetime import date

import pytest

from app.academic import current_academic_year
from app.models import User
from app.routers import dashboard
from app.security import hash_password
from scripts import seed
from tests.conftest import PASSWORD


@pytest.fixture
def sample(db, monkeypatch, as_user):
    """The complete sample college. Returns the headers of a demo account."""
    monkeypatch.setattr(seed.settings, "demo_password", PASSWORD)
    hashed = hash_password(PASSWORD)
    db.add_all(
        User(email=email, full_name=name, role=role, hashed_password=hashed)
        for email, name, role in seed.DEMO_USERS
    )
    seed.seed_structure(db)
    for step in (seed.seed_people, seed.seed_attendance, seed.seed_marks, seed.seed_fees):
        db.flush()
        step(db)
    db.commit()
    return lambda role: as_user(f"{role}@educonnect.demo")


def test_admin_dashboard(client, sample):
    data = client.get("/dashboard/admin", headers=sample("admin")).json()
    assert (data["students"], data["faculty"]) == (6, 2)
    assert (data["classes"], data["classes_published"]) == (3, 3)
    assert [(c["course"]["code"], c["students"]) for c in data["students_by_course"]] == [
        ("BTECH-CSE", 6)
    ]
    assert (data["fees_pending"], data["fees_overdue"]) == ("100000.00", "100000.00")
    assert data["students_overdue"] == 3
    assert len(data["collected_by_month"]) == 6
    assert sum(float(m["amount"]) for m in data["collected_by_month"]) == 165000


def test_hod_dashboard(client, sample):
    data = client.get("/dashboard/hod", headers=sample("hod")).json()
    assert data["department"]["code"] == "CSE"
    assert (data["students"], data["faculty"], data["low_students"]) == (6, 2, 1)
    assert [(r["roll_number"], r["subject"]["code"], r["percentage"])
            for r in data["low_attendance"]] == [("BCA001", "CS102", 60)]
    rates = {c["subject"]["code"]: c["pass_rate"] for c in data["classes"]}
    assert rates == {"CS103": 100, "CS102": 83.3, "CS108": 100}  # 5 of 6 passed


def test_faculty_dashboard_has_only_own_classes(client, admin, sample):
    headers = sample("faculty")
    data = client.get("/dashboard/faculty", headers=headers).json()
    assert [c["subject"]["code"] for c in data["classes"]] == ["CS103", "CS108"]
    assert (data["students"], data["low_students"]) == (6, 0)
    first = data["classes"][0]
    assert first["last_session"] < str(date.today())
    assert (first["marks_complete"], first["results_published"]) == (True, True)

    # The dashboard agrees with the attendance page of the same class.
    page = client.get(f"/assignments/{first['id']}/attendance", headers=headers).json()
    attended = sum(s["stats"]["attended"] for s in page["students"])
    held = sum(s["stats"]["held"] for s in page["students"])
    assert first["attendance"] == 1000 * attended // held / 10

    # The pass rate disappears together with the published results.
    admin.post(f"/assignments/{first['id']}/unpublish")
    after = client.get("/dashboard/faculty", headers=headers).json()["classes"][0]
    assert (after["marks_complete"], after["pass_rate"]) == (True, None)


def test_student_dashboard(client, admin, sample):
    headers = sample("student")
    data = client.get("/dashboard/student", headers=headers).json()
    assert data["attendance"] == 76.6  # (17 + 12 + 17) of 60
    assert data["cgpa"] == 7.61
    assert (data["fee_balance"], data["fee_overdue"]) == ("20000.00", "20000.00")
    assert [s["stats"]["is_low"] for s in data["subjects"]] == [True, False, False]
    assert [r["total"] for r in data["results"]] == [55.5, 78, 44]
    assert data["results_semester"] == 1

    # Unpublished results must not leak through the dashboard.
    admin.post(f"/assignments/{data['subjects'][0]['assignment_id']}/unpublish")
    after = client.get("/dashboard/student", headers=headers).json()
    assert [r["total"] for r in after["results"]] == [78, 44]
    assert after["cgpa"] is None


def test_hod_sees_only_their_department(client, admin, sample, as_user):
    departments = {d["code"]: d["id"] for d in admin.get("/departments").json()}
    admin.post(
        "/faculty",
        json={
            "full_name": "Other HOD", "email": "other@college.demo", "password": PASSWORD,
            "role": "hod", "department_id": departments["CE"], "employee_code": "EMP9",
        },
    )
    data = client.get("/dashboard/hod", headers=as_user("other@college.demo")).json()
    assert data["department"]["code"] == "CE"
    assert (data["students"], data["faculty"]) == (0, 1)
    assert (data["classes"], data["low_attendance"], data["attendance"]) == ([], [], None)


@pytest.mark.parametrize("role", ["admin", "hod", "faculty", "student", "receptionist"])
def test_dashboards_work_without_any_data(client, login, role):
    response = client.get(f"/dashboard/{role}", headers=login(role))
    assert response.status_code == 200
    assert response.json()["academic_year"] == current_academic_year()


def test_months_cross_the_new_year(monkeypatch):
    class February(date):
        @classmethod
        def today(cls):
            return cls(2027, 2, 28)

    monkeypatch.setattr(dashboard, "date", February)
    assert [str(m) for m in dashboard.last_months(4)] == [
        "2026-11-01", "2026-12-01", "2027-01-01", "2027-02-01",
    ]


def test_every_department_has_staff(client, admin, db, as_user, monkeypatch):
    monkeypatch.setattr(seed.settings, "demo_password", PASSWORD)
    for _ in range(2):  # the second time changes nothing
        seed.seed_structure(db)
        db.flush()
        seed.seed_department_staff(db)
        db.commit()
    staff = admin.get("/faculty").json()
    assert len(staff) == 2 * len(seed.DEMO_STAFF)
    assert len({(s["department"]["code"], s["user"]["role"]) for s in staff}) == len(staff)
    headers = as_user("hod.civil@educonnect.demo")
    assert client.get("/dashboard/hod", headers=headers).json()["department"]["code"] == "CE"

"""Lists by year of study and semester, and the receptionist's account"""

import pytest

from tests.conftest import PASSWORD


@pytest.fixture
def two_years(admin, college, add_student, add_faculty):
    """BCA with 4 semesters and one student each in semesters 1, 2 and 3"""
    course = admin.get(f"/courses/{college['BCA']}").json()
    data = {key: course[key] for key in ("name", "code")}
    admin.put(
        f"/courses/{college['BCA']}",
        json={**data, "department_id": college["department"], "semester_count": 4},
    )
    for number in (1, 2, 3):
        assert add_student(f"S{number}", semester_number=number).status_code == 201
    add_faculty("HOD1", role="hod")
    return college


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", ["S1", "S2", "S3"]), ("?year=1", ["S1", "S2"]), ("?year=2", ["S3"]),
        ("?semester=2", ["S2"]), ("?year=2&semester=2", []), ("?year=1&search=s1", ["S1"]),
    ],
)
def test_students_by_year_and_semester(admin, two_years, query, expected):
    data = admin.get(f"/students{query}").json()
    assert [s["roll_number"] for s in data["items"]] == expected
    assert data["total"] == len(expected)
    assert data["semesters"] == [1, 2, 3]  # always what can be chosen


def test_wrong_year_or_semester(admin):
    for query in ("year=0", "year=7", "semester=13", "semester=x"):
        assert admin.get(f"/students?{query}").status_code == 422


def test_bonafide_by_year(client, admin, two_years, as_user):
    for roll in ("S1", "S3"):
        client.post("/bonafide", json={"purpose": "Bank"}, headers=as_user(f"{roll}@college.demo"))
    for headers in (None, as_user("hod1@college.demo")):
        data = client.get("/bonafide?year=2", headers=headers).json()
        assert [i["student"]["roll_number"] for i in data["items"]] == ["S3"]
        assert (data["total"], data["semesters"]) == (1, [1, 3])


def test_notes_and_homework_by_semester(client, admin, two_years, add_faculty, add_class, as_user):
    teacher = add_faculty("EMP1").json()["id"]
    class_ = add_class(teacher).json()["id"]
    headers = as_user("emp1@college.demo")
    file = {"file": ("a.pdf", b"%PDF-1.4 test", "application/pdf")}
    client.post(
        "/notes", data={"assignment_id": class_, "title": "Unit 1"}, files=file, headers=headers
    )
    work = {
        "assignment_id": class_, "title": "Work", "instructions": "Do it", "due_on": "2099-01-01",
        "allow_late": False, "max_marks": 10,
    }
    assert client.post("/homework", json=work, headers=headers).status_code == 201
    for path in ("notes", "homework"):
        for query, total in (("year=1", 1), ("semester=1", 1), ("semester=2", 0), ("year=2", 0)):
            data = client.get(f"/{path}?{query}", headers=headers).json()
            assert (data["total"], len(data["items"]), data["semesters"]) == (total, total, [1])


def test_lists_by_department(client, admin, two_years, add_faculty, add_class, as_user):
    """Two departments, each with a class, a note, homework, an application and an exam paper"""
    other = admin.post("/departments", json={"name": "Civil", "code": "CE"}).json()["id"]
    data = {"department_id": other, "name": "Civil", "code": "BCE", "semester_count": 2}
    course = admin.post("/courses", json=data).json()["id"]
    semester = admin.get(f"/courses/{course}").json()["semesters"][0]["id"]
    subject = admin.post(
        "/subjects",
        json={"semester_id": semester, "name": "Concrete", "code": "CE1", "credits": 3},
    ).json()["id"]
    student = {
        "full_name": "Civil Student", "email": "ce1@college.demo", "password": PASSWORD,
        "roll_number": "CE1", "course_id": course, "semester_number": 1, "section": "A",
    }
    admin.post("/students", json=student)
    teacher = add_faculty("EMP1").json()["id"]
    headers = as_user("emp1@college.demo")
    for changes in ({}, {"subject_id": subject}):
        class_ = add_class(teacher, **changes).json()["id"]
        file = {"file": ("a.pdf", b"%PDF-1.4 test", "application/pdf")}
        note = {"assignment_id": class_, "title": "Unit 1"}
        assert client.post("/notes", data=note, files=file, headers=headers).status_code == 201
        work = {
            "assignment_id": class_, "title": "Work", "instructions": "Do it",
            "due_on": "2099-01-01", "allow_late": False, "max_marks": 10,
        }
        assert client.post("/homework", json=work, headers=headers).status_code == 201
    for roll in ("S1", "CE1"):
        client.post("/bonafide", json={"purpose": "Bank"}, headers=as_user(f"{roll}@college.demo"))

    for path in ("notes", "homework", "bonafide"):
        assert admin.get(f"/{path}").json()["total"] == 2
        for query, total in ((f"department_id={other}", 1), ("department_id=999", 0),
                             (f"department_id={other}&year=2", 0)):
            data = admin.get(f"/{path}?{query}").json()
            assert (data["total"], len(data["items"])) == (total, total)
        assert admin.get(f"/{path}?department_id=x").status_code == 422
    # A HOD cannot look into another department this way.
    data = client.get(f"/bonafide?department_id={other}", headers=as_user("hod1@college.demo"))
    assert data.json()["total"] == 0

    exam = admin.post(
        "/exams",
        json={"name": "End Sem", "academic_year": "2098-99", "opens_on": "2099-01-01",
              "closes_on": "2099-01-10"},
    ).json()["id"]
    paper = {"subject_id": subject, "date": "2099-02-02", "starts_at": "10:00", "ends_at": "13:00"}
    assert admin.post(f"/exams/{exam}/papers", json=paper).status_code == 201
    for query, count in (("", 1), (f"?department_id={other}", 1),
                         (f"?department_id={two_years['department']}", 0)):
        assert [e["paper_count"] for e in admin.get(f"/exams{query}").json()] == [count]


def test_dashboards_by_semester(client, admin, two_years, add_faculty, add_class, as_user):
    teacher = add_faculty("EMP1").json()["id"]
    class_ = add_class(teacher).json()["id"]
    admin.post(f"/assignments/{class_}/enroll-section")
    fee = admin.post(
        "/fees",
        json={"course_id": two_years["BCA"], "semester_number": 1, "academic_year": "2026-27",
              "amount": 1000, "due_date": "2099-01-01"},
    ).json()["id"]
    admin.post(f"/fees/{fee}/charge")

    data = admin.get("/dashboard/admin").json()
    assert [(r["semester_number"], r["students"], r["classes"]) for r in data["semesters"]] == [
        (1, 1, 1), (2, 1, 0), (3, 1, 0),
    ]
    assert [float(r["fees_pending"]) for r in data["semesters"]] == [1000, 0, 0]
    assert (float(data["fees_pending"]), data["classes"], data["students"]) == (1000, 1, 3)

    headers = as_user("hod1@college.demo")
    data = client.get("/dashboard/hod", headers=headers).json()
    assert [r["semester_number"] for r in data["semesters"]] == [1, 2, 3]
    assert (data["students"], len(data["classes"])) == (3, 1)
    data = client.get("/dashboard/hod?year=2", headers=headers).json()
    assert [r["semester_number"] for r in data["semesters"]] == [3]
    assert (data["students"], data["classes"]) == (1, [])


def test_reception_dashboard(client, admin, two_years, login, as_user):
    office = login("receptionist")
    student, hod = as_user("s1@college.demo"), as_user("hod1@college.demo")
    request = client.post("/bonafide", json={"purpose": "Bank"}, headers=student).json()["id"]

    def numbers():
        data = client.get("/dashboard/receptionist", headers=office).json()
        return data["waiting"], data["issued_today"], data["issued_this_year"]

    assert numbers() == (0, 0, 0)
    client.post(f"/bonafide/{request}/approve", headers=hod)
    assert numbers() == (1, 0, 0)
    client.post(f"/bonafide/{request}/issue", headers=office)
    assert numbers() == (0, 1, 1)


def test_receptionist_accounts(client, admin, users, as_user, login):
    data = {"full_name": "Front Desk", "email": "Desk@college.demo", "password": PASSWORD}
    created = admin.post("/receptionists", json=data).json()
    assert (created["email"], created["role"]) == ("desk@college.demo", "receptionist")
    assert "password" not in str(created)
    assert admin.post("/receptionists", json=data).status_code == 409
    assert len(admin.get("/receptionists").json()) == 2

    # Only an account of a receptionist can be changed here.
    change = {"full_name": "Desk", "email": "desk@college.demo", "is_active": False}
    for role in ("admin", "student"):
        url = f"/receptionists/{users[role].id}"
        assert admin.put(url, json=change).status_code == 404
        assert admin.delete(url).status_code == 404
    assert client.get("/receptionists", headers=login("receptionist")).status_code == 403

    url = f"/receptionists/{created['id']}"
    assert admin.put(url, json=change).status_code == 200
    assert as_user("desk@college.demo") is None
    assert admin.delete(url).status_code == 204
    assert as_user("desk@college.demo") is None


def test_receptionist_sees_only_office_work(client, admin, login):
    office = login("receptionist")
    for path in ("students", "faculty", "fees", "assignments", "exams", "timetable/my"):
        assert client.get(f"/{path}", headers=office).status_code == 403
    for path in ("notices", "calendar", "auth/profile"):
        assert client.get(f"/{path}", headers=office).status_code == 200
    assert client.get("/notes", headers=office).json()["total"] == 0
    assert client.get("/homework", headers=office).json()["total"] == 0

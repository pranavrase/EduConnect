import pytest
from sqlalchemy import select

from app.models import User
from scripts.seed import seed_people, seed_structure
from tests.conftest import PASSWORD


def edit_data(person, **changes):
    """Turn a student from the API back into the data for an update."""
    return {
        "full_name": person["user"]["full_name"], "email": person["user"]["email"],
        "is_active": True, "roll_number": person["roll_number"],
        "course_id": person["course"]["id"], "semester_number": person["semester_number"],
        "section": person["section"], **changes,
    }


ADMIN_ONLY = [
    ("GET", "/faculty"), ("POST", "/faculty"), ("PUT", "/faculty/1"), ("DELETE", "/faculty/1"),
    ("GET", "/students"), ("POST", "/students"), ("PUT", "/students/1"), ("DELETE", "/students/1"),
    ("GET", "/assignments"), ("POST", "/assignments"), ("PUT", "/assignments/1"),
    ("DELETE", "/assignments/1"), ("POST", "/assignments/1/enroll-section"),
    ("POST", "/assignments/1/enrollments"), ("DELETE", "/enrollments/1"),
]


@pytest.mark.parametrize("role", ["hod", "faculty", "student"])
def test_only_admin_manages_people_and_classes(client, login, role):
    headers = login(role)
    for method, path in ADMIN_ONLY:
        assert client.request(method, path, headers=headers).status_code == 403
        assert client.request(method, path).status_code == 401


def test_my_pages_are_limited_by_role(client, login):
    allowed = {"/my/classes": {"faculty", "hod"}, "/my/subjects": {"student"}}
    for path, roles in allowed.items():
        assert client.get(path).status_code == 401
        for role in ("admin", "hod", "faculty", "student"):
            expected = 200 if role in roles else 403
            assert client.get(path, headers=login(role)).status_code == expected


# --- People ---


def test_new_accounts_can_log_in_with_the_right_role(client, add_faculty, add_student, as_user):
    assert add_faculty().status_code == 201
    assert add_faculty("EMP2", role="hod").status_code == 201
    created = add_student()
    assert created.status_code == 201
    assert "password" not in created.text
    assert created.json()["section"] == "A"
    for email, role in [("emp1", "faculty"), ("emp2", "hod"), ("bca1", "student")]:
        headers = as_user(f"{email}@college.demo")
        assert client.get("/auth/me", headers=headers).json()["role"] == role


def test_faculty_form_cannot_create_an_admin(add_faculty):
    assert add_faculty(role="admin").status_code == 422
    assert add_faculty(role="student").status_code == 422


def test_duplicate_email_or_number_creates_nothing(admin, db, add_student, add_faculty):
    add_student()
    before = len(db.scalars(select(User)).all())
    assert add_student("bca1", email="other@college.demo").status_code == 409
    assert add_student("BCA2", email="BCA1@college.demo").status_code == 409
    assert add_faculty("EMP1", email="bca1@college.demo").status_code == 409
    assert len(db.scalars(select(User)).all()) == before


def test_edit_student_and_reset_password(admin, add_student, as_user):
    student = add_student().json()
    url = f"/students/{student['id']}"
    edited = admin.put(url, json=edit_data(student, full_name="New Name", semester_number=2))
    assert (edited.json()["user"]["full_name"], edited.json()["semester_number"]) == ("New Name", 2)
    assert as_user("bca1@college.demo")  # password was not changed

    admin.put(url, json=edit_data(student, password="second-password"))
    assert as_user("bca1@college.demo") is None
    assert as_user("bca1@college.demo", "second-password")

    admin.put(url, json=edit_data(student, is_active=False))
    assert as_user("bca1@college.demo", "second-password") is None


def test_deleting_a_person_deletes_the_login(admin, db, add_student, add_faculty):
    student, faculty = add_student().json(), add_faculty().json()
    assert admin.delete(f"/students/{student['id']}").status_code == 204
    assert admin.delete(f"/faculty/{faculty['id']}").status_code == 204
    emails = db.scalars(select(User.email)).all()
    assert not {"bca1@college.demo", "emp1@college.demo"} & set(emails)


@pytest.mark.parametrize(
    "changes",
    [{"email": "not-an-email"}, {"password": "short"}, {"section": "A-1"}, {"semester_number": 0}],
)
def test_invalid_student_is_rejected(add_student, changes):
    assert add_student(**changes).status_code == 422


def test_student_needs_an_existing_semester(add_student):
    assert add_student(semester_number=3).status_code == 404


def test_student_search_filter_and_pages(admin, college, add_student):
    for number in range(1, 28):
        add_student(f"BCA{number:03}")
    add_student("BBA001", course_id=college["BBA"], full_name="Asha 100%")

    def find(**params):
        return admin.get("/students", params=params).json()

    first, second = find(course_id=college["BCA"]), find(course_id=college["BCA"], page=2)
    assert (first["total"], len(first["items"]), len(second["items"])) == (27, 25, 2)
    assert find(search="asha")["total"] == 1
    assert find(search="bca00")["total"] == 9
    assert find(search="%")["total"] == 1  # not treated as a wildcard
    assert admin.get("/students", params={"search": "a\x00"}).status_code == 422


# --- Classes and enrollments ---


def test_class_is_unique_per_section_and_year(admin, add_faculty, add_class):
    first, second = add_faculty().json()["id"], add_faculty("EMP2").json()["id"]
    created = add_class(first)
    assert created.status_code == 201
    assert created.json()["student_count"] == 0
    assert add_class(second).status_code == 409
    assert add_class(second, section="B").status_code == 201
    assert add_class(second, academic_year="2027-28").status_code == 201
    assert len(admin.get("/assignments").json()) == 3


@pytest.mark.parametrize("year", ["2026", "2026-28", "2026-2027", "abcd-ef"])
def test_invalid_academic_year_is_rejected(add_faculty, add_class, year):
    assert add_class(add_faculty().json()["id"], academic_year=year).status_code == 422


def test_enroll_section_picks_the_right_students_once(admin, add_faculty, add_student, add_class):
    add_student("BCA1")
    add_student("BCA2")
    add_student("BCA3", section="B")
    add_student("BCA4", semester_number=2)
    disabled = add_student("BCA5").json()
    admin.put(f"/students/{disabled['id']}", json=edit_data(disabled, is_active=False))

    url = f"/assignments/{add_class(add_faculty().json()['id']).json()['id']}"
    assert admin.post(f"{url}/enroll-section").json() == {"added": 2}
    assert admin.post(f"{url}/enroll-section").json() == {"added": 0}
    detail = admin.get(url).json()
    assert [s["roll_number"] for s in detail["students"]] == ["BCA1", "BCA2"]
    assert detail["student_count"] == 2


def test_enroll_one_student(admin, college, add_faculty, add_student, add_class):
    teacher = add_faculty().json()["id"]
    section_a = f"/assignments/{add_class(teacher).json()['id']}"
    section_b = f"/assignments/{add_class(teacher, section='B').json()['id']}"
    add_student("BCA1", semester_number=2)  # repeating a semester 1 subject
    add_student("BBA1", course_id=college["BBA"])

    def enroll(url, roll):
        return admin.post(f"{url}/enrollments", json={"roll_number": roll}).status_code

    assert enroll(section_a, "bca1") == 201
    assert enroll(section_a, "BCA1") == 409
    assert enroll(section_b, "BCA1") == 409  # same subject, other section
    assert enroll(section_a, "BBA1") == 409
    assert enroll(section_a, "NOBODY") == 404

    enrollment = admin.get(section_a).json()["students"][0]["enrollment_id"]
    assert admin.delete(f"/enrollments/{enrollment}").status_code == 204
    assert enroll(section_b, "BCA1") == 201


def test_faculty_open_only_their_own_classes(client, admin, add_faculty, add_student, add_class, as_user):
    add_student()
    own = add_class(add_faculty().json()["id"]).json()["id"]
    other = add_class(add_faculty("EMP2", role="hod").json()["id"], section="B").json()["id"]
    admin.post(f"/assignments/{own}/enroll-section")
    teacher, hod, student = (as_user(f"{n}@college.demo") for n in ("emp1", "emp2", "bca1"))

    assert [c["id"] for c in client.get("/my/classes", headers=teacher).json()] == [own]
    assert [c["id"] for c in client.get("/my/classes", headers=hod).json()] == [other]
    assert [c["id"] for c in client.get("/my/subjects", headers=student).json()] == [own]

    assert client.get(f"/assignments/{own}", headers=teacher).status_code == 200
    hidden = client.get(f"/assignments/{other}", headers=teacher)
    missing = client.get("/assignments/999999", headers=teacher)
    assert hidden.status_code == missing.status_code == 404
    assert hidden.json() == missing.json()
    # Enrolled, but the list of classmates' emails is not for students.
    assert client.get(f"/assignments/{own}", headers=student).status_code == 404


def test_changing_teacher_moves_access_and_keeps_students(
    client, admin, add_faculty, add_student, add_class, as_user
):
    add_student()
    first, second = add_faculty().json()["id"], add_faculty("EMP2").json()["id"]
    url = f"/assignments/{add_class(first).json()['id']}"
    admin.post(f"{url}/enroll-section")
    changed = admin.put(url, json={"faculty_id": second}).json()
    assert (changed["teacher"]["id"], changed["student_count"]) == (second, 1)
    assert client.get(url, headers=as_user("emp1@college.demo")).status_code == 404
    assert client.get(url, headers=as_user("emp2@college.demo")).status_code == 200


def test_records_in_use_cannot_be_deleted(admin, college, add_faculty, add_student, add_class):
    student, faculty = add_student().json()["id"], add_faculty().json()["id"]
    assignment = add_class(faculty).json()["id"]
    admin.post(f"/assignments/{assignment}/enroll-section")
    paths = [
        f"/students/{student}", f"/faculty/{faculty}", f"/subjects/{college['subject']}",
        f"/courses/{college['BCA']}", f"/departments/{college['department']}",
    ]
    for path in paths:
        assert admin.delete(path).status_code == 409

    # Deleting the class removes its enrollments and frees the people.
    assert admin.delete(f"/assignments/{assignment}").status_code == 204
    for path in paths[:3]:
        assert admin.delete(path).status_code == 204


def test_sample_people_are_saved_once(admin, db, monkeypatch):
    from scripts import seed

    seed_structure(db)
    accounts = [
        User(email=email, full_name=name, role=role, hashed_password="x")
        for email, name, role in seed.DEMO_USERS
    ]
    db.add_all(accounts)
    db.flush()
    monkeypatch.setattr(seed.settings, "demo_password", PASSWORD)
    seed_people(db)
    db.flush()
    seed_people(db)
    db.commit()
    classes = admin.get("/assignments").json()
    assert [c["student_count"] for c in classes] == [6, 6, 6]
    assert {c["teacher"]["full_name"] for c in classes} == {"Demo HOD", "Demo Faculty"}

    seed.seed_attendance(db)
    db.flush()
    seed.seed_attendance(db)
    db.commit()
    reports = [admin.get(f"/assignments/{c['id']}/attendance").json() for c in classes]
    assert [len(report["sessions"]) for report in reports] == [20, 20, 20]
    low = [s["roll_number"] for r in reports for s in r["students"] if s["stats"]["is_low"]]
    assert low == ["BCA001"]

    seed.seed_marks(db)
    db.flush()
    seed.seed_marks(db)
    db.commit()
    by_roll = {s["roll_number"]: s["id"] for s in admin.get("/students").json()["items"]}
    demo = admin.get(f"/students/{by_roll['BCA001']}/results").json()
    totals = [s["result"]["total"] for s in demo["semesters"][0]["subjects"]]
    assert totals == [55.5, 78, 44]
    # (3 x 6.75 + 3 x 8.25 + 1 x 8.25) / 7
    assert demo["cgpa"] == 7.61

    seed.seed_fees(db)
    db.flush()
    seed.seed_fees(db)
    db.commit()
    fee = admin.get("/fees").json()[0]
    # 6 x 45,000 = 270,000, less a concession of 5,000
    assert (fee["collected"], fee["pending"]) == ("165000.00", "100000.00")


def test_mobile_number_is_unique_for_everyone(admin, client, college, add_student, add_faculty, as_user):
    student = add_student(mobile=" 9876543210 ")
    assert student.json()["user"]["mobile"] == "9876543210"
    assert add_faculty(mobile="9876543210").status_code == 409
    reception = {"full_name": "Front Desk", "email": "desk@x.demo", "password": PASSWORD}
    assert admin.post("/receptionists", json={**reception, "mobile": "9876543210"}).status_code == 409
    assert admin.post("/receptionists", json={**reception, "mobile": "12345"}).status_code == 422
    # Any number of accounts can be without one.
    assert admin.post("/receptionists", json={**reception, "mobile": ""}).status_code == 201
    teacher = add_faculty()
    assert teacher.json()["user"]["mobile"] is None

    data = {
        "full_name": "Teacher EMP1", "email": "emp1@college.demo", "role": "faculty",
        "department_id": college["department"], "employee_code": "EMP1", "is_active": True,
    }
    url = f"/faculty/{teacher.json()['id']}"
    assert admin.put(url, json={**data, "mobile": "9876543210"}).status_code == 409
    assert admin.put(url, json={**data, "mobile": "9000000001"}).status_code == 200
    profile = client.get("/auth/profile", headers=as_user("emp1")).json()
    assert profile["mobile"] == "9000000001"


def test_only_the_admin_and_the_person_see_the_mobile_number(client, add_student, add_faculty, as_user):
    add_student(mobile="9876543210")
    add_faculty(role="hod")
    student, hod = as_user("bca1"), as_user("emp1")
    assert client.post("/bonafide", json={"purpose": "Bank"}, headers=student).status_code == 201
    applications = client.get("/bonafide", headers=hod)
    assert applications.json()["total"] == 1
    assert "9876543210" not in applications.text

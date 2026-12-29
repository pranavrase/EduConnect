import pytest

from app.grading import SCHEMES, Scheme
from app.models import Course
from scripts.cse_scheme import add_cse_subjects
from scripts.seed import seed_structure


@pytest.fixture
def department(admin):
    return admin.post("/departments", json={"name": "Computer Science", "code": "cse"}).json()


@pytest.fixture
def course(admin, department):
    data = {
        "department_id": department["id"],
        "name": "Computer Applications",
        "code": "BCA",
        "semester_count": 6,
    }
    return admin.post("/courses", json=data).json()


@pytest.fixture
def semesters(admin, course):
    return admin.get(f"/courses/{course['id']}").json()["semesters"]


def subject_data(semester, **changes):
    return {
        "semester_id": semester["id"],
        "name": "Programming in C",
        "code": "BCA101",
        "credits": 1.5,
        **changes,
    }


def course_data(course, **changes):
    return {
        "department_id": course["department"]["id"],
        "name": course["name"],
        "code": course["code"],
        "semester_count": course["semester_count"],
        **changes,
    }


ENDPOINTS = [
    ("GET", "/departments"), ("POST", "/departments"),
    ("PUT", "/departments/1"), ("DELETE", "/departments/1"),
    ("GET", "/courses"), ("POST", "/courses"), ("GET", "/courses/1"),
    ("PUT", "/courses/1"), ("DELETE", "/courses/1"),
    ("GET", "/subjects"), ("POST", "/subjects"), ("PUT", "/subjects/1"), ("DELETE", "/subjects/1"),
]


@pytest.mark.parametrize("role", ["hod", "faculty", "student"])
def test_only_admin_has_access(client, login, role):
    headers = login(role)
    for method, path in ENDPOINTS:
        assert client.request(method, path, headers=headers).status_code == 403
        assert client.request(method, path).status_code == 401


def test_department_create_edit_delete(admin, department):
    assert department["code"] == "CSE"
    url = f"/departments/{department['id']}"
    response = admin.put(url, json={"name": "  Computing ", "code": "cs"})
    assert response.json() == {"id": department["id"], "name": "Computing", "code": "CS"}
    assert admin.delete(url).status_code == 204
    assert admin.get("/departments").json() == []
    assert admin.delete(url).status_code == 404


def test_duplicate_department_is_rejected(admin, department):
    for data in (
        {"name": "Other", "code": "Cse"},
        {"name": "Computer Science", "code": "OTHER"},
    ):
        response = admin.post("/departments", json=data)
        assert response.status_code == 409
        assert "already exists" in response.json()["detail"]


def test_department_with_courses_cannot_be_deleted(admin, department, course):
    response = admin.delete(f"/departments/{department['id']}")
    assert response.status_code == 409
    assert "has courses" in response.json()["detail"]
    assert len(admin.get("/courses").json()) == 1


def test_course_creates_its_semesters(course, semesters):
    assert course["semester_count"] == 6
    assert [s["number"] for s in semesters] == [1, 2, 3, 4, 5, 6]


def test_course_list_can_be_filtered(admin, department, course):
    other = admin.post("/departments", json={"name": "Commerce", "code": "COM"}).json()
    assert len(admin.get(f"/courses?department_id={department['id']}").json()) == 1
    assert admin.get(f"/courses?department_id={other['id']}").json() == []


def test_duplicate_course_and_unknown_department_are_rejected(admin, course):
    assert admin.post("/courses", json=course_data(course)).status_code == 409
    data = course_data(course, code="NEW", department_id=999_999)
    assert admin.post("/courses", json=data).status_code == 404


def test_changing_semester_count_keeps_existing_semesters(admin, course, semesters):
    url = f"/courses/{course['id']}"
    admin.post("/subjects", json=subject_data(semesters[1]))

    assert admin.put(url, json=course_data(course, semester_count=8)).status_code == 200
    assert admin.put(url, json=course_data(course, semester_count=2)).status_code == 200
    after = admin.get(url).json()["semesters"]
    assert [s["id"] for s in after] == [semesters[0]["id"], semesters[1]["id"]]
    assert len(after[1]["subjects"]) == 1

    # Semester 2 has a subject, so it cannot be removed.
    response = admin.put(url, json=course_data(course, semester_count=1))
    assert response.status_code == 409
    assert len(admin.get(url).json()["semesters"]) == 2


def test_course_with_subjects_cannot_be_deleted(admin, course, semesters):
    url = f"/courses/{course['id']}"
    subject = admin.post("/subjects", json=subject_data(semesters[0])).json()
    assert admin.delete(url).status_code == 409
    assert admin.delete(f"/subjects/{subject['id']}").status_code == 204
    assert admin.delete(url).status_code == 204
    assert admin.get(url).status_code == 404


def test_subject_create_and_edit(admin, course, semesters):
    subject = admin.post("/subjects", json=subject_data(semesters[0])).json()
    assert subject["credits"] == 1.5
    response = admin.put(
        f"/subjects/{subject['id']}", json=subject_data(semesters[2], name="Advanced C", credits=4)
    )
    assert response.status_code == 200
    third = admin.get(f"/courses/{course['id']}").json()["semesters"][2]
    assert [(s["name"], s["credits"]) for s in third["subjects"]] == [("Advanced C", 4)]


def test_subject_code_is_unique_within_a_semester(admin, semesters):
    assert admin.post("/subjects", json=subject_data(semesters[0])).status_code == 201
    assert admin.post("/subjects", json=subject_data(semesters[0], code="bca101")).status_code == 409
    assert admin.post("/subjects", json=subject_data(semesters[1])).status_code == 201


@pytest.mark.parametrize(
    "changes",
    [
        {"name": "   "}, {"name": "bad\x00name"}, {"code": "A/B"}, {"code": "X" * 21},
        {"credits": -1}, {"credits": 20.5}, {"credits": 1.3}, {"semester_id": 2**31},
    ],
)
def test_invalid_subject_is_rejected(admin, semesters, changes):
    assert admin.post("/subjects", json=subject_data(semesters[0], **changes)).status_code == 422


@pytest.mark.parametrize("count", [0, 13])
def test_invalid_semester_count_is_rejected(admin, course, count):
    data = course_data(course, code="NEW", semester_count=count)
    assert admin.post("/courses", json=data).status_code == 422


def test_out_of_range_id_in_url_is_rejected(admin):
    assert admin.get(f"/courses/{2**31}").status_code == 422


def test_sample_data_is_saved_once(admin, db):
    seed_structure(db)
    seed_structure(db)
    db.commit()
    courses = admin.get("/courses").json()
    assert {c["code"]: c["semester_count"] for c in courses} == {
        "BTECH-CSE": 8, "BTECH-AIML": 8, "BTECH-AIDS": 8, "BTECH-ENTC": 8,
        "BTECH-EE": 8, "BTECH-ME": 8, "BTECH-CE": 8,
    }
    with_subjects = {
        c["code"]
        for c in courses
        if admin.get(f"/courses/{c['id']}").json()["semesters"][0]["subjects"]
    }
    assert with_subjects == {"BTECH-CSE"}


def test_sample_cse_scheme(admin, db):
    seed_structure(db)
    db.commit()
    cse = next(c for c in admin.get("/courses").json() if c["code"] == "BTECH-CSE")
    semesters = admin.get(f"/courses/{cse['id']}").json()["semesters"]
    credits, marks = [], []
    for semester in semesters:
        # A student takes every subject, but only one minor.
        minors = {s["minor"]: s for s in semester["subjects"] if s["minor"]}
        taken = [s for s in semester["subjects"] if not s["minor"]] + list(minors.values())[:1]
        assert len(minors) == (6 if semester["number"] in (3, 4, 5, 6) else 0)
        credits.append(sum(s["credits"] for s in taken))
        marks.append(sum(SCHEMES[Scheme(s["scheme"])].maximum for s in taken))
    # The totals that are printed in the scheme. Semester 2 has 700 marks there,
    # without the 100 of the subject that has no credits.
    assert credits == [21, 23, 20, 20, 20, 20, 22, 18]
    assert marks == [700, 800, 700, 700, 700, 750, 850, 450]
    course = db.get(Course, cse["id"])
    assert add_cse_subjects(db, course) == 0


def test_minor_of_a_subject(admin, semesters):
    subject = admin.post("/subjects", json=subject_data(semesters[0], minor=" Robotics ")).json()
    assert subject["minor"] == "Robotics"
    path = f"/subjects/{subject['id']}"
    assert admin.put(path, json=subject_data(semesters[0])).json()["minor"] is None
    assert admin.put(path, json=subject_data(semesters[0], minor="")).status_code == 422

import pytest

from app import pdf
from app.academic import current_academic_year
from app.routers import notes

YEAR = current_academic_year()
PDF = b"%PDF-1.4 a small test file"


@pytest.fixture
def people(admin, add_faculty, add_student, add_class, as_user):
    """A class with one enrolled student, plus people who are not in it."""
    other = admin.post("/departments", json={"name": "Management", "code": "MGMT"}).json()["id"]
    teacher = add_faculty("EMP1").json()["id"]
    add_faculty("EMP2")
    add_faculty("HOD1", role="hod")
    add_faculty("HOD2", role="hod", department_id=other)
    add_student("IN1")
    class_id = add_class(teacher, academic_year=YEAR).json()["id"]
    admin.post(f"/assignments/{class_id}/enroll-section")
    add_student("OUT1", section="B")
    return {
        "class": class_id,
        "teacher": teacher,
        "headers": {
            code: as_user(f"{code}@college.demo")
            for code in ("EMP1", "EMP2", "HOD1", "HOD2", "IN1", "OUT1")
        },
    }


@pytest.fixture
def upload(client, people):
    def _upload(code="EMP1", content=PDF, title="Unit 1", class_id=None, name="unit1.pdf"):
        return client.post(
            "/notes",
            data={"assignment_id": class_id or people["class"], "title": title},
            files={"file": (name, content, "application/pdf")},
            headers=people["headers"][code],
        )

    return _upload


def test_upload_and_download(client, people, upload):
    note = upload(title="  Unit 1 ")
    assert note.status_code == 201
    assert (note.json()["title"], note.json()["size"]) == ("Unit 1", len(PDF))
    assert note.json()["assignment"]["subject"]["name"] == "C Language"
    file = client.get(f"/notes/{note.json()['id']}/file", headers=people["headers"]["IN1"])
    assert file.content == PDF
    assert file.headers["content-type"] == "application/pdf"
    assert file.headers["content-disposition"].startswith("attachment")
    assert file.headers["x-content-type-options"] == "nosniff"


def test_only_people_of_the_class_can_read(client, admin, people, upload):
    note = upload().json()["id"]
    admin_headers = {"Authorization": admin.headers["Authorization"]}
    everyone = {**people["headers"], "admin": admin_headers}
    readers = {"EMP1", "HOD1", "IN1", "admin"}
    for code, headers in everyone.items():
        expected = 1 if code in readers else 0
        assert client.get("/notes", headers=headers).json()["total"] == expected, code
        assert len(client.get("/notes/classes", headers=headers).json()) == expected, code
        file = client.get(f"/notes/{note}/file", headers=headers)
        assert file.status_code == (200 if code in readers else 404), code


def test_only_the_teacher_uploads(people, upload):
    assert upload("IN1").status_code == 403
    for code in ("EMP2", "HOD1", "HOD2"):
        assert upload(code).status_code == 404
    assert upload(class_id=999_999).status_code == 404


def test_admin_does_not_upload(admin, people):
    response = admin.post(
        "/notes",
        data={"assignment_id": people["class"], "title": "Unit 1"},
        files={"file": ("a.pdf", PDF)},
    )
    assert response.status_code == 403


def test_teacher_and_admin_delete(client, admin, people, upload):
    first, second = upload().json()["id"], upload().json()["id"]
    headers = people["headers"]
    for code, expected in (("IN1", 403), ("HOD1", 403), ("EMP2", 404), ("OUT1", 404)):
        assert client.delete(f"/notes/{first}", headers=headers[code]).status_code == expected
    assert client.delete(f"/notes/{first}", headers=headers["EMP1"]).status_code == 204
    assert admin.delete(f"/notes/{second}").status_code == 204
    assert admin.get("/notes").json()["total"] == 0

    upload()
    flags = {
        code: client.get("/notes", headers=headers[code]).json()["items"][0]["can_delete"]
        for code in ("EMP1", "HOD1", "IN1")
    }
    assert flags == {"EMP1": True, "HOD1": False, "IN1": False}


def test_wrong_files_are_refused(client, people, upload, monkeypatch):
    assert upload(content=b"<html>not a pdf</html>").status_code == 415
    assert upload(content=b"").status_code == 415
    monkeypatch.setattr(pdf, "MAX_SIZE", len(PDF))
    assert upload().status_code == 201
    assert upload(content=PDF + b"x").status_code == 413


def test_title_is_required(people, upload):
    assert upload(title="   ").status_code == 422
    assert upload(title="x" * 121).status_code == 422


def test_old_classes_keep_notes_but_take_no_new_ones(client, admin, people, add_class, upload):
    old = add_class(people["teacher"], academic_year="2020-21").json()["id"]
    assert upload(class_id=old).status_code == 404
    classes = client.get("/notes/classes", headers=people["headers"]["EMP1"]).json()
    assert [(c["id"], c["can_upload"]) for c in classes] == [(people["class"], True)]


def test_filter_and_pages(client, people, upload, monkeypatch):
    monkeypatch.setattr(notes, "PAGE_SIZE", 2)
    for number in range(3):
        upload(title=f"Unit {number}")
    headers = people["headers"]["IN1"]
    pages = [client.get(f"/notes?page={page}", headers=headers).json() for page in (1, 2)]
    assert [[n["title"] for n in page["items"]] for page in pages] == [
        ["Unit 2", "Unit 1"], ["Unit 0"],
    ]
    url = "/notes?assignment_id="
    assert client.get(f"{url}{people['class']}", headers=headers).json()["total"] == 3
    assert client.get(f"{url}999999", headers=headers).json()["total"] == 0


def test_a_class_with_notes_is_not_deleted(admin, people, upload):
    upload()
    student = admin.get(f"/assignments/{people['class']}").json()["students"][0]
    admin.delete(f"/enrollments/{student['enrollment_id']}")
    assert admin.delete(f"/assignments/{people['class']}").status_code == 409


def test_login_is_required(client):
    for path in ("notes", "notes/classes", "notes/1/file"):
        assert client.get(f"/{path}").status_code == 401

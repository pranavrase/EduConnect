from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import update

from app import pdf
from app.academic import current_academic_year
from app.models import Homework, Submission
from app.routers import homework as homework_router

YEAR = current_academic_year()
PDF = b"%PDF-1.4 my work"
TODAY = date.today()


def day(offset):
    return str(TODAY + timedelta(days=offset))


@pytest.fixture
def people(admin, add_faculty, add_student, add_class, as_user):
    other = admin.post("/departments", json={"name": "Management", "code": "MGMT"}).json()["id"]
    teacher = add_faculty("EMP1").json()["id"]
    add_faculty("EMP2")
    add_faculty("HOD1", role="hod")
    add_faculty("HOD2", role="hod", department_id=other)
    for roll in ("S1", "S2"):
        add_student(roll)
    class_id = add_class(teacher, academic_year=YEAR).json()["id"]
    admin.post(f"/assignments/{class_id}/enroll-section")
    add_student("OUT1", section="B")
    codes = ("EMP1", "EMP2", "HOD1", "HOD2", "S1", "S2", "OUT1")
    headers = {code: as_user(f"{code}@college.demo") for code in codes}
    headers["admin"] = {"Authorization": admin.headers["Authorization"]}
    return {"class": class_id, "teacher": teacher, "headers": headers}


@pytest.fixture
def create(client, people):
    def _create(code="EMP1", **changes):
        data = {
            "assignment_id": people["class"], "title": "Loops", "instructions": "Do 1 to 5",
            "due_on": day(3), "allow_late": False, "max_marks": 10, **changes,
        }
        return client.post("/homework", json=data, headers=people["headers"][code])

    return _create


@pytest.fixture
def submit(client, people):
    def _submit(homework_id, code="S1", content=PDF):
        return client.put(
            f"/homework/{homework_id}/submission",
            files={"file": ("work.pdf", content, "application/pdf")},
            headers=people["headers"][code],
        )

    return _submit


@pytest.fixture
def mark(client, people):
    def _mark(submission, score=8, code="EMP1", **changes):
        data = {"score": score, "submitted_at": submission["submitted_at"], **changes}
        return client.put(
            f"/submissions/{submission['id']}/marks", json=data, headers=people["headers"][code]
        )

    return _mark


@pytest.fixture
def overdue(db):
    """Move the due date to yesterday."""

    def _overdue(homework_id):
        db.execute(update(Homework).where(Homework.id == homework_id)
                   .values(due_on=TODAY - timedelta(days=1)))
        db.commit()

    return _overdue


def test_set_submit_and_mark(client, people, create, submit, mark):
    homework = create()
    assert homework.status_code == 201
    item = homework.json()
    assert (item["submitted"], item["to_mark"], item["can_change"]) == (0, 0, True)

    mine = submit(item["id"]).json()
    assert mine["submission"]["is_late"] is False
    assert (mine["submission"]["score"], mine["can_submit"]) == (None, True)

    teacher, student = people["headers"]["EMP1"], people["headers"]["S1"]
    detail = client.get(f"/homework/{item['id']}", headers=teacher).json()
    assert (detail["homework"]["submitted"], detail["homework"]["to_mark"]) == (1, 1)
    assert [(s["roll_number"], s["submission"] is not None) for s in detail["students"]] == [
        ("S1", True), ("S2", False),
    ]
    file = client.get(f"/submissions/{mine['submission']['id']}/file", headers=teacher)
    assert file.content == PDF

    marked = mark(mine["submission"], 8.5, feedback=" Good work ").json()
    assert (marked["score"], marked["feedback"]) == (8.5, "Good work")
    mine = client.get("/homework", headers=student).json()["items"][0]
    assert (mine["submission"]["score"], mine["submission"]["feedback"]) == (8.5, "Good work")
    assert mine["can_submit"] is False
    assert (mine["submitted"], mine["to_mark"]) == (None, None)
    assert client.get("/homework", headers=teacher).json()["items"][0]["to_mark"] == 0


def test_only_the_teacher_sets_work_and_only_this_year(admin, people, create, add_class):
    for code, expected in (("EMP2", 404), ("HOD1", 404), ("admin", 403), ("S1", 403)):
        assert create(code).status_code == expected, code
    old = add_class(people["teacher"], academic_year="2020-21").json()["id"]
    assert create(assignment_id=old).status_code == 404


@pytest.mark.parametrize(
    "changes",
    [{"title": " "}, {"instructions": ""}, {"max_marks": 0}, {"max_marks": 101},
     {"due_on": "2026-02-30"}],
)
def test_impossible_homework_is_refused(create, changes):
    assert create(**changes).status_code == 422


def test_due_date_in_the_past(create):
    assert create(due_on=day(-1)).status_code == 409
    assert create(due_on=day(0)).status_code == 201


def test_who_sees_homework(client, people, create):
    homework = create().json()["id"]
    readers = {"EMP1", "HOD1", "admin", "S1", "S2"}
    for code, headers in people["headers"].items():
        listed = client.get("/homework", headers=headers).json()["total"]
        assert listed == (1 if code in readers else 0), code
        expected = 403 if code in ("S1", "S2", "OUT1") else 200 if code in readers else 404
        detail = client.get(f"/homework/{homework}", headers=headers)
        assert detail.status_code == expected, code


def test_students_see_only_their_own_submission(client, people, create, submit):
    homework = create().json()["id"]
    submission = submit(homework).json()["submission"]["id"]
    headers = people["headers"]
    other = client.get("/homework", headers=headers["S2"]).json()["items"][0]
    assert other["submission"] is None
    for code, headers in headers.items():
        expected = 200 if code in ("S1", "EMP1", "HOD1", "admin") else 404
        file = client.get(f"/submissions/{submission}/file", headers=headers)
        assert file.status_code == expected, code


def test_only_students_of_the_class_submit(create, submit):
    homework = create().json()["id"]
    assert submit(homework, "OUT1").status_code == 404
    assert submit(homework, "EMP1").status_code == 403
    assert submit(999_999).status_code == 404


def test_wrong_files_are_refused(create, submit, monkeypatch):
    homework = create().json()["id"]
    assert submit(homework, content=b"PK word file").status_code == 415
    monkeypatch.setattr(pdf, "MAX_SIZE", len(PDF))
    assert submit(homework, content=PDF + b"x").status_code == 413
    assert submit(homework).status_code == 200


def test_replace_until_marked(client, people, create, submit, mark):
    homework = create().json()["id"]
    first = submit(homework).json()["submission"]
    second = submit(homework, content=PDF + b" v2").json()["submission"]
    assert second["id"] == first["id"]
    file = client.get(f"/submissions/{first['id']}/file", headers=people["headers"]["S1"])
    assert file.content == PDF + b" v2"

    # The teacher looked at the first file, so these marks are refused.
    assert mark(first).status_code == 409
    assert mark(second).status_code == 200
    assert submit(homework).status_code == 409
    cleared = mark(second, None, feedback="Ignored").json()
    assert (cleared["score"], cleared["feedback"]) == (None, None)
    assert submit(homework).status_code == 200


def test_after_the_due_date(create, submit, overdue):
    homework = create().json()["id"]
    submit(homework, "S2")
    overdue(homework)
    for code in ("S1", "S2"):
        response = submit(homework, code)
        assert response.status_code == 409
        assert response.json()["detail"] == "The due date has passed"


def test_late_work_is_accepted_once(create, submit, overdue):
    homework = create(allow_late=True).json()["id"]
    submit(homework, "S2")
    overdue(homework)
    late = submit(homework).json()
    assert (late["submission"]["is_late"], late["can_submit"]) == (True, False)
    assert submit(homework).status_code == 409
    assert submit(homework, "S2").status_code == 409  # was on time, and stays so


def test_extending_the_due_date_clears_late(client, people, create, submit, db):
    homework = create().json()
    submission = submit(homework["id"]).json()["submission"]
    db.execute(update(Submission).where(Submission.id == submission["id"])
               .values(submitted_at=datetime.now(timezone.utc) + timedelta(days=5)))
    db.commit()
    headers = people["headers"]

    def is_late():
        return client.get("/homework", headers=headers["S1"]).json()["items"][0]["submission"][
            "is_late"
        ]

    assert is_late() is True
    change = {**homework, "due_on": day(9)}
    url = f"/homework/{homework['id']}"
    assert client.put(url, json=change, headers=headers["EMP1"]).status_code == 200
    assert is_late() is False


def test_marks_stay_within_the_maximum(client, people, create, submit, mark):
    homework = create().json()
    submission = submit(homework["id"]).json()["submission"]
    assert mark(submission, 10.5).status_code == 409
    for score in (-1, 101, 7.25):
        assert mark(submission, score).status_code == 422
    assert mark(submission, 10).status_code == 200
    url, headers = f"/homework/{homework['id']}", people["headers"]["EMP1"]
    response = client.put(url, json={**homework, "max_marks": 9}, headers=headers)
    assert response.json()["detail"] == "A student already has 10 marks"
    assert client.put(url, json={**homework, "max_marks": 20}, headers=headers).status_code == 200


def test_only_the_teacher_changes_and_marks(client, people, create, submit, mark):
    homework = create().json()
    submission = submit(homework["id"]).json()["submission"]
    url = f"/homework/{homework['id']}"
    for code, expected in (
        ("EMP2", 404), ("HOD1", 403), ("HOD2", 404), ("admin", 403), ("S1", 403),
    ):
        headers = people["headers"][code]
        assert client.put(url, json=homework, headers=headers).status_code == expected, code
        assert client.delete(url, headers=headers).status_code == expected, code
        assert mark(submission, code=code).status_code == expected, code


def test_submitted_work_is_kept(client, admin, people, create, submit):
    homework, empty = create().json()["id"], create().json()["id"]
    submit(homework)
    headers = people["headers"]["EMP1"]
    assert client.delete(f"/homework/{empty}", headers=headers).status_code == 204
    assert client.delete(f"/homework/{homework}", headers=headers).status_code == 409
    students = admin.get(f"/assignments/{people['class']}").json()["students"]
    removed = [
        admin.delete(f"/enrollments/{student['enrollment_id']}").status_code
        for student in students
    ]
    assert removed == [409, 204]
    assert admin.delete(f"/assignments/{people['class']}").status_code == 409


def test_pages(client, people, create, monkeypatch):
    monkeypatch.setattr(homework_router, "PAGE_SIZE", 2)
    for offset in (1, 3, 2):
        create(title=f"Work {offset}", due_on=day(offset))
    pages = [
        client.get(f"/homework?page={page}", headers=people["headers"]["S1"]).json()
        for page in (1, 2)
    ]
    assert [[i["title"] for i in page["items"]] for page in pages] == [
        ["Work 3", "Work 2"], ["Work 1"],
    ]
    assert pages[0]["total"] == 3


def test_login_is_required(client):
    for path in ("/homework", "/homework/1", "/submissions/1/file"):
        assert client.get(path).status_code == 401

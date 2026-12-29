import pytest

from app.academic import current_academic_year


@pytest.fixture
def board(admin, college, add_faculty, add_student, add_class, as_user):
    """Two departments, two teachers, a HOD, and students in and out of the class."""
    other = admin.post("/departments", json={"name": "Management", "code": "MGMT"}).json()["id"]
    course = admin.post(
        "/courses",
        json={"department_id": other, "name": "MBA", "code": "MBA", "semester_count": 1},
    ).json()["id"]
    teacher = add_faculty("EMP1").json()["id"]
    add_faculty("EMP2", department_id=other)
    add_faculty("HOD1", role="hod")
    add_student("IN1")
    add_student("OUT1", section="B")
    add_student("MBA1", course_id=course)
    class_id = add_class(teacher, academic_year=current_academic_year()).json()["id"]
    assert admin.post(f"/assignments/{class_id}/enroll-section").json() == {"added": 1}
    return {
        "department": college["department"], "other": other, "class": class_id,
        "headers": {
            code: as_user(f"{code}@college.demo")
            for code in ("EMP1", "EMP2", "HOD1", "IN1", "OUT1", "MBA1")
        },
    }


def post(client, headers=None, **changes):
    data = {"title": "Hello", "body": "Text", **changes}
    return client.post("/notices", json=data, headers=headers)


def readers(client, board):
    return {
        code
        for code, headers in board["headers"].items()
        if client.get("/notices", headers=headers).json()["total"]
    }


def test_everyone_reads_a_college_notice(admin, client, board):
    response = post(admin)
    assert response.status_code == 201
    assert (response.json()["audience"], response.json()["author"]) == ("Everyone", "Admin")
    assert readers(client, board) == set(board["headers"])


def test_department_notice(admin, client, board):
    assert post(admin, department_id=board["department"]).json()["audience"] == "Computer Science"
    assert readers(client, board) == {"EMP1", "HOD1", "IN1", "OUT1"}


def test_class_notice(admin, client, board):
    response = post(client, board["headers"]["EMP1"], assignment_id=board["class"])
    assert response.json()["audience"] == "C Language (BCA A)"
    assert readers(client, board) == {"EMP1", "IN1"}
    assert admin.get("/notices").json()["total"] == 1  # the admin sees every notice


def test_who_may_write_to_whom(client, board):
    everyone = {}
    own, other = {"department_id": board["department"]}, {"department_id": board["other"]}
    a_class = {"assignment_id": board["class"]}
    allowed = {"HOD1": [own], "EMP1": [a_class], "EMP2": [], "IN1": []}
    for code, targets in allowed.items():
        for target in (everyone, own, other, a_class, {"assignment_id": 999_999}):
            expected = 201 if target in targets else 403
            response = post(client, board["headers"][code], **target)
            assert response.status_code == expected, (code, target)


def test_admin_cannot_mix_or_invent_audiences(admin, board):
    both = {"department_id": board["department"], "assignment_id": board["class"]}
    assert post(admin, **both).status_code == 403
    assert post(admin, department_id=999_999).status_code == 403


def test_audience_choices(admin, client, board):
    def labels(headers=None):
        return [a["label"] for a in client.get("/notices/audiences", headers=headers).json()]

    assert labels() == ["Everyone", "Computer Science", "Management"]
    assert labels(board["headers"]["HOD1"]) == ["Computer Science"]
    assert labels(board["headers"]["EMP1"]) == ["C Language (BCA A)"]
    assert labels(board["headers"]["EMP2"]) == []
    student = client.get("/notices/audiences", headers=board["headers"]["IN1"])
    assert student.status_code == 403


def test_only_the_author_or_admin_deletes(admin, client, board):
    headers = board["headers"]
    first, second = (
        post(client, headers["EMP1"], assignment_id=board["class"]).json()["id"] for _ in range(2)
    )
    seen = client.get("/notices", headers=headers["IN1"]).json()["items"][0]
    assert seen["can_delete"] is False
    for code in ("IN1", "EMP2", "HOD1"):
        assert client.delete(f"/notices/{first}", headers=headers[code]).status_code == 404
    assert client.delete(f"/notices/{first}", headers=headers["EMP1"]).status_code == 204
    assert admin.delete(f"/notices/{second}").status_code == 204
    assert admin.get("/notices").json()["total"] == 0


def test_newest_first_in_pages(admin):
    for number in range(21):
        post(admin, title=f"Notice {number}")
    first, second = (admin.get(f"/notices?page={page}").json() for page in (1, 2))
    assert (first["total"], len(first["items"]), len(second["items"])) == (21, 20, 1)
    assert second["items"][0]["title"] == "Notice 0"


def test_notice_stays_when_its_author_is_deleted(admin, client, board):
    post(client, board["headers"]["HOD1"], department_id=board["department"])
    hod = next(f for f in admin.get("/faculty").json() if f["employee_code"] == "HOD1")
    assert admin.delete(f"/faculty/{hod['id']}").status_code == 204
    assert admin.get("/notices").json()["items"][0]["author"] is None


def test_deleting_a_class_deletes_its_notices(admin, client, board):
    post(client, board["headers"]["EMP1"], assignment_id=board["class"])
    assert admin.delete(f"/assignments/{board['class']}").status_code == 204
    assert admin.get("/notices").json()["total"] == 0


@pytest.mark.parametrize("changes", [{"title": " "}, {"body": "  "}, {"body": "x" * 5001}])
def test_empty_or_too_long_text_is_refused(admin, changes):
    assert post(admin, **changes).status_code == 422


def test_login_is_required(client):
    assert client.get("/notices").status_code == 401

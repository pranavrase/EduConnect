import pytest
from sqlalchemy import select

from app.academic import current_academic_year
from app.models import BonafideRequest


@pytest.fixture
def people(admin, college, add_faculty, add_student, as_user, login):
    other = admin.post("/departments", json={"name": "Management", "code": "MGMT"}).json()["id"]
    add_faculty("EMP1")
    add_faculty("HOD1", role="hod")
    add_faculty("HOD2", role="hod", department_id=other)
    student = add_student("S1").json()["id"]
    add_student("S2")
    codes = ("EMP1", "HOD1", "HOD2", "S1", "S2")
    headers = {code: as_user(f"{code}@college.demo") for code in codes}
    return {**headers, "OFFICE": login("receptionist"), "student_id": student}


@pytest.fixture
def act(client, people):
    """Do something with an application, as the receptionist unless told otherwise."""

    def _act(request_id, action, code="OFFICE", reason=None):
        return client.post(
            f"/bonafide/{request_id}/{action}",
            json={"reason": reason} if reason else None,
            headers=people[code] if code else None,  # None is the admin
        )

    return _act


@pytest.fixture
def apply(client, people):
    def _apply(code="S1", purpose="Scholarship form"):
        return client.post("/bonafide", json={"purpose": purpose}, headers=people[code])

    return _apply


def test_from_application_to_certificate(client, admin, people, apply, act):
    request = apply().json()
    assert (request["status"], request["number"], request["actions"]) == (
        "pending", None, ["cancel"],
    )
    url = f"/bonafide/{request['id']}/certificate"
    assert client.get(url, headers=people["S1"]).status_code == 404

    approved = act(request["id"], "approve", "HOD1").json()
    assert (approved["status"], approved["approved_by"]) == ("approved", "Teacher HOD1")
    issued = act(request["id"], "issue").json()
    assert issued["status"] == "issued"
    assert issued["number"] == f"BC-{request['id']:06}"
    assert issued["closed_at"]
    assert issued["closed_by"] == "Receptionist"

    for headers in (people["S1"], people["HOD1"], people["OFFICE"], None):
        response = client.get(url, headers=headers)
        assert response.content.startswith(b"%PDF-")
        assert issued["number"] in response.headers["content-disposition"]
    for code, expected in (("S2", 404), ("HOD2", 404), ("EMP1", 403)):
        assert client.get(url, headers=people[code]).status_code == expected


def test_the_hod_must_approve_first(apply, act):
    request = apply().json()["id"]
    # The receptionist does not even see it yet.
    assert act(request, "issue").status_code == 404
    assert act(request, "reject", reason="No").status_code == 404


def test_everyone_does_only_their_own_step(client, people, apply, act):
    request = apply().json()["id"]
    for action in ("approve", "issue"):
        assert act(request, action, None).status_code == 403  # the admin only looks
    assert act(request, "reject", None, reason="No").status_code == 403
    assert act(request, "issue", "HOD1").status_code == 403
    assert act(request, "approve", "HOD2").status_code == 404
    assert act(request, "approve", "S1").status_code == 403
    assert act(request, "approve", "S2").status_code == 404
    assert act(request, "approve", "EMP1").status_code == 403
    for headers in (None, people["OFFICE"]):
        assert client.post("/bonafide", json={"purpose": "Visa"}, headers=headers).status_code == 403
    act(request, "approve", "HOD1")
    assert act(request, "approve").status_code == 403
    assert act(request, "issue", None).status_code == 403


def test_a_step_is_done_once(apply, act):
    request = apply().json()["id"]
    assert act(request, "approve", "HOD1").status_code == 200
    assert act(request, "approve", "HOD1").status_code == 409
    assert act(request, "reject", "HOD1", reason="Too late").status_code == 409
    assert act(request, "issue").status_code == 200
    assert act(request, "issue").status_code == 409
    assert act(request, "reject", reason="Too late").status_code == 409


@pytest.mark.parametrize("code", ["HOD1", "OFFICE"])
def test_reject_needs_a_reason(client, people, apply, act, code):
    request = apply().json()["id"]
    if code == "OFFICE":
        act(request, "approve", "HOD1")
    assert act(request, "reject", code).status_code == 422
    assert act(request, "reject", code, reason="  ").status_code == 422
    rejected = act(request, "reject", code, reason="Fees are not paid").json()
    assert (rejected["status"], rejected["reject_reason"]) == ("rejected", "Fees are not paid")
    assert client.get(
        f"/bonafide/{request}/certificate", headers=people["S1"]
    ).status_code == 404


def test_one_open_application_per_student(apply, act):
    request = apply().json()["id"]
    assert apply().status_code == 409
    assert apply("S2").status_code == 201
    act(request, "approve", "HOD1")
    assert apply().status_code == 409
    act(request, "issue")
    assert apply().status_code == 201


def test_cancel(client, people, apply, act):
    request = apply().json()["id"]
    url = f"/bonafide/{request}"
    assert client.delete(url, headers=people["S2"]).status_code == 404
    assert client.delete(url, headers=people["HOD1"]).status_code == 403
    assert client.delete(url, headers=people["S1"]).status_code == 204
    request = apply().json()["id"]
    act(request, "approve", "HOD1")
    assert client.delete(f"/bonafide/{request}", headers=people["S1"]).status_code == 409


def test_lists(client, admin, people, apply, act):
    first, second = apply().json()["id"], apply("S2").json()["id"]
    act(first, "approve", "HOD1")

    def ids(headers=None, query=""):
        data = client.get(f"/bonafide{query}", headers=headers).json()
        assert data["total"] == len(data["items"])
        return [item["id"] for item in data["items"]]

    assert ids() == ids(people["HOD1"]) == [second, first]
    assert ids(query="?status=approved") == [first]
    assert ids(people["S1"]) == [first]
    assert ids(people["OFFICE"]) == [first]  # only what a HOD approved
    act(second, "reject", "HOD1", reason="Not now")
    assert ids(people["OFFICE"]) == [first]
    assert ids(people["HOD2"]) == []
    assert client.get("/bonafide", headers=people["EMP1"]).status_code == 403
    assert client.get("/bonafide?status=lost").status_code == 422


def test_an_issued_certificate_does_not_change(admin, college, people, db, apply, act):
    request = apply().json()["id"]
    act(request, "approve", "HOD1")
    act(request, "issue")
    query = select(BonafideRequest.statement).where(BonafideRequest.id == request)
    before = db.scalar(query)
    assert "Student S1, roll number S1" in before
    assert "semester 1, section A of Course BCA (BCA)" in before
    assert current_academic_year() in before

    student = {
        "full_name": "New Name", "email": "s1@college.demo", "is_active": True,
        "roll_number": "S1", "course_id": college["BCA"], "semester_number": 2, "section": "B",
    }
    assert admin.put(f"/students/{people['student_id']}", json=student).status_code == 200
    assert db.scalar(query) == before


def test_names_that_the_font_cannot_print(client, admin, add_student, people, as_user, act):
    long_name = "Śrī " + "Venkatanarasimharajuvaripeta " * 3
    add_student("S3", full_name=long_name)
    headers = as_user("s3@college.demo")
    data = {"purpose": "बैंक खाता " + "x" * 100}
    request = client.post("/bonafide", json=data, headers=headers).json()["id"]
    act(request, "approve", "HOD1")
    act(request, "issue")
    assert admin.get(f"/bonafide/{request}/certificate").content.startswith(b"%PDF-")


def test_student_with_an_application_is_not_deleted(admin, people, apply):
    apply()
    assert admin.delete(f"/students/{people['student_id']}").status_code == 409


def test_purpose_is_required(apply):
    for purpose in ("", "   ", "x" * 121):
        assert apply(purpose=purpose).status_code == 422


def test_login_is_required(client):
    for path in ("bonafide", "bonafide/1/certificate"):
        assert client.get(f"/{path}").status_code == 401

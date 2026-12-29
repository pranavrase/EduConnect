import pytest
from sqlalchemy import select

from app import mail
from app.config import settings
from app.models import AccountRequest
from app.routers import registration

PASSWORD = "chosen-by-the-student"


@pytest.fixture
def visitor(client):
    """Sends requests without a login, also when a test logged the admin in."""

    class Visitor:
        def post(self, url, json):
            return client.post(url, json=json, headers={"Authorization": ""})

        def get(self, url):
            return client.get(url, headers={"Authorization": ""})

    return Visitor()


def form(course_id, **changes):
    return {
        "first_name": " Asha ", "last_name": "Rao", "mobile": "9876543210",
        "email": "Asha@x.demo", "password": PASSWORD, "course_id": course_id,
        "accept_terms": True, **changes,
    }


def existing(course_id, **changes):
    return form(course_id, semester_number=2, roll_number="old2", message="I lost it", **changes)


def requests(admin, query=""):
    return admin.get(f"/account-requests?{query}").json()


def test_new_student_registers_and_is_approved(admin, college, visitor, as_user):
    courses = visitor.get("/registration/courses").json()
    assert {c["code"]: c["semester_count"] for c in courses} == {"BCA": 2, "BBA": 2}
    answer = visitor.post("/registration", form(college["BCA"], semester_number=2))
    assert answer.status_code == 202
    assert as_user("asha@x.demo", PASSWORD) is None  # not before the approval

    [request] = requests(admin, "status=pending")["items"]
    assert (request["full_name"], request["email"]) == ("Asha Rao", "asha@x.demo")
    assert (request["semester_number"], request["roll_number"]) == (1, None)
    assert "password" not in str(request)
    assert admin.get("/dashboard/admin").json()["account_requests"] == 1

    url = f"/account-requests/{request['id']}"
    assert admin.delete(url).status_code == 409  # still waiting
    approval = {"roll_number": "bca9", "section": "a"}
    assert admin.post(f"{url}/approve", json=approval).status_code == 204
    assert admin.post(f"{url}/approve", json=approval).status_code == 409
    assert admin.post(f"{url}/reject", json={"reason": "Too late"}).status_code == 409
    assert as_user("asha@x.demo", PASSWORD)
    profile = admin.get("/auth/profile", headers=as_user("BCA9", PASSWORD)).json()
    assert (profile["user"]["email"], profile["mobile"]) == ("asha@x.demo", "9876543210")
    [student] = admin.get("/students").json()["items"]
    assert (student["roll_number"], student["section"], student["semester_number"]) == ("BCA9", "A", 1)
    assert admin.get("/dashboard/admin").json()["account_requests"] == 0

    assert admin.delete(url).status_code == 204
    assert as_user("BCA9", PASSWORD)  # the account stays


def test_student_of_a_later_semester_contacts_the_admin(admin, college, visitor):
    assert visitor.post("/registration/existing", existing(college["BCA"])).status_code == 202
    [request] = requests(admin)["items"]
    assert (request["semester_number"], request["roll_number"]) == (2, "OLD2")
    assert request["message"] == "I lost it"
    for wrong in ({"semester_number": 1}, {"roll_number": ""}):
        data = {**existing(college["BCA"]), "email": "b@x.demo", **wrong}
        assert visitor.post("/registration/existing", data).status_code == 422
    data = {**existing(college["BCA"]), "semester_number": 3}
    assert visitor.post("/registration/existing", data).status_code == 404
    assert requests(admin, "semester=1")["total"] == 0
    assert requests(admin, f"department_id={college['department']}")["total"] == 1


@pytest.mark.parametrize(
    "change",
    [
        {"first_name": " "}, {"last_name": ""}, {"mobile": "12345"}, {"mobile": "98765432101"},
        {"mobile": "1876543210"}, {"email": "nobody"}, {"password": "short"},
        {"accept_terms": False}, {"accept_terms": None},
    ],
)
def test_bad_registrations_are_refused(admin, college, visitor, change):
    assert visitor.post("/registration", form(college["BCA"], **change)).status_code == 422
    assert requests(admin)["total"] == 0


def test_unknown_course(admin, college, visitor):
    assert visitor.post("/registration", form(999_999)).status_code == 404


def test_email_and_mobile_are_used_only_once(admin, college, visitor, add_student):
    add_student("BCA1", email="has@x.demo", mobile="9000000001")
    assert visitor.post("/registration", form(college["BCA"])).status_code == 202
    answers = [
        visitor.post("/registration", form(college["BCA"], email=email, mobile=mobile))
        for email, mobile in [
            ("HAS@x.demo", "9000000002"),  # an account has this email
            ("new@x.demo", "9000000001"),  # an account has this number
            ("asha@x.demo", "9000000002"),  # a waiting request has this email
            ("new@x.demo", "9876543210"),  # a waiting request has this number
        ]
    ]
    # Always the same message, which does not say which one is used.
    assert {answer.status_code for answer in answers} == {409}
    assert len({answer.text for answer in answers}) == 1
    assert requests(admin)["total"] == 1
    free = form(college["BCA"], email="new@x.demo", mobile="9000000002")
    assert visitor.post("/registration", free).status_code == 202


def test_account_made_while_the_request_waits(admin, college, visitor, add_student):
    visitor.post("/registration", form(college["BCA"]))
    [request] = requests(admin)["items"]
    assert request["already_used"] is False
    student = add_student("BCA1", email="other@x.demo", mobile="9876543210").json()
    [request] = requests(admin)["items"]
    assert request["already_used"] is True
    url = f"/account-requests/{request['id']}/approve"
    assert admin.post(url, json={"roll_number": "BCA2", "section": "A"}).status_code == 409
    assert requests(admin, "status=pending")["total"] == 1
    admin.delete(f"/students/{student['id']}")
    assert admin.post(url, json={"roll_number": "BCA2", "section": "A"}).status_code == 204


def test_rejected_request_and_emails(admin, db, college, visitor, monkeypatch, as_user):
    for name in ("smtp_user", "smtp_password", "mail_from"):
        monkeypatch.setattr(settings, name, "mail@college.demo")
    sent = []
    monkeypatch.setattr(mail, "send", lambda to, subject, text: sent.append((to, text)))
    visitor.post("/registration", form(college["BCA"]))
    url = f"/account-requests/{requests(admin)['items'][0]['id']}"
    assert admin.post(f"{url}/reject", json={"reason": "No documents"}).status_code == 204
    assert sent[0][0] == "asha@x.demo" and "No documents" in sent[0][1]
    assert db.scalar(select(AccountRequest.hashed_password)) is None
    assert as_user("asha@x.demo", PASSWORD) is None

    visitor.post("/registration", form(college["BCA"]))  # they may try again
    url = f"/account-requests/{requests(admin, 'status=pending')['items'][0]['id']}"
    admin.post(f"{url}/approve", json={"roll_number": "N7", "section": "A"})
    assert "N7" in sent[1][1]
    assert PASSWORD not in sent[1][1]


def test_requests_have_a_limit(admin, college, visitor, monkeypatch):
    monkeypatch.setattr(registration, "MAX_PENDING", 1)
    assert visitor.post("/registration", form(college["BCA"])).status_code == 202
    second = visitor.post("/registration", form(college["BCA"], email="b@x.demo", mobile="9000000002"))
    assert second.status_code == 503


def test_only_the_admin_sees_requests(client, login, visitor):
    assert visitor.get("/account-requests").status_code == 401
    for role in ("hod", "faculty", "student", "receptionist"):
        headers = login(role)
        assert client.get("/account-requests", headers=headers).status_code == 403
        body = {"roll_number": "N1", "section": "A"}
        url = "/account-requests/1"
        assert client.post(f"{url}/approve", json=body, headers=headers).status_code == 403
        assert client.post(f"{url}/reject", json={"reason": "abc"}, headers=headers).status_code == 403
        assert client.delete(url, headers=headers).status_code == 403


def test_course_with_requests_cannot_be_deleted(admin, college, visitor):
    visitor.post("/registration", form(college["BBA"]))
    assert admin.delete(f"/courses/{college['BBA']}").status_code == 409

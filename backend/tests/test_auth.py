import logging
import smtplib
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app import mail
from app.config import settings
from tests.conftest import PASSWORD

ROLES = ["admin", "hod", "faculty", "student", "receptionist"]


def make_token(user_id, key=settings.secret_key, minutes=5, **claims):
    expires = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({"sub": str(user_id), "ver": 1, "exp": expires, **claims}, key, algorithm="HS256")


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "database": "connected"}


@pytest.mark.parametrize("role", ROLES)
def test_login_returns_user_without_password(client, users, role):
    response = client.post(
        "/auth/login", data={"username": f"  {role.upper()}@College.demo ", "password": PASSWORD}
    )
    assert response.status_code == 200
    assert response.json()["user"] == {
        "id": users[role].id,
        "email": f"{role}@college.demo",
        "full_name": role.title(),
        "role": role,
    }


def test_wrong_password_and_unknown_email_look_the_same(client, users):
    wrong = client.post(
        "/auth/login", data={"username": "admin@college.demo", "password": "wrong"}
    )
    unknown = client.post(
        "/auth/login", data={"username": "nobody@college.demo", "password": "wrong"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("area", ROLES)
def test_each_role_opens_only_its_own_area(client, login, role, area):
    response = client.get(f"/dashboard/{area}", headers=login(role))
    assert response.status_code == (200 if role == area else 403)


@pytest.mark.parametrize("path", ["/auth/me", *[f"/dashboard/{r}" for r in ROLES]])
def test_login_is_required(client, path):
    assert client.get(path).status_code == 401


def test_bad_tokens_are_rejected(client, users):
    admin_id = users["admin"].id
    good = {"Authorization": f"Bearer {make_token(admin_id)}"}
    assert client.get("/auth/me", headers=good).status_code == 200
    bad_tokens = [
        "not-a-token",
        make_token(admin_id, minutes=-1),
        make_token(admin_id, key="x" * 64),
        make_token(999_999),
        make_token(admin_id, ver=2),
        make_token(admin_id, ver=None),
    ]
    for token in bad_tokens:
        response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401


def test_disabled_user_is_locked_out_at_once(client, db, users, login):
    headers = login("student")
    users["student"].is_active = False
    db.commit()
    assert client.get("/auth/me", headers=headers).status_code == 401
    response = client.post(
        "/auth/login", data={"username": "student@college.demo", "password": PASSWORD}
    )
    assert response.status_code == 401


def test_role_change_applies_to_existing_token(client, db, users, login):
    headers = login("admin")
    users["admin"].role = users["student"].role
    db.commit()
    assert client.get("/dashboard/admin", headers=headers).status_code == 403


NEW_PASSWORD = "a-brand-new-password"


def change_password(client, headers, current=PASSWORD, new=NEW_PASSWORD):
    return client.post(
        "/auth/change-password",
        json={"current_password": current, "new_password": new},
        headers=headers,
    )


@pytest.mark.parametrize("role", ROLES)
def test_change_password_logs_out_other_devices(client, users, login, as_user, role):
    this_device, other_device = login(role), login(role)
    response = change_password(client, this_device)
    assert response.status_code == 200
    assert response.json()["user"]["role"] == role

    renewed = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/auth/me", headers=renewed).status_code == 200
    assert client.get("/auth/me", headers=other_device).status_code == 401
    assert client.get("/auth/me", headers=this_device).status_code == 401
    email = f"{role}@college.demo"
    assert as_user(email) is None
    assert as_user(email, NEW_PASSWORD)


@pytest.mark.parametrize(
    ("current", "new", "status"),
    [("wrong-password", NEW_PASSWORD, 400), (PASSWORD, PASSWORD, 400), (PASSWORD, "short", 422)],
)
def test_refused_password_changes_change_nothing(client, login, current, new, status):
    headers = login("student")
    assert change_password(client, headers, current, new).status_code == status
    assert client.get("/auth/me", headers=headers).status_code == 200


def test_change_password_needs_login(client):
    assert change_password(client, {}).status_code == 401


def test_admin_reset_logs_the_person_out(admin, client, add_student, as_user):
    student = add_student().json()
    headers = as_user("bca1@college.demo")
    data = {
        "full_name": "Student BCA1", "email": "bca1@college.demo", "roll_number": "BCA1",
        "course_id": student["course"]["id"], "semester_number": 1, "section": "A",
        "is_active": True, "password": None,
    }
    url = f"/students/{student['id']}"
    assert admin.put(url, json=data).status_code == 200  # no new password: stays logged in
    assert client.get("/auth/me", headers=headers).status_code == 200
    assert admin.put(url, json={**data, "password": NEW_PASSWORD}).status_code == 200
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert as_user("bca1@college.demo", NEW_PASSWORD)


def test_profile_of_each_kind_of_user(admin, client, add_student, add_faculty, as_user):
    add_student()
    add_faculty()
    student = client.get("/auth/profile", headers=as_user("bca1@college.demo")).json()
    assert (student["student"]["roll_number"], student["faculty"]) == ("BCA1", None)
    faculty = client.get("/auth/profile", headers=as_user("emp1@college.demo")).json()
    assert (faculty["faculty"]["department"]["code"], faculty["student"]) == ("CSE", None)
    own = admin.get("/auth/profile")
    assert (own.json()["student"], own.json()["faculty"]) == (None, None)
    assert "password" not in own.text


def test_login_with_roll_number_or_employee_code(client, add_student, add_faculty, as_user):
    add_student("BCA7")
    add_faculty("EMP7")
    for name, email in [(" bca7 ", "bca7"), ("emp7", "emp7")]:
        me = client.get("/auth/me", headers=as_user(name)).json()
        assert me["email"] == f"{email}@college.demo"
    assert as_user("BCA7", password="wrong") is None
    assert as_user("BCA") is None  # only the whole number


def test_code_shared_by_two_people_logs_nobody_in(add_student, add_faculty, as_user):
    add_student("X1", email="student@x.demo")
    add_faculty("X1", email="teacher@x.demo")
    assert as_user("X1") is None
    assert as_user("student@x.demo")
    assert as_user("teacher@x.demo")


@pytest.fixture
def inbox(monkeypatch):
    """Turns email on and collects it instead of sending it."""
    for name in ("smtp_user", "smtp_password", "mail_from"):
        monkeypatch.setattr(settings, name, "mail@college.demo")
    sent = []
    monkeypatch.setattr(mail, "send", lambda to, subject, text: sent.append((to, text)))
    return sent


def forgot(client, username):
    return client.post("/auth/forgot-password", json={"username": username})


def reset(client, token, password=NEW_PASSWORD):
    return client.post("/auth/reset-password", json={"token": token, "new_password": password})


def token_in(text):
    return text.split("/reset-password#")[1].split()[0]


def test_reset_password_by_email(client, users, login, as_user, inbox):
    old_device = login("student")
    assert forgot(client, " Student@College.demo ").status_code == 202
    [(to, text)] = inbox
    assert to == "student@college.demo"
    token = token_in(text)

    assert reset(client, token, "short").status_code == 422
    assert reset(client, token).status_code == 204
    assert as_user(to) is None
    assert as_user(to, NEW_PASSWORD)
    assert client.get("/auth/me", headers=old_device).status_code == 401
    assert reset(client, token, "another-password").status_code == 400  # works only once
    assert as_user(to, NEW_PASSWORD)


def test_forgot_password_with_roll_number(client, add_student, inbox):
    add_student("BCA7", email="seven@x.demo")
    assert forgot(client, "bca7").status_code == 202
    assert [to for to, _ in inbox] == ["seven@x.demo"]


def test_forgot_password_does_not_reveal_accounts(client, db, users, inbox):
    users["hod"].is_active = False
    db.commit()
    answers = [
        forgot(client, f"{name}@college.demo") for name in ("student", "nobody", "hod")
    ]
    assert {(answer.status_code, answer.text) for answer in answers} == {(202, "null")}
    assert [to for to, _ in inbox] == ["student@college.demo"]


def test_one_reset_email_in_five_minutes(client, db, users, inbox):
    for _ in range(3):
        assert forgot(client, "student@college.demo").status_code == 202
    assert len(inbox) == 1
    users["student"].reset_requested_at = datetime.now(timezone.utc) - timedelta(minutes=6)
    db.commit()
    forgot(client, "student@college.demo")
    assert len(inbox) == 2


def test_login_and_reset_tokens_cannot_be_swapped(client, users, login, inbox):
    access = login("student")["Authorization"].split()[1]
    assert reset(client, access).status_code == 400
    forgot(client, "student@college.demo")
    link_token = {"Authorization": f"Bearer {token_in(inbox[0][1])}"}
    assert client.get("/auth/me", headers=link_token).status_code == 401


def test_bad_reset_links_are_refused(client, db, users):
    student = users["student"].id
    audience = {"aud": "password-reset"}
    for token in [
        "not-a-token",
        make_token(student, minutes=-1, **audience),
        make_token(student, key="x" * 64, **audience),
        make_token(student, ver=2, **audience),
        make_token(999_999, **audience),
    ]:
        assert reset(client, token).status_code == 400
    good = make_token(student, **audience)
    users["student"].is_active = False
    db.commit()
    assert reset(client, good).status_code == 400


def test_forgot_password_without_email_settings(client, users, monkeypatch):
    monkeypatch.setattr(settings, "smtp_password", "")
    assert forgot(client, "student@college.demo").status_code == 503
    assert forgot(client, "nobody@college.demo").status_code == 503


def test_failed_email_is_logged_without_the_address(client, users, inbox, monkeypatch, caplog):
    def refuse(to, *_):
        raise smtplib.SMTPRecipientsRefused({to: (550, b"no")})

    monkeypatch.setattr(mail, "send", refuse)
    monkeypatch.setattr(mail, "logger", logging.getLogger("test"))
    assert forgot(client, "student@college.demo").status_code == 202
    assert "SMTPRecipientsRefused" in caplog.text
    assert "student@college.demo" not in caplog.text

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.receipts import rupees

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
YESTERDAY = TODAY - timedelta(days=1)


@pytest.fixture
def add_fee(admin, college):
    def _add(**changes):
        data = {
            "course_id": college["BCA"], "semester_number": 1, "academic_year": "2026-27",
            "amount": "45000.00", "due_date": str(TOMORROW), **changes,
        }
        return admin.post("/fees", json=data)

    return _add


@pytest.fixture
def charged(admin, add_fee, add_student):
    """A fee of 45,000 charged to BCA1 and BCA2. Returns the ids."""
    add_student("BCA1")
    add_student("BCA2")
    fee = add_fee().json()["id"]
    admin.post(f"/fees/{fee}/charge")
    students = admin.get(f"/fees/{fee}").json()["students"]
    return {"fee": fee, **{s["roll_number"]: s["id"] for s in students}}


@pytest.fixture
def pay(admin):
    def _pay(student_fee, amount, headers=None, **changes):
        data = {"amount": amount, "method": "upi", "paid_on": str(TODAY), **changes}
        return admin.post(f"/student-fees/{student_fee}/payments", json=data, headers=headers)

    return _pay


@pytest.mark.parametrize(
    ("amount", "text"),
    [("5", "5.00"), ("999.5", "999.50"), ("45000", "45,000.00"), ("1234567.89", "12,34,567.89")],
)
def test_indian_number_format(amount, text):
    assert rupees(Decimal(amount)) == f"Rs. {text}"


def test_fee_is_unique_per_semester_and_year(add_fee):
    assert add_fee().status_code == 201
    assert add_fee().status_code == 409
    assert add_fee(academic_year="2027-28").status_code == 201
    assert add_fee(semester_number=2).status_code == 201
    assert add_fee(semester_number=9).status_code == 404


@pytest.mark.parametrize("amount", ["0", "-5", "10.001", "10000001", "abc"])
def test_invalid_amounts_are_rejected(add_fee, charged, pay, amount):
    assert add_fee(academic_year="2028-29", amount=amount).status_code == 422
    assert pay(charged["BCA1"], amount).status_code == 422


def test_charge_picks_the_right_students_once(admin, college, add_fee, add_student):
    add_student("BCA1")
    add_student("BCA2", semester_number=2)
    add_student("BBA1", course_id=college["BBA"])
    fee = add_fee().json()["id"]
    assert admin.post(f"/fees/{fee}/charge").json() == {"added": 1}
    add_student("BCA3")
    assert admin.post(f"/fees/{fee}/charge").json() == {"added": 1}
    assert admin.post(f"/fees/{fee}/charge").json() == {"added": 0}
    students = admin.get(f"/fees/{fee}").json()["students"]
    assert [s["roll_number"] for s in students] == ["BCA1", "BCA3"]


def test_payments_and_totals(admin, charged, pay):
    first = pay(charged["BCA1"], "20000.50").json()
    assert (first["paid"], first["balance"], first["status"]) == ("20000.50", "24999.50", "partial")
    full = pay(charged["BCA1"], "24999.50").json()
    assert (Decimal(full["balance"]), full["status"]) == (0, "paid")
    assert len(full["payments"]) == 2
    assert full["payments"][0]["receipt_number"] != full["payments"][1]["receipt_number"]
    assert pay(charged["BCA1"], "0.01").status_code == 409

    detail = admin.get(f"/fees/{charged['fee']}").json()["fee"]
    assert (detail["student_count"], detail["collected"]) == (2, "45000.00")
    assert detail["pending"] == "45000.00"
    # The list works out the totals in SQL. Both ways must agree.
    listed = admin.get("/fees").json()[0]
    assert {k: str(v) for k, v in listed.items()} == {k: str(v) for k, v in detail.items()}


def test_payment_cannot_be_too_large_or_in_the_future(charged, pay):
    too_much = pay(charged["BCA1"], "45000.01")
    assert too_much.status_code == 409
    assert "45000.00" in too_much.json()["detail"]
    assert pay(charged["BCA1"], "100", paid_on=str(TOMORROW)).status_code == 409
    assert pay(charged["BCA1"], "100", method="bitcoin").status_code == 422


def test_overdue(admin, charged, pay):
    url = f"/fees/{charged['fee']}"
    pay(charged["BCA1"], "45000")
    pay(charged["BCA2"], "10")

    def statuses(due_date):
        admin.put(url, json={"amount": "45000", "due_date": str(due_date)})
        return [s["status"] for s in admin.get(url).json()["students"]]

    assert statuses(TODAY) == ["paid", "partial"]  # not overdue on the due date itself
    assert statuses(YESTERDAY) == ["paid", "overdue"]


def test_concession(admin, charged, pay):
    url = f"/student-fees/{charged['BCA1']}/concession"

    def concession(amount):
        return admin.put(url, json={"concession": amount})

    assert concession("5000").json()["balance"] == "40000.00"
    assert pay(charged["BCA1"], "40000.01").status_code == 409
    pay(charged["BCA1"], "30000")
    assert concession("15000.01").status_code == 409
    assert concession("15000").json()["status"] == "paid"
    assert concession("-1").status_code == 422
    assert Decimal(admin.get("/fees").json()[0]["pending"]) == 45000  # only BCA2


def test_reverse_keeps_the_record(admin, charged, pay):
    payment = pay(charged["BCA1"], "45000").json()["payments"][0]["id"]
    url = f"/payments/{payment}/reverse"
    assert admin.post(url, json={"reason": " "}).status_code == 422
    after = admin.post(url, json={"reason": "Wrong student"}).json()
    assert (after["balance"], after["status"]) == ("45000.00", "unpaid")
    assert after["payments"][0]["reverse_reason"] == "Wrong student"
    assert admin.post(url, json={"reason": "Again"}).status_code == 409
    assert Decimal(admin.get("/fees").json()[0]["collected"]) == 0
    assert admin.get(f"/payments/{payment}/receipt").status_code == 200


def test_amount_is_fixed_once_charged(admin, add_fee, charged):
    url = f"/fees/{charged['fee']}"
    assert admin.put(url, json={"amount": "50000", "due_date": str(TODAY)}).status_code == 409
    new = add_fee(academic_year="2027-28").json()["id"]
    changed = admin.put(f"/fees/{new}", json={"amount": "50000", "due_date": str(TODAY)})
    assert changed.json()["amount"] == "50000.00"


def test_records_in_use_cannot_be_deleted(admin, charged, pay):
    student = admin.get("/students", params={"search": "BCA1"}).json()["items"][0]["id"]
    pay(charged["BCA2"], "10")
    assert admin.delete(f"/fees/{charged['fee']}").status_code == 409
    assert admin.delete(f"/students/{student}").status_code == 409
    assert admin.delete(f"/student-fees/{charged['BCA2']}").status_code == 409
    assert admin.delete(f"/student-fees/{charged['BCA1']}").status_code == 204
    assert admin.delete(f"/students/{student}").status_code == 204


def test_receipt_is_a_pdf(admin, add_student, add_fee, pay):
    long_name = "Śrī " + "Venkatanarasimharajuvaripeta " * 3
    add_student("BCA1", full_name=long_name)
    fee = add_fee().json()["id"]
    admin.post(f"/fees/{fee}/charge")
    student_fee = admin.get(f"/fees/{fee}").json()["students"][0]["id"]
    payment = pay(student_fee, "100", reference="₹ 123").json()["payments"][0]
    response = admin.get(f"/payments/{payment['id']}/receipt")
    assert response.headers["content-type"] == "application/pdf"
    assert payment["receipt_number"] in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF-")


def test_students_see_only_their_own_fees(client, admin, charged, pay, as_user):
    first, second = as_user("bca1@college.demo"), as_user("bca2@college.demo")
    payment = pay(charged["BCA1"], "100").json()["payments"][0]["id"]
    assert [f["id"] for f in client.get("/my/fees", headers=first).json()] == [charged["BCA1"]]

    for path in (f"/student-fees/{charged['BCA1']}", f"/payments/{payment}/receipt"):
        assert client.get(path, headers=first).status_code == 200
        assert client.get(path, headers=second).status_code == 404
        assert client.get(path, headers={"Authorization": ""}).status_code == 401


@pytest.mark.parametrize("role", ["hod", "faculty", "student"])
def test_only_admin_manages_fees(client, login, role):
    headers = login(role)
    paths = [
        ("GET", "/fees"), ("POST", "/fees"), ("GET", "/fees/1"), ("PUT", "/fees/1"),
        ("DELETE", "/fees/1"), ("POST", "/fees/1/charge"), ("PUT", "/student-fees/1/concession"),
        ("DELETE", "/student-fees/1"), ("POST", "/student-fees/1/payments"),
        ("POST", "/payments/1/reverse"),
    ]
    for method, path in paths:
        assert client.request(method, path, headers=headers).status_code == 403
        assert client.request(method, path).status_code == 401
    assert client.get("/my/fees", headers=headers).status_code == (200 if role == "student" else 403)

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.academic import current_academic_year
from app.models import FeedbackReceipt, FeedbackResponse, FeedbackRound

YEAR = current_academic_year()
TODAY = date.today()
RATINGS = {"clarity": 5, "preparation": 4, "pace": 3, "support": 4, "fairness": 4}
STUDENTS = [f"S{number}" for number in range(1, 7)]


def day(offset):
    return str(TODAY + timedelta(days=offset))


@pytest.fixture
def people(admin, add_faculty, add_student, add_class, as_user):
    other = admin.post("/departments", json={"name": "Management", "code": "MGMT"}).json()["id"]
    teacher = add_faculty("EMP1").json()["id"]
    add_faculty("EMP2")
    add_faculty("HOD1", role="hod")
    add_faculty("HOD2", role="hod", department_id=other)
    for roll in STUDENTS:
        add_student(roll)
    class_id = add_class(teacher, academic_year=YEAR).json()["id"]
    admin.post(f"/assignments/{class_id}/enroll-section")
    add_student("OUT1", section="B")
    codes = ("EMP1", "EMP2", "HOD1", "HOD2", "OUT1", *STUDENTS)
    headers = {code: as_user(f"{code}@college.demo") for code in codes}
    headers["admin"] = {"Authorization": admin.headers["Authorization"]}
    return {"class": class_id, "headers": headers}


@pytest.fixture
def add_round(admin):
    def _add(**changes):
        data = {
            "academic_year": YEAR, "odd_semesters": True, "opens_on": day(0),
            "closes_on": day(5), **changes,
        }
        return admin.post("/feedback/rounds", json=data)

    return _add


@pytest.fixture
def round_id(add_round):
    return add_round().json()["id"]


@pytest.fixture
def give(client, people, round_id):
    def _give(code="S1", **changes):
        data = {"round_id": round_id, "assignment_id": people["class"], **RATINGS, **changes}
        return client.post("/my/feedback", json=data, headers=people["headers"][code])

    return _give


@pytest.fixture
def close(db, round_id):
    def _close():
        round_ = db.get(FeedbackRound, round_id)
        round_.opens_on, round_.closes_on = TODAY - timedelta(days=5), TODAY - timedelta(days=1)
        db.commit()

    return _close


@pytest.fixture
def results(client, people, round_id):
    def _results(code="EMP1"):
        response = client.get(
            f"/feedback/rounds/{round_id}/results", headers=people["headers"][code]
        )
        assert response.status_code == 200
        return response.json()["classes"]

    return _results


# --- Giving feedback ---


def test_student_gives_feedback_once(client, people, give):
    headers = people["headers"]["S1"]
    before = client.get("/my/feedback", headers=headers).json()
    assert [q["key"] for q in before["questions"]] == list(RATINGS)
    assert [(c["assignment"]["id"], c["given"]) for c in before["classes"]] == [
        (people["class"], False)
    ]
    assert give().status_code == 204
    assert client.get("/my/feedback", headers=headers).json()["classes"][0]["given"] is True
    # Only their own page changes.
    other = client.get("/my/feedback", headers=people["headers"]["S2"]).json()
    assert other["classes"][0]["given"] is False

    again = give(clarity=1)
    assert again.status_code == 409
    assert "already" in again.json()["detail"]


def test_second_answer_saves_nothing(db, give):
    give()
    give(clarity=1)
    assert db.scalars(select(FeedbackResponse.clarity)).all() == [5]


def test_nothing_saved_links_an_answer_to_a_student(db, give):
    """A warning for whoever adds a column: see FeedbackReceipt."""
    give()
    assert set(FeedbackReceipt.__table__.columns.keys()) == {"round_id", "enrollment_id"}
    assert set(FeedbackResponse.__table__.columns.keys()) == {
        "id", "round_id", "assignment_id", "comment", *RATINGS,
    }
    assert db.scalar(select(FeedbackResponse)).id.version == 4  # random


def test_only_enrolled_students_while_open(client, people, give, close):
    assert give("OUT1").status_code == 404
    assert give("EMP1").status_code == 403
    assert give(assignment_id=999).status_code == 404
    close()
    assert give().status_code == 404
    assert client.get("/my/feedback", headers=people["headers"]["S1"]).json()["classes"] == []


def test_only_classes_of_the_round(client, people, add_round):
    add_round(odd_semesters=False)
    add_round(academic_year="2020-21")
    planned = add_round(opens_on=day(1)).json()
    assert planned["status"] == "planned"
    headers = people["headers"]["S1"]
    assert client.get("/my/feedback", headers=headers).json()["classes"] == []


@pytest.mark.parametrize("changes", [{"clarity": 0}, {"pace": 6}, {"support": None}])
def test_ratings_are_one_to_five(give, changes):
    assert give(**changes).status_code == 422


# --- Results ---


def test_results_stay_hidden_while_open(give, results, close):
    for code in STUDENTS[:5]:
        give(code, comment="Good")
    for viewer in ("EMP1", "HOD1", "admin"):
        [open_] = results(viewer)
        assert open_["responses"] == 5
        assert (open_["averages"], open_["overall"], open_["comments"]) == ([], None, [])
    close()
    [closed] = results()
    assert closed["comments"] == ["Good"] * 5


def test_too_few_answers_stay_hidden(give, results, close):
    for code in STUDENTS[:4]:
        give(code, comment="Good")
    close()
    [result] = results("admin")
    assert result["responses"] == 4
    assert (result["averages"], result["overall"], result["comments"]) == ([], None, [])


def test_averages(give, results, close):
    for code, clarity in zip(STUDENTS, [5, 5, 4, 4, 3, 1]):
        give(code, clarity=clarity, comment="  " if code == "S1" else None)
    close()
    [result] = results()
    averages = {a["key"]: a["average"] for a in result["averages"]}
    assert averages == {**RATINGS, "clarity": 3.7}
    assert result["overall"] == 3.7  # (22/6 + 4 + 3 + 4 + 4) / 5
    assert result["comments"] == []


def test_who_sees_the_results(client, people, results, round_id):
    for code in ("EMP1", "HOD1", "admin"):
        assert [r["assignment"]["id"] for r in results(code)] == [people["class"]]
    for code in ("EMP2", "HOD2"):
        assert results(code) == []
    url = f"/feedback/rounds/{round_id}/results"
    assert client.get(url, headers=people["headers"]["S1"]).status_code == 403
    assert client.get("/feedback/rounds", headers=people["headers"]["S1"]).status_code == 403
    assert client.get("/feedback/rounds/999/results").status_code == 404


# --- Rounds ---


def test_one_round_per_term(add_round):
    assert add_round().status_code == 201
    assert add_round().status_code == 409
    assert add_round(odd_semesters=False).status_code == 201


def test_round_dates(admin, add_round, round_id, close):
    url = f"/feedback/rounds/{round_id}"
    assert add_round(odd_semesters=False, closes_on=day(-1), opens_on=day(-2)).status_code == 409
    assert add_round(odd_semesters=False, closes_on=day(-1)).status_code == 422
    assert admin.put(url, json={"opens_on": day(0), "closes_on": day(-1)}).status_code == 422
    assert admin.put(url, json={"opens_on": day(-3), "closes_on": day(-1)}).status_code == 409
    moved = admin.put(url, json={"opens_on": day(0), "closes_on": day(9)}).json()
    assert moved["closes_on"] == day(9)
    close()
    reopened = admin.put(url, json={"opens_on": day(0), "closes_on": day(9)})
    assert reopened.status_code == 409


def test_only_admin_changes_rounds(client, people, round_id):
    data = {"opens_on": day(0), "closes_on": day(9)}
    for code in ("EMP1", "HOD1", "S1"):
        headers = people["headers"][code]
        new = {**data, "academic_year": YEAR, "odd_semesters": False}
        assert client.post("/feedback/rounds", json=new, headers=headers).status_code == 403
        url = f"/feedback/rounds/{round_id}"
        assert client.put(url, json=data, headers=headers).status_code == 403
        assert client.delete(url, headers=headers).status_code == 403


def test_delete_only_an_unused_round(admin, add_round, round_id, give):
    give()
    assert admin.delete(f"/feedback/rounds/{round_id}").status_code == 409
    unused = add_round(odd_semesters=False).json()["id"]
    assert admin.delete(f"/feedback/rounds/{unused}").status_code == 204


def test_student_with_feedback_stays_in_the_class(admin, people, give):
    give()
    detail = admin.get(f"/assignments/{people['class']}").json()
    enrollment = next(s for s in detail["students"] if s["roll_number"] == "S1")
    response = admin.delete(f"/enrollments/{enrollment['enrollment_id']}")
    assert response.status_code == 409
    assert "feedback" in response.json()["detail"]

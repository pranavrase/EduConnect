from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.academic import current_academic_year
from app.config import Settings, settings

YEAR = current_academic_year()


@pytest.fixture
def plan(admin, college, add_faculty, add_student, add_class, as_user):
    """BCA semester 1: section A has two classes with two teachers, section B has one."""
    semester = admin.get(f"/courses/{college['BCA']}").json()["semesters"][0]["id"]
    second = admin.post(
        "/subjects",
        json={"semester_id": semester, "name": "Maths", "code": "M1", "credits": 4},
    ).json()["id"]
    other = admin.post("/departments", json={"name": "Management", "code": "MGMT"}).json()["id"]
    one, two = add_faculty("EMP1").json()["id"], add_faculty("EMP2").json()["id"]
    add_faculty("HOD1", role="hod")
    add_faculty("HOD2", role="hod", department_id=other)
    add_student("IN1")
    add_student("OUT1", section="B")
    classes = {
        "c_a": add_class(one, academic_year=YEAR).json()["id"],
        "maths_a": add_class(two, academic_year=YEAR, subject_id=second).json()["id"],
        "c_b": add_class(one, academic_year=YEAR, section="B").json()["id"],
        "maths_b": add_class(two, academic_year=YEAR, section="B", subject_id=second).json()["id"],
    }
    admin.post(f"/assignments/{classes['c_a']}/enroll-section")
    return {
        **classes, "semester": semester, "teachers": (one, two),
        "headers": {
            code: as_user(f"{code}@college.demo")
            for code in ("EMP1", "EMP2", "HOD1", "HOD2", "IN1", "OUT1")
        },
    }


def add(client, assignment_id, weekday=1, period=1, headers=None, **changes):
    data = {"assignment_id": assignment_id, "weekday": weekday, "period": period, **changes}
    return client.post("/timetable/slots", json=data, headers=headers)


def test_add_and_remove(admin, plan):
    slot = add(admin, plan["c_a"], room=" lab 1 ")
    assert slot.status_code == 201
    assert slot.json()["room"] == "LAB 1"
    assert slot.json()["assignment"]["subject"]["name"] == "C Language"
    url = f"/timetable/slots/{slot.json()['id']}"
    assert admin.delete(url).status_code == 204
    assert admin.delete(url).status_code == 404
    assert add(admin, plan["c_a"]).status_code == 201


def test_change_a_slot(admin, plan):
    slot = add(admin, plan["c_a"], room="101").json()["id"]
    url = f"/timetable/slots/{slot}"

    def change(class_="c_a", weekday=1, period=1, **changes):
        data = {"assignment_id": plan[class_], "weekday": weekday, "period": period, **changes}
        return admin.put(url, json=data)

    # Its own time and room do not clash with itself.
    assert change(room="101").status_code == 200
    changed = change("maths_a", weekday=3, period=2, room=" lab 1 ").json()
    assert (changed["id"], changed["weekday"], changed["period"]) == (slot, 3, 2)
    assert (changed["room"], changed["assignment"]["subject"]["name"]) == ("LAB 1", "Maths")
    assert change().json()["room"] is None

    # Another section with the same teacher, and another class in the same section
    add(admin, plan["c_b"], period=2, room="102")
    add(admin, plan["maths_a"], period=3)
    assert change(period=2).json()["detail"] == (
        "Teacher EMP1 already teaches C Language (BCA B) at this time"
    )
    assert change("maths_a", period=2, room="102").json()["detail"] == (
        "Room 102 is used by C Language (BCA B) at this time"
    )
    assert change(period=3).json()["detail"] == "This section already has Maths at this time"
    assert change(period=len(settings.period_times) + 1).status_code == 409
    # A refused change leaves the slot as it was.
    week = admin.get(f"/timetable/sections/{plan['semester']}/A").json()["slots"]
    assert [(s["id"], s["period"]) for s in week][0] == (slot, 1)

    admin.delete(url)
    assert change().status_code == 404


def test_a_section_has_one_class_at_a_time(admin, plan):
    add(admin, plan["c_a"])
    for class_id in (plan["maths_a"], plan["c_a"]):
        response = add(admin, class_id)
        assert response.status_code == 409
        assert response.json()["detail"] == "This section already has C Language at this time"
    assert add(admin, plan["maths_a"], period=2).status_code == 201
    assert add(admin, plan["maths_a"], weekday=2).status_code == 201


def test_a_teacher_has_one_class_at_a_time(admin, plan):
    add(admin, plan["c_a"])
    response = add(admin, plan["c_b"])
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Teacher EMP1 already teaches C Language (BCA A) at this time"
    )
    assert add(admin, plan["maths_b"]).status_code == 201


def test_a_room_has_one_class_at_a_time(admin, plan):
    add(admin, plan["c_a"], room="101")
    response = add(admin, plan["maths_b"], room="101")
    assert response.status_code == 409
    assert response.json()["detail"] == "Room 101 is used by C Language (BCA A) at this time"
    assert add(admin, plan["maths_b"], room="102").status_code == 201


def test_two_classes_without_a_room_do_not_clash(admin, plan):
    assert add(admin, plan["c_a"]).status_code == 201
    assert add(admin, plan["maths_b"]).status_code == 201


def test_a_new_teacher_must_be_free(admin, plan):
    one, two = plan["teachers"]
    add(admin, plan["c_a"])
    add(admin, plan["maths_b"])
    url = f"/assignments/{plan['c_a']}"
    assert admin.put(url, json={"faculty_id": two}).status_code == 409
    assert admin.get(url).json()["teacher"]["id"] == one
    assert admin.put(url, json={"faculty_id": one}).status_code == 200  # no change is fine
    assert admin.put(f"/assignments/{plan['maths_a']}", json={"faculty_id": one}).status_code == 200


@pytest.mark.parametrize("changes", [{"weekday": 7}, {"weekday": 0}, {"period": 11}, {"room": ""}])
def test_impossible_slots_are_refused(admin, plan, changes):
    assert add(admin, plan["c_a"], **changes).status_code == 422


def test_period_after_the_college_day(admin, plan):
    last = len(settings.period_times)
    assert add(admin, plan["c_a"], period=last).status_code == 201
    assert add(admin, plan["c_a"], period=last + 1).status_code == 409


def test_only_classes_of_this_year(admin, plan, add_class):
    old = add_class(plan["teachers"][0], academic_year="2020-21").json()["id"]
    assert add(admin, old).status_code == 409
    assert add(admin, 999_999).status_code == 404


def test_only_the_admin_changes_the_timetable(admin, client, plan):
    slot = add(admin, plan["c_a"]).json()["id"]
    for headers in plan["headers"].values():
        assert add(client, plan["c_a"], period=2, headers=headers).status_code == 403
        assert client.delete(f"/timetable/slots/{slot}", headers=headers).status_code == 403
        data = {"assignment_id": plan["c_a"], "weekday": 1, "period": 2}
        response = client.put(f"/timetable/slots/{slot}", json=data, headers=headers)
        assert response.status_code == 403


def test_everyone_sees_their_own_week(admin, client, plan):
    add(admin, plan["c_a"], weekday=2, period=2)
    add(admin, plan["c_a"], weekday=1, period=3)
    add(admin, plan["maths_a"], weekday=1, period=1)

    def week(code):
        data = client.get("/timetable/my", headers=plan["headers"][code]).json()
        return [(s["weekday"], s["period"]) for s in data["slots"]]

    assert week("EMP1") == week("IN1") == [(1, 3), (2, 2)]
    assert week("EMP2") == [(1, 1)]
    assert week("OUT1") == week("HOD1") == []
    assert admin.get("/timetable/my").status_code == 403


def test_sections_of_admin_and_hod(admin, client, plan):
    add(admin, plan["c_a"])
    headers = plan["headers"]

    def semesters(code=None):
        rows = client.get("/timetable/semesters", headers=code and headers[code]).json()
        return [(r["course"]["code"], r["number"], r["sections"]) for r in rows]

    # Semesters without classes are listed too.
    everything = [("BBA", 1, []), ("BBA", 2, []), ("BCA", 1, ["A", "B"]), ("BCA", 2, [])]
    rows = admin.get("/timetable/semesters").json()
    assert [(r["course"]["code"], r["number"], r["sections"]) for r in rows] == everything
    assert rows[0]["department"]["name"] == "Computer Science"
    assert semesters("HOD1") == everything
    assert semesters("HOD2") == []

    url = f"/timetable/sections/{plan['semester']}/a"
    data = client.get(url, headers=headers["HOD1"]).json()
    assert (len(data["slots"]), len(data["classes"])) == (1, 2)
    assert data["periods"][0] == {"number": 1, "starts": "09:00", "ends": "09:50"}
    assert client.get(url, headers=headers["HOD2"]).status_code == 404
    for code in ("EMP1", "IN1"):
        assert client.get(url, headers=headers[code]).status_code == 403
        assert client.get("/timetable/semesters", headers=headers[code]).status_code == 403


def test_a_day_shows_whether_attendance_was_taken(admin, client, plan):
    monday = date.today() - timedelta(days=date.today().weekday())
    add(admin, plan["c_a"], period=1)
    add(admin, plan["c_a"], period=2)

    def day(code, on=monday):
        return client.get(f"/timetable/day?on={on}", headers=plan["headers"][code]).json()

    assert [(s["period"], s["session_id"]) for s in day("EMP1")] == [(1, None), (2, None)]
    assert [s["present"] for s in day("IN1")] == [None, None]
    assert (day("IN1")[1]["starts"], day("IN1")[1]["ends"]) == ("09:50", "10:40")

    student = admin.get(f"/assignments/{plan['c_a']}").json()["students"][0]
    session = admin.post(
        f"/assignments/{plan['c_a']}/sessions",
        json={
            "date": str(monday), "period": 2,
            "records": [{"enrollment_id": student["enrollment_id"], "present": False}],
        },
    ).json()["id"]
    assert [s["session_id"] for s in day("EMP1")] == [None, session]
    assert [s["present"] for s in day("IN1")] == [None, False]
    assert all(s["session_id"] is None for s in day("IN1"))  # not for students
    assert day("EMP2") == day("OUT1") == []
    assert day("EMP1", monday + timedelta(days=1)) == []
    assert day("EMP1", monday + timedelta(days=6)) == []  # Sunday


def test_day_needs_a_real_date(client, plan):
    for query in ("", "?on=2026-02-30"):
        response = client.get(f"/timetable/day{query}", headers=plan["headers"]["EMP1"])
        assert response.status_code == 422


def test_deleting_a_class_frees_its_time(admin, plan):
    add(admin, plan["maths_a"])
    assert admin.delete(f"/assignments/{plan['maths_a']}").status_code == 204
    assert add(admin, plan["c_a"]).status_code == 201


@pytest.mark.parametrize(
    "times",
    [[], ["9:00-10:00"], ["10:00-09:00"], ["09:00-10:00", "09:30-10:30"], ["09:00-10:00"] * 2],
)
def test_wrong_period_times_stop_the_app(times):
    with pytest.raises(ValidationError):
        Settings(period_times=times)


def test_login_is_required(client):
    for path in ("my", "day?on=2026-12-28", "semesters", "sections/1/A"):
        assert client.get(f"/timetable/{path}").status_code == 401

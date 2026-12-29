from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import update

from app.academic import current_academic_year
from app.grading import Component
from app.models import Enrollment, Exam, Mark, SubjectAssignment

YEAR = current_academic_year()
PAST_YEAR = "2020-21"
TODAY = date.today()


def day(offset: int) -> str:
    return str(TODAY + timedelta(days=offset))


@pytest.fixture
def world(admin, college, add_faculty, add_student, add_class, as_user, db):
    """Student S1 takes C1 and M1 (semester 1) this year and failed B1 (semester 2)."""
    semesters = admin.get(f"/courses/{college['BCA']}").json()["semesters"]

    def subject(semester, code):
        data = {"semester_id": semester["id"], "name": f"Subject {code}", "code": code,
                "credits": 4}
        return admin.post("/subjects", json=data).json()["id"]

    subjects = {
        "C1": college["subject"],
        "M1": subject(semesters[0], "M1"),
        "B1": subject(semesters[1], "B1"),
        "B2": subject(semesters[1], "B2"),
    }
    teacher = add_faculty("EMP1").json()["id"]
    other = admin.post("/departments", json={"name": "Management", "code": "MGMT"}).json()["id"]
    add_faculty("HOD1", role="hod")
    add_faculty("HOD2", role="hod", department_id=other)
    students = {code: add_student(code).json()["id"] for code in ("S1", "S2")}

    def join(code, student, year=YEAR, total=None):
        """Put a student in a class. With a total, its results are published."""
        existing = [
            c["id"] for c in admin.get("/assignments").json()
            if c["subject"]["id"] == subjects[code] and c["academic_year"] == year
        ]
        class_id = existing[0] if existing else add_class(
            teacher, subject_id=subjects[code], academic_year=year
        ).json()["id"]
        enrollment = Enrollment(assignment_id=class_id, student_id=students[student])
        db.add(enrollment)
        db.flush()
        if total is not None:
            db.add_all(
                Mark(enrollment_id=enrollment.id, component=c,
                     score=Decimal(total if c == Component.END_SEM else 0))
                for c in Component
            )
            db.execute(update(SubjectAssignment).where(SubjectAssignment.id == class_id)
                       .values(results_published=True))
        db.commit()
        return class_id, enrollment.id

    classes = {"C1": join("C1", "S1"), "M1": join("M1", "S1")}
    join("B1", "S1", PAST_YEAR, total=20)
    join("C1", "S2")
    headers = {
        code: as_user(f"{code}@college.demo") for code in ("EMP1", "HOD1", "HOD2", "S1", "S2")
    }
    return {"subjects": subjects, "join": join, "classes": classes, "students": students,
            "headers": headers}


@pytest.fixture
def add_exam(admin, world):
    def _add(name="Winter", opens=-1, closes=1, year=YEAR):
        return admin.post("/exams", json={
            "name": name, "academic_year": year, "opens_on": day(opens), "closes_on": day(closes),
        })

    return _add


@pytest.fixture
def add_paper(admin, world):
    def _add(exam_id, code, offset, start="10:00", end="13:00"):
        return admin.post(f"/exams/{exam_id}/papers", json={
            "subject_id": world["subjects"][code], "date": day(offset),
            "starts_at": start, "ends_at": end,
        })

    return _add


@pytest.fixture
def exam(add_exam, add_paper):
    """An open exam with three papers on three days"""
    exam_id = add_exam().json()["id"]
    papers = {
        code: add_paper(exam_id, code, offset).json()["id"]
        for code, offset in (("C1", 5), ("M1", 6), ("B1", 7))
    }
    return {"id": exam_id, "papers": papers}


@pytest.fixture
def send(client, world, exam):
    def _send(backlogs=(), student="S1", exam_id=None):
        return client.put(
            f"/my/exams/{exam_id or exam['id']}/form",
            json={"backlog_paper_ids": [exam["papers"][code] for code in backlogs]},
            headers=world["headers"][student],
        )

    return _send


@pytest.fixture
def close(db, exam):
    """Let the form's days pass."""

    def _close():
        db.execute(update(Exam).where(Exam.id == exam["id"])
                   .values(opens_on=TODAY - timedelta(days=9), closes_on=TODAY - timedelta(days=1)))
        db.commit()

    return _close


def chosen(my_exam):
    return {p["subject"]["code"]: p["backlog"] for p in my_exam["papers"] if p["chosen"]}


# --- Exams and papers ---


def test_create_change_and_delete_an_exam(admin, add_exam):
    exam = add_exam()
    assert exam.status_code == 201
    assert (exam.json()["state"], exam.json()["released"]) == ("open", False)
    assert add_exam().status_code == 409
    assert add_exam("Summer", opens=2, closes=1).status_code == 422
    url = f"/exams/{exam.json()['id']}"
    data = {"name": "Winter exam", "opens_on": day(1), "closes_on": day(3)}
    assert admin.put(url, json=data).json()["state"] == "upcoming"
    assert admin.delete(url).status_code == 204
    assert admin.get(url).status_code == 404


def test_papers_come_after_the_form_closes(admin, exam, add_paper):
    assert add_paper(exam["id"], "B2", 1).status_code == 409
    assert add_paper(exam["id"], "B2", 9, "10:00", "10:00").status_code == 422
    assert add_paper(exam["id"], "B2", 9, "10:00Z", "11:00Z").status_code == 422
    assert add_paper(exam["id"], "B2", 900).status_code == 409  # mistyped year
    assert add_paper(exam["id"], "C1", 9).status_code == 409  # already has a paper
    data = {"name": "Winter", "opens_on": day(-1), "closes_on": day(5)}
    assert admin.put(f"/exams/{exam['id']}", json=data).status_code == 409


def test_papers_of_one_semester_do_not_overlap(admin, exam, add_paper):
    response = add_paper(exam["id"], "B2", 7, "12:59", "14:00")
    assert response.status_code == 409
    assert response.json()["detail"] == "Subject B1 of the same semester is at this time"
    assert add_paper(exam["id"], "B2", 7, "13:00", "14:00").status_code == 201
    move = {"date": day(7), "starts_at": "10:00", "ends_at": "13:00"}
    # Semester 1 beside semester 2 is fine while nobody writes both.
    assert admin.put(f"/exam-papers/{exam['papers']['C1']}", json=move).status_code == 200


def test_paper_does_not_move_onto_another_paper_of_a_student(admin, exam, send):
    send(["B1"])
    move = {"date": day(7), "starts_at": "09:00", "ends_at": "10:30"}
    response = admin.put(f"/exam-papers/{exam['papers']['C1']}", json=move)
    assert response.status_code == 409
    assert response.json()["detail"] == "Some students also write Subject B1 at this time"
    send([])  # without the backlog it is possible
    assert admin.put(f"/exam-papers/{exam['papers']['C1']}", json=move).status_code == 200


def test_papers_in_forms_are_kept(admin, exam, send, add_paper):
    send()
    assert admin.delete(f"/exam-papers/{exam['papers']['C1']}").status_code == 409
    assert admin.delete(f"/exam-papers/{exam['papers']['B1']}").status_code == 204
    assert admin.delete(f"/exams/{exam['id']}").status_code == 409


def test_no_new_paper_after_its_students_applied(admin, exam, send, add_paper):
    admin.delete(f"/exam-papers/{exam['papers']['M1']}")
    form = send().json()["form"]["id"]
    assert add_paper(exam["id"], "M1", 6).status_code == 409
    assert add_paper(exam["id"], "B2", 8).status_code == 201  # not theirs
    admin.post(f"/exam-forms/{form}/reject", json={"reason": "New paper"})
    assert add_paper(exam["id"], "M1", 6).status_code == 201
    assert set(chosen(send().json())) == {"C1", "M1"}


# --- Forms ---


def test_regular_papers_are_included_and_backlogs_chosen(client, world, exam, send):
    mine = client.get("/my/exams", headers=world["headers"]["S1"]).json()
    papers = [(p["subject"]["code"], p["backlog"], p["chosen"]) for p in mine[0]["papers"]]
    assert papers == [("C1", False, False), ("M1", False, False), ("B1", True, False)]
    assert (mine[0]["form"], mine[0]["can_apply"], mine[0]["issues"]) == (None, True, [])

    assert chosen(send().json()) == {"C1": False, "M1": False}
    assert chosen(send(["B1"]).json()) == {"C1": False, "M1": False, "B1": True}
    assert chosen(send(["B1"]).json()) == {"C1": False, "M1": False, "B1": True}
    assert chosen(send([]).json()) == {"C1": False, "M1": False}


def test_students_cannot_choose_other_papers(exam, send, world, client):
    assert send(["C1"]).status_code == 409  # regular, not a backlog
    assert send(["B1"], student="S2").status_code == 409  # S2 never failed it
    assert chosen(send(student="S2").json()) == {"C1": False}
    assert send(exam_id=999_999).status_code == 404


def test_backlog_ends_when_the_subject_is_passed(client, world, exam, send):
    world["join"]("B1", "S1", "2021-22", total=30)  # failed again
    assert send(["B1"]).status_code == 200
    world["join"]("B1", "S1", "2022-23", total=50)
    assert send(["B1"]).status_code == 409
    assert set(chosen(send().json())) == {"C1", "M1"}


def test_unpublished_marks_are_not_revealed(client, world, exam, db):
    """A failed subject becomes a backlog only once the student may know."""
    class_id, enrollment = world["join"]("B2", "S2", PAST_YEAR, total=10)
    db.execute(update(SubjectAssignment).where(SubjectAssignment.id == class_id)
               .values(results_published=False))
    db.commit()
    mine = client.get("/my/exams", headers=world["headers"]["S2"]).json()
    assert [p["subject"]["code"] for p in mine[0]["papers"]] == ["C1"]


def test_form_only_on_its_days(client, world, exam, send, close, add_exam, add_paper):
    later = add_exam("Later", opens=1, closes=2).json()["id"]
    add_paper(later, "C1", 9)
    assert send(exam_id=later).status_code == 409
    close()
    assert send().status_code == 409
    mine = client.get("/my/exams", headers=world["headers"]["S1"]).json()
    assert {m["exam"]["name"]: m["can_apply"] for m in mine} == {"Later": False, "Winter": False}


def test_clashing_backlog_is_refused(admin, exam, send):
    move = {"date": day(5), "starts_at": "10:00", "ends_at": "13:00"}
    assert admin.put(f"/exam-papers/{exam['papers']['B1']}", json=move).status_code == 200
    response = send(["B1"])
    assert response.status_code == 409
    assert "at the same time" in response.json()["detail"]
    assert send().status_code == 200


# --- Approval ---


def approve(admin, form, reason=None):
    return admin.post(f"/exam-forms/{form}/approve", json={"exemption_reason": reason})


def test_approve_locks_the_form(admin, exam, send):
    form = send().json()["form"]["id"]
    approved = approve(admin, form, "Not needed").json()
    assert (approved["status"], approved["exemption_reason"]) == ("approved", None)
    assert approve(admin, form).status_code == 409
    assert send(["B1"]).status_code == 409


def test_reject_and_send_again(admin, exam, send):
    form = send().json()["form"]["id"]
    url = f"/exam-forms/{form}/reject"
    assert admin.post(url, json={"reason": " "}).status_code == 422
    assert admin.post(url, json={"reason": "Add your backlog"}).status_code == 200
    assert admin.post(url, json={"reason": "Again"}).status_code == 409
    again = send(["B1"]).json()["form"]
    assert (again["id"], again["status"], again["reject_reason"]) == (form, "submitted", None)


def test_low_attendance_needs_an_exemption(client, admin, world, exam, send):
    class_id, enrollment = world["classes"]["C1"]
    students = admin.get(f"/assignments/{class_id}").json()["students"]
    admin.post(f"/assignments/{class_id}/sessions", json={
        "date": day(0), "period": 1,
        "records": [
            {"enrollment_id": s["enrollment_id"], "present": s["enrollment_id"] != enrollment}
            for s in students
        ],
    })
    issue = "Attendance in C Language is 0.0%, below 75%"
    mine = send().json()
    assert mine["issues"] == [issue]
    assert send(student="S2").json()["issues"] == []
    form = mine["form"]["id"]
    refused = approve(admin, form)
    assert refused.status_code == 409
    assert issue in refused.json()["detail"]
    approved = approve(admin, form, "Was in hospital").json()
    assert (approved["exemption_reason"], approved["issues"]) == ("Was in hospital", [issue])


def test_overdue_fees_need_an_exemption(admin, college, world, exam, send):
    def charge(semester, due):
        fee = admin.post("/fees", json={
            "course_id": college["BCA"], "semester_number": semester, "academic_year": YEAR,
            "amount": "45000", "due_date": day(due),
        }).json()["id"]
        admin.post(f"/fees/{fee}/charge")
        return admin.get(f"/fees/{fee}").json()["students"][0]["id"]

    student_fee = charge(1, -1)
    assert send().json()["issues"] == ["Overdue fees: Rs. 45,000.00"]
    form = send().json()["form"]["id"]
    assert approve(admin, form).status_code == 409
    admin.post(f"/student-fees/{student_fee}/payments", json={
        "amount": "45000", "method": "cash", "paid_on": day(0),
    })
    assert send().json()["issues"] == []
    assert approve(admin, form).status_code == 200


# --- Hall tickets ---


def test_hall_ticket(client, admin, world, exam, send, close):
    form = send(["B1"]).json()["form"]
    second = send(student="S2").json()["form"]["id"]
    approve(admin, form["id"])
    url, release = f"/exam-forms/{form['id']}/hall-ticket", f"/exams/{exam['id']}/release"
    headers = world["headers"]
    assert client.get(url, headers=headers["S1"]).status_code == 409
    assert admin.post(release).status_code == 409  # the form is still open
    close()
    assert admin.post(release).json()["released"] is True
    ticket = client.get(url, headers=headers["S1"])
    assert ticket.content.startswith(b"%PDF-")
    assert form["number"] in ticket.headers["content-disposition"]
    assert admin.get(url).status_code == 200
    for code in ("S2", "EMP1", "HOD1"):
        assert client.get(url, headers=headers[code]).status_code == 404
    # S2's form was never approved.
    ticket = client.get(f"/exam-forms/{second}/hall-ticket", headers=headers["S2"])
    assert ticket.status_code == 409
    mine = client.get("/my/exams", headers=headers["S1"]).json()[0]
    assert mine["can_download"] is True


def test_released_exam_is_fixed(client, admin, world, exam, send, close, add_paper):
    form = send().json()["form"]["id"]
    approve(admin, form)
    close()
    admin.post(f"/exams/{exam['id']}/release")
    paper = f"/exam-papers/{exam['papers']['C1']}"
    move = {"date": day(9), "starts_at": "10:00", "ends_at": "13:00"}
    change = {"name": "Winter", "opens_on": day(-3), "closes_on": day(-1)}
    reject = f"/exam-forms/{form}/reject"
    assert admin.put(paper, json=move).status_code == 409
    assert admin.delete(paper).status_code == 409
    assert add_paper(exam["id"], "B2", 9).status_code == 409
    assert admin.put(f"/exams/{exam['id']}", json=change).status_code == 409
    assert admin.post(reject, json={"reason": "Mistake"}).status_code == 409

    assert admin.post(f"/exams/{exam['id']}/take-back").json()["released"] is False
    ticket = client.get(f"/exam-forms/{form}/hall-ticket", headers=world["headers"]["S1"])
    assert ticket.status_code == 409
    assert admin.put(paper, json=move).status_code == 200


def test_hall_ticket_with_long_names(client, admin, college, add_student, world, exam, close,
                                     as_user, db):
    long_name = "Śrī " + "Venkatanarasimharajuvaripeta " * 3
    world["students"]["S3"] = add_student("S3", full_name=long_name).json()["id"]
    world["join"]("C1", "S3")
    headers = as_user("s3@college.demo")
    form = client.put(f"/my/exams/{exam['id']}/form", json={}, headers=headers).json()["form"]
    approve(admin, form["id"])
    close()
    admin.post(f"/exams/{exam['id']}/release")
    response = client.get(f"/exam-forms/{form['id']}/hall-ticket", headers=headers)
    assert response.content.startswith(b"%PDF-")


# --- Who sees what ---


def test_admin_list_and_detail(admin, exam, send):
    form = send(["B1"]).json()["form"]["id"]
    send(student="S2")
    approve(admin, form)
    listed = admin.get("/exams").json()[0]
    assert (listed["paper_count"], listed["submitted"], listed["approved"]) == (3, 1, 1)
    detail = admin.get(f"/exams/{exam['id']}").json()
    assert [f["student"]["roll_number"] for f in detail["forms"]] == ["S1", "S2"]
    assert detail["forms"][0]["subjects"] == ["C Language", "Subject M1"]
    assert detail["forms"][0]["backlogs"] == ["Subject B1"]


def test_teachers_see_the_papers_of_their_department(client, world, exam):
    for code, count in (("EMP1", 3), ("HOD1", 3)):
        timetables = client.get("/exams/timetable", headers=world["headers"][code]).json()
        assert [len(t["papers"]) for t in timetables] == [count]
    assert client.get("/exams/timetable", headers=world["headers"]["HOD2"]).json() == []


def test_roles(client, admin, world, exam, send):
    form = send().json()["form"]["id"]
    for code in ("EMP1", "HOD1", "S1"):
        headers = world["headers"][code]
        for method, path in (
            ("get", "/exams"), ("get", f"/exams/{exam['id']}"), ("post", "/exams"),
            ("put", f"/exams/{exam['id']}"), ("delete", f"/exams/{exam['id']}"),
            ("post", f"/exams/{exam['id']}/release"), ("post", f"/exams/{exam['id']}/take-back"),
            ("post", f"/exams/{exam['id']}/papers"),
            ("delete", f"/exam-papers/{exam['papers']['C1']}"),
            ("post", f"/exam-forms/{form}/approve"), ("post", f"/exam-forms/{form}/reject"),
        ):
            assert getattr(client, method)(path, headers=headers).status_code == 403, path
    assert admin.get("/my/exams").status_code == 403
    assert admin.get("/exams/timetable").status_code == 403


def test_login_is_required(client):
    for path in ("/exams", "/exams/timetable", "/my/exams", "/exam-forms/1/hall-ticket"):
        assert client.get(path).status_code == 401

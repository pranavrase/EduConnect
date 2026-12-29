from datetime import date, timedelta

import pytest

from app.academic import year_dates

TODAY = date.today()


def day(offset):
    return str(TODAY + timedelta(days=offset))


@pytest.fixture
def add(admin):
    def _add(title="Holiday", kind="holiday", starts_on=day(0), ends_on=day(0)):
        data = {"title": title, "kind": kind, "starts_on": starts_on, "ends_on": ends_on}
        return admin.post("/calendar", json=data)

    return _add


def test_year_dates():
    assert year_dates("2027-28") == (date(2027, 7, 1), date(2028, 6, 30))


def test_admin_keeps_the_calendar(admin, add):
    event = add().json()
    changed = {**event, "title": "Tech fest", "kind": "event", "ends_on": day(2)}
    assert admin.put(f"/calendar/{event['id']}", json=changed).json() == changed
    assert admin.delete(f"/calendar/{event['id']}").status_code == 204
    assert admin.delete(f"/calendar/{event['id']}").status_code == 404
    assert admin.put(f"/calendar/{event['id']}", json=changed).status_code == 404


@pytest.mark.parametrize("role", ["hod", "faculty", "student"])
def test_others_only_read(client, login, add, role):
    event = add().json()
    headers = login(role)
    assert client.get("/calendar/upcoming", headers=headers).json() == [event]
    assert client.post("/calendar", json=event, headers=headers).status_code == 403
    url = f"/calendar/{event['id']}"
    assert client.put(url, json=event, headers=headers).status_code == 403
    assert client.delete(url, headers=headers).status_code == 403


def test_calendar_needs_login(client):
    assert client.get("/calendar").status_code == 401
    assert client.get("/calendar/upcoming").status_code == 401


def test_a_year_has_its_events_in_order(admin, add):
    add("Too early", starts_on="2027-06-30", ends_on="2027-06-30")
    add("Last day", starts_on="2028-06-30", ends_on="2028-06-30")
    add("First day", starts_on="2027-07-01", ends_on="2027-07-01")
    add("Over the end", starts_on="2028-06-29", ends_on="2028-07-02")
    add("Too late", starts_on="2028-07-01", ends_on="2028-07-01")
    titles = [e["title"] for e in admin.get("/calendar?year=2027-28").json()]
    assert titles == ["First day", "Over the end", "Last day"]
    assert admin.get("/calendar?year=2027-29").status_code == 422


def test_upcoming_has_what_is_still_on(admin, add):
    add("Over", starts_on=day(-3), ends_on=day(-1))
    add("Still on", starts_on=day(-3), ends_on=day(0))
    for number in range(1, 7):
        add(f"Day {number}", starts_on=day(number), ends_on=day(number))
    titles = [e["title"] for e in admin.get("/calendar/upcoming").json()]
    assert titles == ["Still on", "Day 1", "Day 2", "Day 3", "Day 4"]


@pytest.mark.parametrize(
    "changes",
    [{"ends_on": day(-1)}, {"ends_on": day(400)}, {"kind": "party"}, {"title": " "}],
)
def test_wrong_events_are_refused(add, changes):
    assert add(**changes).status_code == 422

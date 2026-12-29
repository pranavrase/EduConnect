import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import Role, User
from app.security import hash_password

PASSWORD = "test-password-123"


@pytest.fixture(scope="session")
def engine():
    url = settings.test_database_url
    # These tests delete all tables, so never let them near the main database.
    assert url and "test" in make_url(url).database, "TEST_DATABASE_URL must be a test database"
    engine = create_engine(url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db(engine):
    """Each test runs in a transaction that is undone afterwards."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(db):
    def fresh_db():
        db.expire_all()  # like a real request, start with nothing cached
        yield db

    app.dependency_overrides[get_db] = fresh_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def users(db):
    hashed = hash_password(PASSWORD)
    created = {
        role.value: User(
            email=f"{role.value}@college.demo",
            full_name=role.value.title(),
            role=role,
            hashed_password=hashed,
        )
        for role in Role
    }
    db.add_all(created.values())
    db.commit()
    return created


@pytest.fixture
def login(client, users):
    def _login(role: str) -> dict[str, str]:
        response = client.post(
            "/auth/login", data={"username": users[role].email, "password": PASSWORD}
        )
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _login


@pytest.fixture
def admin(client, login):
    """The test client, logged in as admin."""
    client.headers.update(login("admin"))
    return client


@pytest.fixture
def college(admin):
    """CSE department with BCA (2 semesters) and one semester 1 subject, plus BBA."""
    department = admin.post("/departments", json={"name": "Computer Science", "code": "CSE"}).json()
    courses = {}
    for code in ("BCA", "BBA"):
        data = {
            "department_id": department["id"], "name": f"Course {code}",
            "code": code, "semester_count": 2,
        }
        courses[code] = admin.post("/courses", json=data).json()["id"]
    semester = admin.get(f"/courses/{courses['BCA']}").json()["semesters"][0]
    subject = admin.post(
        "/subjects",
        json={"semester_id": semester["id"], "name": "C Language", "code": "C1", "credits": 4},
    ).json()
    return {"department": department["id"], "subject": subject["id"], **courses}


@pytest.fixture
def add_faculty(admin, college):
    def _add(code="EMP1", **changes):
        data = {
            "full_name": f"Teacher {code}", "email": f"{code}@college.demo", "password": PASSWORD,
            "role": "faculty", "department_id": college["department"], "employee_code": code,
            **changes,
        }
        return admin.post("/faculty", json=data)

    return _add


@pytest.fixture
def add_student(admin, college):
    def _add(roll="BCA1", **changes):
        data = {
            "full_name": f"Student {roll}", "email": f"{roll}@college.demo", "password": PASSWORD,
            "roll_number": roll, "course_id": college["BCA"], "semester_number": 1,
            "section": "a", **changes,
        }
        return admin.post("/students", json=data)

    return _add


@pytest.fixture
def add_class(admin, college):
    def _add(faculty_id, **changes):
        data = {
            "subject_id": college["subject"], "faculty_id": faculty_id,
            "section": "A", "academic_year": "2026-27", **changes,
        }
        return admin.post("/assignments", json=data)

    return _add


@pytest.fixture
def as_user(client):
    """Return headers for any account created with PASSWORD."""

    def _as_user(email, password=PASSWORD):
        response = client.post("/auth/login", data={"username": email, "password": password})
        if response.status_code != 200:
            return None
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _as_user

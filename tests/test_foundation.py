import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base, build_engine, initialize
from app.main import create_app
from app.models import Assignment, Course, Enrollment, InstructorAssignment, Submission, User
from app.schemas import GradeUpdate, SubmissionCreate, SubmissionResponse
from app.seed import PASSWORD_KEYS, seed
from app.passwords import verify_password


def counts(engine):
    with Session(engine) as session:
        return [session.scalar(select(func.count()).select_from(model)) for model in
                [User, Course, Enrollment, InstructorAssignment, Assignment, Submission]]


def test_init_is_repeatable_and_empty(engine):
    initialize(engine)
    assert set(inspect(engine).get_table_names()) == set(Base.metadata.tables)
    assert counts(engine) == [0] * 6
    with engine.connect() as connection:
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1


def test_seed_is_repeatable_and_preserves_changes(seeded):
    assert counts(seeded) == [5, 2, 3, 2, 2, 3]
    with Session(seeded) as session:
        hashes = list(session.scalars(select(User.password_hash).order_by(User.id)))
        alice = session.scalar(select(User).where(User.username == "alice"))
        bob = session.scalar(select(User).where(User.username == "bob"))
        charlie = session.scalar(select(User).where(User.username == "charlie"))
        a = session.scalar(select(Course).where(Course.code == "COURSE-A"))
        b = session.scalar(select(Course).where(Course.code == "COURSE-B"))
        assert session.get(Enrollment, (alice.id, a.id))
        assert session.get(Enrollment, (bob.id, a.id))
        assert session.get(Enrollment, (charlie.id, b.id))
        assert not session.get(Enrollment, (charlie.id, a.id))
        for username, course in [("instructor_a", a), ("instructor_b", b)]:
            instructor = session.scalar(select(User).where(User.username == username))
            assert session.get(InstructorAssignment, (instructor.id, course.id))
        submission = session.scalar(select(Submission).where(Submission.student_id == alice.id))
        submission_id = submission.id
        submission.content = "A later edit"
        session.commit()
    seed(seeded)
    assert counts(seeded) == [5, 2, 3, 2, 2, 3]
    with Session(seeded) as session:
        assert list(session.scalars(select(User.password_hash).order_by(User.id))) == hashes
        assert session.get(Submission, submission_id).content == "A later edit"
        assert all(value.startswith("$argon2id$") for value in hashes)
        import os
        assert verify_password(hashes[0], os.environ["DEV_ALICE_PASSWORD"])


def test_missing_passwords_leave_no_records(engine, monkeypatch):
    for key in PASSWORD_KEYS.values():
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(ValueError, match="DEV_ALICE_PASSWORD"):
        seed(engine)
    assert counts(engine) == [0] * 6


def test_seed_refuses_production(engine, monkeypatch):
    monkeypatch.setenv("COURSEGUARD_ENV", "production")
    with pytest.raises(ValueError, match="disabled"):
        seed(engine)
    assert counts(engine) == [0] * 6


def test_duplicate_submission_rejected(seeded):
    with Session(seeded) as session:
        first = session.scalar(select(Submission))
        session.add(Submission(assignment_id=first.assignment_id,
                               student_id=first.student_id, content="Duplicate"))
        with pytest.raises(IntegrityError):
            session.commit()


@pytest.mark.parametrize("grade", [-1, 101, 99.5, "invalid"])
def test_database_rejects_invalid_grades(seeded, grade):
    with seeded.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(text("UPDATE submissions SET grade=:grade"), {"grade": grade})


@pytest.mark.parametrize("grade", [None, 0, 100])
def test_valid_grades_and_response_schema(seeded, grade):
    with Session(seeded) as session:
        submission = session.scalar(select(Submission))
        submission.grade = grade
        session.commit()
        assert SubmissionResponse.model_validate(submission).grade == grade


def test_foreign_key_and_role_checks(engine):
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(text("INSERT INTO enrollments VALUES (999, 999)"))
        with pytest.raises(IntegrityError):
            connection.execute(text(
                "INSERT INTO users (username,display_name,role,password_hash) "
                "VALUES ('invalid','Invalid','admin','unused')"
            ))


@pytest.mark.parametrize("grade", [-1, 101, 1.5, True, "90"])
def test_schema_rejects_invalid_grades(grade):
    with pytest.raises(ValidationError):
        GradeUpdate(grade=grade)


def test_client_cannot_supply_ownership():
    with pytest.raises(ValidationError):
        SubmissionCreate(content="Text", student_id=1)


def test_http_scaffold_and_documentation(seeded):
    import asyncio

    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(seeded)), base_url="http://test"
        ) as client:
            response = await client.get("/healthz")
            assert response.status_code == 200
            assert response.json() == {"status": "ok", "database": "ready", "milestone": 3}
            page = await client.get("/")
            assert page.status_code == 200
            assert "Sign in to your workspace" in page.text
            assert "Development example submitted" not in page.text
            assert "scrypt$" not in page.text
            assert page.headers["x-content-type-options"] == "nosniff"
            assert (await client.get("/static/style.css")).status_code == 200
            for slug in ["authorization-matrix", "findings", "case-study", "authentication"]:
                assert (await client.get(f"/documentation/{slug}")).status_code == 200
            for path in ["/submissions", "/users", "/documentation/unknown"]:
                assert (await client.get(path)).status_code == 404
            spec = (await client.get("/openapi.json")).json()
            assert "/api/me" in spec["paths"]

    asyncio.run(check())


def test_missing_database_has_explicit_status(tmp_path):
    import asyncio
    engine = build_engine(f"sqlite:///{tmp_path / 'not-initialized.db'}")

    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(engine)), base_url="http://test"
        ) as client:
            assert (await client.get("/healthz")).status_code == 503
            assert "Database not initialized" in (await client.get("/")).text

    try:
        asyncio.run(check())
    finally:
        engine.dispose()


def test_explicit_commands_are_repeatable(tmp_path):
    import os
    import secrets
    import subprocess
    import sys

    env = dict(os.environ)
    url = f"sqlite:///{tmp_path / 'commands.db'}"
    env["COURSEGUARD_DATABASE_URL"] = url
    env["COURSEGUARD_ENV"] = "development"
    for key in PASSWORD_KEYS.values():
        env[key] = secrets.token_urlsafe(24)
    for module in ["scripts.init_db", "scripts.init_db", "scripts.seed_dev", "scripts.seed_dev"]:
        result = subprocess.run(
            [sys.executable, "-m", module], env=env, capture_output=True, text=True,
            check=False, timeout=30,
        )
        assert result.returncode == 0, result.stderr
    engine = build_engine(url)
    try:
        assert counts(engine) == [5, 2, 3, 2, 2, 3]
    finally:
        engine.dispose()

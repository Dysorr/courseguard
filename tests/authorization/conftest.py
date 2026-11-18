"""Fresh SQLite/app/clock per case; explicit actors independent of seed_dev."""

import asyncio
from dataclasses import dataclass
from pathlib import Path
import re
import secrets

import pytest
from sqlalchemy.orm import Session

from app.config import Settings
from app.main import create_app
from app.models import Assignment, Course, Enrollment, InstructorAssignment, Submission, User
from app.passwords import hash_password
from tests.test_access import Browser
from .support import Actor, API


def pytest_collection_modifyitems(items):
    """Fail collection if any new case lacks a real matrix-row reference."""
    directory = Path(__file__).parent
    matrix = (directory.parents[1] / "docs/authorization-matrix.md").read_text(encoding="utf-8")
    rows = set(re.findall(r"\b(?:AUTH|COURSE|SUB|GRADE|PROP|RULE)-\d+\b", matrix))
    for item in items:
        if not item.path.is_relative_to(directory):
            continue
        markers = list(item.iter_markers("matrix"))
        references = {row for marker in markers for row in marker.args}
        if not references or not references <= rows:
            raise pytest.UsageError(f"{item.nodeid}: missing or invalid matrix rows {references}")


@pytest.fixture(scope="session")
def credentials():
    # Only immutable expensive hashes are shared. Every DB, app, cookie jar,
    # clock and limiter is fresh. Passwords stay in memory, not env or disk.
    result = {}
    for name in ("alice", "bob", "charlie", "instructor_a", "instructor_b"):
        password = secrets.token_urlsafe(32)
        result[name] = (password, hash_password(password))
    return result


@pytest.fixture
def actor_factory(engine, credentials):
    def create(identifier, username, display_name, role):
        password, stored = credentials[username]
        with Session(engine) as db, db.begin():
            db.add(User(id=identifier, username=username, display_name=display_name,
                        role=role, password_hash=stored))
        return Actor(identifier, username, role, password)
    return create


@pytest.fixture
def alice(actor_factory):
    return actor_factory(11, "alice", "Alice", "student")


@pytest.fixture
def bob(actor_factory):
    return actor_factory(22, "bob", "Bob", "student")


@pytest.fixture
def charlie(actor_factory):
    return actor_factory(33, "charlie", "Charlie", "student")


@pytest.fixture
def instructor_a(actor_factory):
    return actor_factory(41, "instructor_a", "Instructor A", "instructor")


@pytest.fixture
def instructor_b(actor_factory):
    return actor_factory(42, "instructor_b", "Instructor B", "instructor")


@dataclass
class World:
    engine: object
    app: object
    now: list
    actors: dict


@pytest.fixture
def world(engine, alice, bob, charlie, instructor_a, instructor_b):
    with Session(engine) as db, db.begin():
        db.add_all([
            Course(id=101, code="A", title="Course A"),
            Course(id=202, code="B", title="Course B"),
        ])
        db.flush()
        db.add_all([
            Enrollment(student_id=alice.id, course_id=101),
            Enrollment(student_id=bob.id, course_id=101),
            Enrollment(student_id=charlie.id, course_id=202),
            InstructorAssignment(instructor_id=instructor_a.id, course_id=101),
            InstructorAssignment(instructor_id=instructor_b.id, course_id=202),
        ])
        db.add_all([
            Assignment(id=identifier, course_id=course_id, title=title, description=title)
            for identifier, course_id, title in [
                (1001, 101, "A first"), (1002, 101, "A open"),
                (2001, 202, "B first"), (2002, 202, "B open"),
            ]
        ])
        db.flush()
        db.add_all([
            Submission(id=identifier, student_id=actor.id, assignment_id=assignment_id,
                       content=f"{actor.username} original", grade=None,
                       feedback=f"{actor.username} existing feedback")
            for identifier, actor, assignment_id in [
                (501, alice, 1001), (502, bob, 1001), (503, charlie, 2001),
            ]
        ])
    now = [1_800_000_000]
    app = create_app(engine, settings=Settings(local_http=False), clock=lambda: now[0])
    return World(engine, app, now, {
        actor.username: actor for actor in (alice, bob, charlie, instructor_a, instructor_b)
    })


@pytest.fixture
def clients(world):
    cache, opened = {}, []

    def create(actor, *, fresh=False):
        if not fresh and actor.username in cache:
            return cache[actor.username]
        browser = Browser(world.app)
        opened.append(browser)
        response = browser.login(actor.username, password=actor.password)
        assert response.status_code == 200, response.text
        assert response.json()["id"] == actor.id
        assert response.json()["role"] == actor.role
        api = API(browser, browser.csrf())
        cache[actor.username] = api
        return api

    yield create
    for browser in opened:
        asyncio.run(browser.client.aclose())


@pytest.fixture
def anonymous(world):
    browser = Browser(world.app)
    yield API(browser)
    asyncio.run(browser.client.aclose())


@pytest.fixture
def other_anonymous(world):
    browser = Browser(world.app)
    yield API(browser)
    asyncio.run(browser.client.aclose())

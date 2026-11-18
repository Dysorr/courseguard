"""Real HTTP clients and whole-database assertions; no policy mocks."""

from dataclasses import dataclass, field

from app.database import Base
from tests.test_access import Browser


@dataclass(frozen=True)
class Actor:
    id: int
    username: str
    role: str
    password: str = field(repr=False)


@dataclass
class API:
    browser: Browser
    proof: str | None = field(default=None, repr=False)

    def request(self, method, path, *, headers=None, **kwargs):
        return self.browser.request(method, path, headers=headers or {}, **kwargs)

    def mutate(self, method, path, **kwargs):
        return self.request(method, path, headers={"X-CSRF-Token": self.proof}, **kwargs)


def snapshot(engine):
    """Every row/column, including roles, ownership, hashes and memberships."""
    with engine.connect() as connection:
        return {
            table.name: tuple(tuple(row) for row in connection.execute(
                table.select().order_by(*table.primary_key.columns)
            ))
            for table in Base.metadata.sorted_tables
        }


def denied(world, api, method, path, status, *, headers=None, **kwargs):
    """Only append-only, non-success audit rows may change on rejection."""
    if headers is None:
        headers = {"X-CSRF-Token": api.proof} if api.proof else {}
    before = snapshot(world.engine)
    response = api.request(method, path, headers=headers, **kwargs)
    assert response.status_code == status, response.text
    after = snapshot(world.engine)
    assert {k: v for k, v in after.items() if k != "audit_events"} == {
        k: v for k, v in before.items() if k != "audit_events"
    }, "A denied request changed protected data or authentication state"
    previous = before["audit_events"]
    assert after["audit_events"][:len(previous)] == previous
    columns = list(Base.metadata.tables["audit_events"].columns.keys())
    additions = [
        dict(zip(columns, row)) for row in after["audit_events"][len(previous):]
    ]
    assert all(row["outcome"] in {"denied", "failure", "conflict"} for row in additions)
    assert all(row["request_id"] == response.headers["x-request-id"] for row in additions)
    if status in {401, 403, 404, 409}:
        assert additions, "Denial/conflict must retain audit evidence"
    return response


# All required routes, plus the two compatible assignment routes.
# Each mutation's body and resource are valid for its positive-control actor.
OPERATIONS = {
    "me": ("GET", "/api/me", None, 200, "alice"),
    "courses": ("GET", "/api/courses", None, 200, "alice"),
    "course_assignments": ("GET", "/api/courses/101/assignments", None, 200, "alice"),
    "assignments": ("GET", "/api/assignments", None, 200, "alice"),
    "assignment": ("GET", "/api/assignments/1001", None, 200, "alice"),
    "submissions": ("GET", "/api/submissions", None, 200, "alice"),
    "submission": ("GET", "/api/submissions/501", None, 200, "alice"),
    "create": ("POST", "/api/assignments/1002/submissions",
               {"content": "Legitimate new work"}, 201, "alice"),
    "edit": ("PATCH", "/api/submissions/501",
             {"content": "Legitimate edit"}, 200, "alice"),
    "delete": ("DELETE", "/api/submissions/501", None, 204, "alice"),
    "grade": ("PATCH", "/api/submissions/501/grade",
              {"grade": 87, "feedback": "Authorized review"}, 200, "instructor_a"),
    "logout": ("POST", "/auth/logout", None, 200, "alice"),
}

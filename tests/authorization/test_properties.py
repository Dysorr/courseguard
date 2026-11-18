import pytest
from sqlalchemy.orm import Session

from app.models import Submission
from .support import denied, snapshot

pytestmark = pytest.mark.matrix("PROP-01")


@pytest.mark.matrix("SUB-01", "SUB-03")
@pytest.mark.parametrize("operation", ["create", "edit"])
@pytest.mark.parametrize("field,value", [
    ("grade", 100), ("feedback", "Forged feedback"), ("owner_id", 22),
    ("student_id", 22), ("role", "instructor"), ("assignment_id", 2001),
])
def test_student_overposting_is_rejected_without_any_write(world, clients, alice, operation, field, value):
    method, path = (
        ("POST", "/api/assignments/1002/submissions") if operation == "create"
        else ("PATCH", "/api/submissions/501")
    )
    response = denied(world, clients(alice), method, path, 422,
                      json={"content": "Otherwise valid content", field: value})
    assert any(
        error["loc"] == ["body", field] and error["type"] == "extra_forbidden"
        for error in response.json()["detail"]
    )


@pytest.mark.matrix("GRADE-01")
@pytest.mark.parametrize("field,value", [
    ("content", "Teacher replacement"), ("owner_id", 22), ("student_id", 22),
    ("role", "student"), ("assignment_id", 2001),
])
def test_grading_schema_rejects_student_content_and_identity_fields(world, clients, instructor_a, field, value):
    denied(world, clients(instructor_a), "PATCH", "/api/submissions/501/grade",
           422, json={"grade": 80, "feedback": "Valid feedback", field: value})


@pytest.mark.matrix("SUB-03")
def test_permitted_content_edit_changes_only_content(world, clients, alice):
    api = clients(alice)
    before = snapshot(world.engine)
    response = api.mutate("PATCH", "/api/submissions/501", json={"content": "Legitimate revision"})
    assert response.status_code == 200
    after = snapshot(world.engine)
    for name in before.keys() - {"submissions", "audit_events"}:
        assert after[name] == before[name]
    expected = tuple(
        (*row[:3], "Legitimate revision", *row[4:]) if row[0] == 501 else row
        for row in before["submissions"]
    )
    assert after["submissions"] == expected
    with Session(world.engine) as db:
        row = db.get(Submission, 501)
        assert row.content == "Legitimate revision"
        assert row.student_id == alice.id and row.grade is None
        assert row.feedback == "alice existing feedback"

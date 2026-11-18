import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Enrollment, Submission
from .support import denied


@pytest.mark.matrix("SUB-01")
@pytest.mark.parametrize("name,assignment", [("alice", 2002), ("bob", 2002), ("charlie", 1002)])
def test_unenrolled_students_cannot_submit(world, clients, name, assignment):
    denied(world, clients(world.actors[name]), "POST",
           f"/api/assignments/{assignment}/submissions", 404, json={"content": "Not enrolled"})


@pytest.mark.matrix("SUB-01", "SUB-03", "SUB-04", "RULE-01")
def test_creation_duplicate_conflict_edit_and_delete_positive_controls(world, clients, alice):
    api = clients(alice)
    path = "/api/assignments/1002/submissions"
    created = api.mutate("POST", path, json={"content": "First legitimate submission"})
    assert created.status_code == 201
    row = created.json()
    assert row["student_id"] == alice.id and row["assignment_id"] == 1002
    assert row["grade"] is None and row["feedback"] is None
    detail = f"/api/submissions/{row['id']}"
    for _ in range(2):
        response = denied(world, api, "POST", path, 409, json={"content": "Duplicate attempt"})
        assert response.json() == {"detail": "A submission already exists for this assignment."}
    with Session(world.engine) as db:
        assert db.scalar(select(func.count()).select_from(Submission).where(
            Submission.assignment_id == 1002, Submission.student_id == alice.id,
        )) == 1
        assert db.get(Submission, row["id"]).content == "First legitimate submission"
    assert api.mutate("PATCH", detail, json={"content": "Transaction still usable"}).status_code == 200
    with Session(world.engine) as db:
        assert db.get(Submission, row["id"]).content == "Transaction still usable"
    assert api.mutate("DELETE", detail).status_code == 204
    with Session(world.engine) as db:
        assert db.get(Submission, row["id"]) is None
    denied(world, api, "GET", detail, 404)


@pytest.mark.matrix("SUB-05", "SUB-03", "SUB-04", "GRADE-01")
@pytest.mark.parametrize("grade", [0, 85], ids=["zero_is_graded", "positive_grade"])
@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_graded_submissions_are_read_only_until_instructor_clears_grade(
    world, clients, alice, instructor_a, grade, method,
):
    student, teacher = clients(alice), clients(instructor_a)
    assert teacher.mutate("PATCH", "/api/submissions/501/grade",
                          json={"grade": grade, "feedback": "Reviewed"}).status_code == 200
    assert student.request("GET", "/api/submissions/501").json()["grade"] == grade
    kwargs = {"json": {"content": "Blocked graded edit"}} if method == "PATCH" else {}
    denied(world, student, method, "/api/submissions/501", 403, **kwargs)
    assert teacher.mutate("PATCH", "/api/submissions/501/grade",
                          json={"grade": None}).status_code == 200
    response = student.mutate(method, "/api/submissions/501", **kwargs)
    assert response.status_code == (200 if method == "PATCH" else 204)
    with Session(world.engine) as db:
        row = db.get(Submission, 501)
        if method == "PATCH":
            assert row.content == "Blocked graded edit" and row.grade is None
        else:
            assert row is None


@pytest.mark.matrix("COURSE-02", "SUB-01", "SUB-02")
def test_removed_enrollment_blocks_new_work_but_not_owned_reads(world, clients, alice):
    api = clients(alice)
    with Session(world.engine) as db, db.begin():
        db.delete(db.get(Enrollment, (alice.id, 101)))
    assert api.request("GET", "/api/courses").json() == []
    assert api.request("GET", "/api/assignments").json() == []
    assert api.request("GET", "/api/submissions/501").status_code == 200
    denied(world, api, "GET", "/api/courses/101/assignments", 404)
    denied(world, api, "POST", "/api/assignments/1002/submissions",
           404, json={"content": "After enrollment removal"})


@pytest.mark.matrix("COURSE-02", "SUB-01", "SUB-02", "SUB-03", "SUB-04", "GRADE-01")
@pytest.mark.parametrize("name,method,inaccessible,missing,body", [
    ("alice", "GET", "/api/courses/202/assignments", "/api/courses/999999/assignments", None),
    ("alice", "GET", "/api/assignments/2001", "/api/assignments/999999", None),
    ("alice", "GET", "/api/submissions/502", "/api/submissions/999999", None),
    ("alice", "PATCH", "/api/submissions/502", "/api/submissions/999999", {"content": "Valid edit"}),
    ("alice", "DELETE", "/api/submissions/502", "/api/submissions/999999", None),
    ("alice", "POST", "/api/assignments/2002/submissions",
     "/api/assignments/999999/submissions", {"content": "Valid submission"}),
    ("instructor_b", "PATCH", "/api/submissions/501/grade",
     "/api/submissions/999999/grade", {"grade": 80}),
], ids=["course", "assignment", "submission", "edit", "delete", "create", "grade"])
def test_missing_and_inaccessible_resources_return_identical_errors(
    world, clients, name, method, inaccessible, missing, body,
):
    api = clients(world.actors[name])
    kwargs = {"json": body} if body is not None else {}
    hidden = denied(world, api, method, inaccessible, 404, **kwargs)
    absent = denied(world, api, method, missing, 404, **kwargs)
    assert hidden.json() == absent.json() == {"detail": "Resource not found."}

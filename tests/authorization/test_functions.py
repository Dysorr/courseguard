import pytest
from sqlalchemy.orm import Session

from app.models import InstructorAssignment, Submission
from .support import denied


@pytest.mark.matrix("GRADE-01")
@pytest.mark.parametrize("name", ["alice", "bob", "charlie"])
@pytest.mark.parametrize("target", [501, 999999], ids=["existing", "missing"])
def test_students_cannot_grade_even_when_ids_change(world, clients, name, target):
    denied(world, clients(world.actors[name]), "PATCH",
           f"/api/submissions/{target}/grade", 403,
           json={"grade": 100, "feedback": "Unauthorized grading"})


@pytest.mark.matrix("GRADE-01")
@pytest.mark.parametrize("name,target,grade", [
    ("instructor_a", 501, 0), ("instructor_a", 502, 100), ("instructor_b", 503, 83),
])
def test_assigned_instructor_can_grade_without_editing_content(world, clients, name, target, grade):
    api = clients(world.actors[name])
    original = api.request("GET", f"/api/submissions/{target}").json()
    response = api.mutate("PATCH", f"/api/submissions/{target}/grade",
                          json={"grade": grade, "feedback": "Authorized feedback"})
    assert response.status_code == 200
    expected = {**original, "grade": grade, "feedback": "Authorized feedback"}
    assert response.json() == expected
    with Session(world.engine) as db:
        row = db.get(Submission, target)
        assert (row.grade, row.feedback, row.content, row.student_id, row.assignment_id) == (
            grade, "Authorized feedback", original["content"],
            original["student_id"], original["assignment_id"],
        )


@pytest.mark.matrix("GRADE-01")
@pytest.mark.parametrize("name,target", [("instructor_b", 501), ("instructor_a", 503)])
def test_unassigned_instructor_cannot_grade(world, clients, name, target):
    denied(world, clients(world.actors[name]), "PATCH", f"/api/submissions/{target}/grade",
           404, json={"grade": 91, "feedback": "Wrong course"})


@pytest.mark.matrix("SUB-01")
@pytest.mark.parametrize("name", ["instructor_a", "instructor_b"])
@pytest.mark.parametrize("assignment", [1002, 2002, 999999])
def test_instructors_cannot_create_student_submissions(world, clients, name, assignment):
    denied(world, clients(world.actors[name]), "POST",
           f"/api/assignments/{assignment}/submissions", 403, json={"content": "Impersonation"})


@pytest.mark.matrix("SUB-03", "SUB-04")
@pytest.mark.parametrize("name", ["instructor_a", "instructor_b"])
@pytest.mark.parametrize("target", [501, 999999])
@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_instructors_cannot_edit_or_delete_student_content(world, clients, name, target, method):
    denied(world, clients(world.actors[name]), method, f"/api/submissions/{target}", 403,
           **({"json": {"content": "Instructor replacement"}} if method == "PATCH" else {}))


@pytest.mark.matrix("GRADE-01", "SUB-02")
def test_assignment_removal_takes_effect_in_existing_session(world, clients, instructor_a):
    api = clients(instructor_a)
    assert api.request("GET", "/api/submissions/501").status_code == 200
    with Session(world.engine) as db, db.begin():
        db.delete(db.get(InstructorAssignment, (instructor_a.id, 101)))
    assert api.request("GET", "/api/submissions").json() == []
    denied(world, api, "GET", "/api/submissions/501", 404)
    denied(world, api, "PATCH", "/api/submissions/501/grade", 404, json={"grade": 80})


@pytest.mark.matrix("PROP-01", "AUTH-01", "GRADE-01")
def test_client_identity_claims_cannot_promote_alice(world, clients, alice, instructor_a):
    api = clients(alice)
    api.browser.client.cookies.set("role", "instructor")
    api.browser.client.cookies.set("student_id", str(instructor_a.id))
    headers = {"X-CSRF-Token": api.proof, "X-Role": "instructor",
               "X-User-ID": str(instructor_a.id)}
    me = api.request("GET", "/api/me", headers=headers)
    assert me.status_code == 200
    assert (me.json()["id"], me.json()["role"]) == (alice.id, "student")
    denied(world, api, "PATCH", "/api/submissions/501/grade?role=instructor",
           403, headers=headers, json={"grade": 100})

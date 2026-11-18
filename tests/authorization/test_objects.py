import pytest

from .support import denied

@pytest.mark.matrix("SUB-02")
def test_alice_reads_her_own_submission(world, clients, alice):
    response = clients(alice).request("GET", "/api/submissions/501")
    assert response.status_code == 200
    assert response.json() == {
        "id": 501, "assignment_id": 1001, "student_id": alice.id,
        "content": "alice original", "grade": None, "feedback": "alice existing feedback",
    }


@pytest.mark.matrix("SUB-02")
@pytest.mark.parametrize("target", [502, 503, 999999], ids=["bob", "charlie_other_course", "missing"])
def test_alice_cannot_read_other_or_missing_submissions(world, clients, alice, target):
    response = denied(world, clients(alice), "GET", f"/api/submissions/{target}", 404)
    assert response.json() == {"detail": "Resource not found."}


@pytest.mark.matrix("SUB-03", "SUB-04")
@pytest.mark.parametrize("target", [502, 503], ids=["bob_same_course", "charlie_other_course"])
@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_alice_cannot_mutate_other_submissions(world, clients, alice, target, method):
    denied(world, clients(alice), method, f"/api/submissions/{target}", 404,
           **({"json": {"content": "ID tampering"}} if method == "PATCH" else {}))


@pytest.mark.matrix("SUB-02")
@pytest.mark.parametrize("name,visible", [
    ("alice", {501}), ("bob", {502}), ("charlie", {503}),
    ("instructor_a", {501, 502}), ("instructor_b", {503}),
])
def test_lists_and_changed_detail_ids_have_identical_scope(world, clients, name, visible):
    api = clients(world.actors[name])
    response = api.request("GET", "/api/submissions")
    assert response.status_code == 200
    assert {row["id"] for row in response.json()} == visible
    for identifier in (501, 502, 503, 999999):
        if identifier in visible:
            detail = api.request("GET", f"/api/submissions/{identifier}")
            assert detail.status_code == 200
            assert detail.json() in response.json()
        else:
            denied(world, api, "GET", f"/api/submissions/{identifier}", 404)


@pytest.mark.matrix("COURSE-01", "COURSE-02")
@pytest.mark.parametrize("name,course,assignments,other", [
    ("alice", 101, {1001, 1002}, 202), ("bob", 101, {1001, 1002}, 202),
    ("charlie", 202, {2001, 2002}, 101),
    ("instructor_a", 101, {1001, 1002}, 202),
    ("instructor_b", 202, {2001, 2002}, 101),
])
def test_course_and_assignment_lists_resist_id_changes(world, clients, name, course, assignments, other):
    api = clients(world.actors[name])
    courses = api.request("GET", "/api/courses")
    assert courses.status_code == 200
    assert {row["id"] for row in courses.json()} == {course}
    response = api.request("GET", f"/api/courses/{course}/assignments")
    assert response.status_code == 200
    assert {row["id"] for row in response.json()} == assignments
    assert {row["id"] for row in api.request("GET", "/api/assignments").json()} == assignments
    denied(world, api, "GET", f"/api/courses/{other}/assignments", 404)
    for identifier in {1001, 1002, 2001, 2002}:
        if identifier not in assignments:
            denied(world, api, "GET", f"/api/assignments/{identifier}", 404)

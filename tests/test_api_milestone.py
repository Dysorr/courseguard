import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.orm import Session

from app.database import Base, build_engine, initialize
from app.models import Assignment, AuditEvent, Course, Submission, User
from app.schemas import SubmissionResponse
from .test_access import Browser, lab  # reusable isolated HTTPX fixture


@pytest.mark.parametrize("username", ["alice", "bob", "charlie", "instructor_a", "instructor_b"])
def test_courses_and_list_detail_authorization_match(lab, username):
    app, _, users, _, subs = lab
    browser = Browser(app)
    assert browser.login(username).status_code == 200
    courses = browser.get("/api/courses")
    assert courses.status_code == 200 and len(courses.json()) == 1
    own_course = courses.json()[0]
    assert set(own_course) == {"id", "code", "title"}
    with Session(app.state.engine) as db:
        all_course_ids = list(db.scalars(select(Course.id)))
    for course_id in all_course_ids + [999999]:
        response = browser.get(f"/api/courses/{course_id}/assignments")
        if course_id == own_course["id"]:
            assert response.status_code == 200
            assert response.json()
            assert all(row["course_id"] == course_id for row in response.json())
        else:
            assert response.status_code == 404
            assert response.json() == {"detail": "Resource not found."}
    visible = browser.get("/api/submissions").json()
    visible_ids = {row["id"] for row in visible}
    expected = (
        {subs[users[username]]} if username in {"alice", "bob", "charlie"} else
        {subs[users["alice"]], subs[users["bob"]]} if username == "instructor_a" else
        {subs[users["charlie"]]}
    )
    assert visible_ids == expected
    for submission_id in list(subs.values()) + [999999]:
        detail = browser.get(f"/api/submissions/{submission_id}")
        assert detail.status_code == (200 if submission_id in visible_ids else 404)
        if detail.status_code == 200:
            assert detail.json() == next(row for row in visible if row["id"] == submission_id)
            assert set(detail.json()) == {"id", "assignment_id", "student_id", "content", "grade", "feedback"}


def test_required_endpoints_schemas_and_unauthenticated_courses(lab):
    browser = Browser(lab[0])
    for path in ["/api/courses", "/api/courses/1/assignments"]:
        assert browser.get(path).status_code == 401
    spec = browser.get("/openapi.json").json()
    required = {
        "/auth/login": "post", "/auth/logout": "post", "/api/me": "get",
        "/api/courses": "get", "/api/courses/{course_id}/assignments": "get",
        "/api/assignments/{assignment_id}/submissions": "post",
        "/api/submissions": "get", "/api/submissions/{submission_id}": "get",
        "/api/submissions/{submission_id}/grade": "patch",
    }
    for path, method in required.items():
        assert method in spec["paths"][path]
    assert {"patch", "delete"}.issubset(spec["paths"]["/api/submissions/{submission_id}"])
    schemas = spec["components"]["schemas"]
    for name in ["SubmissionCreate", "SubmissionEdit"]:
        assert set(schemas[name]["properties"]) == {"content"}
        assert schemas[name]["additionalProperties"] is False
    assert set(schemas["GradeUpdate"]["properties"]) == {"grade", "feedback"}
    assert schemas["GradeUpdate"]["additionalProperties"] is False
    assert spec["paths"]["/api/submissions/{submission_id}"]["patch"]["requestBody"][
        "content"]["application/json"]["schema"]["$ref"].endswith("/SubmissionEdit")


def test_feedback_is_scoped_preserved_cleared_and_readonly(lab):
    app, _, users, _, subs = lab
    teacher, student, outsider = Browser(app), Browser(app), Browser(app)
    teacher.login("instructor_a")
    student.login()
    outsider.login("instructor_b")
    path = f"/api/submissions/{subs[users['bob']]}"
    feedback = "Explain the ownership boundary more precisely."
    response = teacher.mutate("PATCH", path + "/grade", json={"grade": 75, "feedback": feedback})
    assert response.status_code == 200 and response.json()["feedback"] == feedback
    assert student.get(path).json()["feedback"] == feedback
    assert outsider.get(path).status_code == 404
    assert outsider.mutate("PATCH", path + "/grade", json={"grade": 100, "feedback": "Outside"}).status_code == 404
    for data in [
        {"content": "Changed", "feedback": "Student feedback"},
        {"content": "Changed", "grade": 100},
        {"content": "Changed", "student_id": users["alice"]},
    ]:
        assert student.mutate("PATCH", path, json=data).status_code == 422
    assert teacher.mutate("PATCH", path + "/grade", json={"grade": 80}).json()["feedback"] == feedback
    assert teacher.mutate("PATCH", path + "/grade", json={"grade": 80, "feedback": "a" * 4001}).status_code == 422
    assert teacher.mutate("PATCH", path + "/grade", json={"grade": 80, "feedback": None}).json()["feedback"] is None
    assert teacher.mutate("PATCH", path + "/grade", json={"grade": None, "feedback": "Still visible"}).status_code == 200
    assert student.mutate("PATCH", path, json={"content": "Own revised work"}).status_code == 200
    assert student.get(path).json()["feedback"] == "Still visible"


def test_audit_records_events_and_excludes_sensitive_data(lab):
    app, _, users, _, subs = lab
    student, teacher, invalid = Browser(app), Browser(app), Browser(app)
    assert invalid.login("alice", "invalid-private-password").status_code == 401
    assert invalid.login("unknown", "invalid-private-password").status_code == 401
    student.login()
    teacher.login("instructor_a")
    path = f"/api/submissions/{subs[users['bob']]}"
    secret_content = "Do not record this private submission text."
    secret_feedback = "Do not record this private instructor feedback."
    edit = student.mutate("PATCH", path, json={"content": secret_content})
    assert edit.status_code == 200
    grade = teacher.mutate("PATCH", path + "/grade", json={"grade": 80, "feedback": secret_feedback})
    assert grade.status_code == 200
    assert student.mutate("DELETE", path).status_code == 403
    assert student.get(f"/api/submissions/{subs[users['charlie']]}").status_code == 404
    teacher.mutate("PATCH", path + "/grade", json={"grade": None})
    deleted = student.mutate("DELETE", path)
    assert deleted.status_code == 204
    assignment = student.get("/api/courses").json()[0]["id"]
    assignment = student.get(f"/api/courses/{assignment}/assignments").json()[0]["id"]
    created = student.mutate("POST", f"/api/assignments/{assignment}/submissions",
                             json={"content": secret_content})
    assert created.status_code == 201
    assert student.mutate("POST", f"/api/assignments/{assignment}/submissions",
                          json={"content": secret_content}).status_code == 409
    proof = student.csrf()
    raw_token = student.client.cookies.get("__Host-courseguard_session")
    assert student.request("PATCH", path, json={"content": secret_content},
                           headers={"X-Request-ID": "untrusted-private-identifier"}).status_code == 403
    with Session(app.state.engine) as db:
        rows = list(db.scalars(select(AuditEvent).order_by(AuditEvent.id)))
        serialized = [
            {column.name: getattr(row, column.name) for column in AuditEvent.__table__.columns}
            for row in rows
        ]
    assert {"login.success", "login.failure", "submission.create", "submission.edit",
            "submission.delete", "grade.change", "authorization.denied"}.issubset(
                {row.action for row in rows}
            )
    edit_events = [row for row in rows if row.request_id == edit.headers["x-request-id"]]
    assert len(edit_events) == 1 and edit_events[0].actor_id == users["bob"]
    assert edit_events[0].resource_id == subs[users["bob"]] and edit_events[0].outcome == "success"
    assert any(row.actor_id == users["alice"] and row.action == "login.failure" for row in rows)
    assert any(row.actor_id is None and row.action == "login.failure" for row in rows)
    assert any(row.outcome == "conflict" for row in rows)
    for row in rows:
        assert len(row.request_id) == 32 and int(row.request_id, 16) >= 0
        assert datetime.fromisoformat(row.timestamp).utcoffset() == timedelta(0)
    output = json.dumps(serialized)
    for secret in [secret_content, secret_feedback, raw_token, proof,
                   "invalid-private-password", "untrusted-private-identifier",
                   os.environ["DEV_BOB_PASSWORD"], os.environ["DEV_INSTRUCTOR_A_PASSWORD"]]:
        assert secret not in output


@pytest.mark.parametrize("operation", ["create", "edit", "delete", "grade"])
def test_audit_failure_rolls_back_business_mutation(lab, operation):
    app, _, users, _, subs = lab
    browser = Browser(app)
    browser.login("instructor_a" if operation == "grade" else "bob")
    path = f"/api/submissions/{subs[users['bob']]}"
    if operation == "create":
        assert browser.mutate("DELETE", path).status_code == 204
    with Session(app.state.engine) as db:
        before = [SubmissionResponse.model_validate(row).model_dump()
                  for row in db.scalars(select(Submission).order_by(Submission.id))]
        before_audit = db.scalar(select(func.count()).select_from(AuditEvent))
        assignment = db.scalar(select(Assignment).where(Assignment.course_id == 1)).id

    def fail_audit(connection, cursor, statement, parameters, context, executemany):
        if statement.lstrip().startswith("INSERT INTO audit_events"):
            raise RuntimeError("simulated audit failure")

    event.listen(app.state.engine, "before_cursor_execute", fail_audit)
    try:
        with pytest.raises(RuntimeError, match="simulated audit failure"):
            if operation == "create":
                browser.mutate("POST", f"/api/assignments/{assignment}/submissions", json={"content": "Rollback"})
            elif operation == "grade":
                browser.mutate("PATCH", path + "/grade", json={"grade": 90, "feedback": "Rollback"})
            elif operation == "edit":
                browser.mutate("PATCH", path, json={"content": "Rollback"})
            else:
                browser.mutate("DELETE", path)
    finally:
        event.remove(app.state.engine, "before_cursor_execute", fail_audit)
    with Session(app.state.engine) as db:
        after = [SubmissionResponse.model_validate(row).model_dump()
                 for row in db.scalars(select(Submission).order_by(Submission.id))]
        assert after == before
        assert db.scalar(select(func.count()).select_from(AuditEvent)) == before_audit


def test_concurrent_duplicate_is_one_atomic_submission(lab):
    app, _, users, _, subs = lab
    first, second = Browser(app), Browser(app)
    first.login()
    second.login()
    assert first.mutate("DELETE", f"/api/submissions/{subs[users['bob']]}").status_code == 204
    course_id = first.get("/api/courses").json()[0]["id"]
    assignment = first.get(f"/api/courses/{course_id}/assignments").json()[0]["id"]
    path = f"/api/assignments/{assignment}/submissions"
    # Obtain proofs before competing writes so only the actual mutations race.
    requests = [(first, first.csrf()), (second, second.csrf())]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(browser.request, "POST", path, headers={"X-CSRF-Token": proof},
                        json={"content": "Concurrent attempt"})
            for browser, proof in requests
        ]
        responses = [future.result(timeout=15) for future in futures]
    assert sorted(response.status_code for response in responses) == [201, 409]
    with Session(app.state.engine) as db:
        assert db.scalar(select(func.count()).select_from(Submission).where(
            Submission.student_id == users["bob"], Submission.assignment_id == assignment
        )) == 1
        assert db.scalar(select(func.count()).select_from(AuditEvent).where(
            AuditEvent.action == "submission.create", AuditEvent.outcome == "success"
        )) == 1
        assert db.scalar(select(func.count()).select_from(AuditEvent).where(
            AuditEvent.action == "submission.create", AuditEvent.outcome == "conflict"
        )) == 1
    assert first.mutate("PATCH", f"/api/submissions/{next(row for row in responses if row.status_code == 201).json()['id']}",
                        json={"content": "Still usable after duplicate"}).status_code == 200


def test_additive_feedback_migration_preserves_existing_records(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    Base.metadata.create_all(engine, tables=[table for table in Base.metadata.sorted_tables
                                            if table.name != "submissions"])
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE submissions (
              id INTEGER PRIMARY KEY, assignment_id INTEGER NOT NULL REFERENCES assignments(id),
              student_id INTEGER NOT NULL REFERENCES users(id), content TEXT NOT NULL, grade INTEGER,
              UNIQUE(assignment_id, student_id),
              CHECK(grade IS NULL OR (typeof(grade) = 'integer' AND grade BETWEEN 0 AND 100))
            )
        """))
        connection.execute(text("INSERT INTO users VALUES (1,'legacy','Legacy','student','unused')"))
        connection.execute(text("INSERT INTO courses VALUES (1,'OLD','Original course')"))
        connection.execute(text("INSERT INTO assignments VALUES (1,1,'Original','Description')"))
        connection.execute(text("INSERT INTO submissions VALUES (1,1,1,'Original text',90)"))
    try:
        initialize(engine)
        initialize(engine)
        with Session(engine) as db:
            row = db.get(Submission, 1)
            assert row.content == "Original text" and row.grade == 90 and row.feedback is None
    finally:
        engine.dispose()


def test_interface_uses_course_scope_api_and_feedback_records(lab):
    app, _, users, _, subs = lab
    student, teacher = Browser(app), Browser(app)
    student.login()
    teacher.login("instructor_a")
    course_id = student.get("/api/courses").json()[0]["id"]
    page = student.get(f"/portal?course_id={course_id}")
    assert page.status_code == 200
    assert "Available courses" in page.text and "Course A" in page.text
    assert "Course B · Secure Development" not in page.text
    assert 'src="/static/portal.js"' in page.text
    assert f'data-api="/api/submissions/{subs[users["bob"]]}"' in page.text
    assert student.get("/portal?course_id=999999").status_code == 404
    feedback = "<script>private feedback</script>"
    grade_path = f"/portal/submissions/{subs[users['bob']]}/grade"
    response = teacher.request("POST", grade_path, data={
        "csrf_token": teacher.csrf(), "grade": "88", "feedback": feedback,
    })
    assert response.status_code == 303
    page = student.get("/portal")
    assert "Grade: 88 / 100" in page.text
    assert "&lt;script&gt;private feedback&lt;/script&gt;" in page.text
    assert feedback not in page.text
    assert "Graded work is read-only." in page.text
    assert 'name="feedback"' in teacher.get("/portal").text
    script = student.get("/static/portal.js")
    assert script.status_code == 200 and 'api("/api/courses")' in script.text
    assert "textContent" in script.text and "new FormData" in script.text

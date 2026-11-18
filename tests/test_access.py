"""HTTPX exercises real cookies, CSRF, forms, DB persistence, and policy boundaries."""

import asyncio
import hashlib
import os
import re
import secrets

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.main import create_app
from app.models import Assignment, AuthSession, Enrollment, InstructorAssignment, LoginChallenge, Submission, User
from app.passwords import verify_password
from app.security import digest


class Browser:
    def __init__(self, app, origin="https://test"):
        self.app = app
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                        base_url=origin, follow_redirects=False)

    def request(self, method, url, **kwargs):
        return asyncio.run(self.client.request(method, url, **kwargs))

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def csrf(self):
        response = self.get("/auth/csrf")
        assert response.status_code == 200
        return response.json()["csrf_token"]

    def login(self, username="bob", password=None):
        proof = self.csrf()
        key = {"instructor_a": "DEV_INSTRUCTOR_A_PASSWORD", "instructor_b": "DEV_INSTRUCTOR_B_PASSWORD"}.get(
            username, f"DEV_{username.upper()}_PASSWORD"
        )
        return self.request("POST", "/auth/login", headers={"X-CSRF-Token": proof},
                            json={"username": username, "password": password or os.environ.get(key, "wrong")})

    def mutate(self, method, url, **kwargs):
        return self.request(method, url, headers={"X-CSRF-Token": self.csrf()}, **kwargs)


@pytest.fixture
def lab(seeded):
    now = [1_800_000_000]
    app = create_app(seeded, settings=Settings(), clock=lambda: now[0])
    with Session(seeded) as db:
        users = {user.username: user.id for user in db.scalars(select(User))}
        assignments = {row.course_id: row.id for row in db.scalars(select(Assignment))}
        subs = {row.student_id: row.id for row in db.scalars(select(Submission))}
    return app, now, users, assignments, subs


def test_valid_login_hash_storage_and_cookie_flags(lab):
    app, _, users, _, _ = lab
    browser = Browser(app)
    response = browser.login("alice")
    assert response.status_code == 200
    assert response.json() == {"id": users["alice"], "username": "alice", "display_name": "Alice", "role": "student"}
    cookies = response.headers.get_list("set-cookie")
    assert all("HttpOnly" in value and "SameSite=lax" in value and "Secure" in value and "Path=/" in value for value in cookies)
    token = browser.client.cookies.get("__Host-courseguard_session")
    csrf = browser.client.cookies.get("__Host-courseguard_csrf")
    assert len(token) >= 43 and token not in response.text and csrf not in response.text
    with Session(app.state.engine) as db:
        row = db.get(AuthSession, digest(token))
        assert row and row.user_id == users["alice"] and row.csrf_hash == digest(csrf)
        assert row.token_hash != token and row.expires_at == app.state.security.clock() + 3600
    assert browser.get("/api/me").json()["username"] == "alice"


@pytest.mark.parametrize("username,password", [("alice", "incorrect"), ("missing", "incorrect")])
def test_generic_invalid_login(lab, username, password):
    browser = Browser(lab[0])
    response = browser.login(username, password)
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid username or password."}
    assert not browser.client.cookies.get("__Host-courseguard_session")
    assert browser.get("/api/me").status_code == 401


def test_expiry_and_logout_replay(lab):
    app, now, _, _, _ = lab
    browser = Browser(app)
    assert browser.login().status_code == 200
    old_token = browser.client.cookies.get("__Host-courseguard_session")
    now[0] += 3600
    assert browser.get("/api/me").status_code == 401
    assert browser.request("POST", "/auth/logout").status_code == 401
    # A new login rotates the expired opaque token.
    assert browser.login().status_code == 200
    new_token = browser.client.cookies.get("__Host-courseguard_session")
    assert old_token != new_token
    response = browser.mutate("POST", "/auth/logout")
    assert response.status_code == 200
    with Session(app.state.engine) as db:
        assert db.get(AuthSession, digest(new_token)).revoked_at == now[0]
    browser.client.cookies.set("__Host-courseguard_session", new_token)
    assert browser.get("/api/me").status_code == 401


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/me"), ("GET", "/api/assignments"), ("GET", "/api/assignments/1"),
    ("GET", "/api/submissions"), ("GET", "/api/submissions/1"),
    ("POST", "/api/assignments/1/submissions"), ("PATCH", "/api/submissions/1"),
    ("DELETE", "/api/submissions/1"), ("PATCH", "/api/submissions/1/grade"),
    ("POST", "/auth/logout"),
])
def test_unauthenticated_data_is_401(lab, method, path):
    response = Browser(lab[0]).request(method, path, content="{bad")
    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication required."}


def test_login_csrf_binding_expiry_and_replay(lab):
    app, now, _, _, _ = lab
    browser, stranger = Browser(app), Browser(app)
    credentials = {"username": "bob", "password": os.environ["DEV_BOB_PASSWORD"]}
    assert browser.request("POST", "/auth/login", json=credentials).status_code == 403
    proof = browser.csrf()
    assert stranger.request("POST", "/auth/login", json=credentials,
                            headers={"X-CSRF-Token": proof}).status_code == 403
    now[0] += 600
    assert browser.request("POST", "/auth/login", json=credentials,
                           headers={"X-CSRF-Token": proof}).status_code == 403
    proof = browser.csrf()
    response = browser.request("POST", "/auth/login", json=credentials, headers={"X-CSRF-Token": proof})
    assert response.status_code == 200
    with Session(app.state.engine) as db:
        assert db.get(LoginChallenge, digest(proof)) is None
    browser.client.cookies.set("__Host-courseguard_preauth", proof)
    assert browser.request("POST", "/auth/login", json=credentials,
                           headers={"X-CSRF-Token": proof}).status_code == 403


def test_mutation_csrf_and_cross_session_proofs(lab):
    app, _, users, _, subs = lab
    browser, other = Browser(app), Browser(app)
    assert browser.login().status_code == other.login().status_code == 200
    path = f"/api/submissions/{subs[users['bob']]}"
    original = browser.get(path).json()
    assert browser.request("PATCH", path, json={"content": "No proof"}).status_code == 403
    assert browser.request("PATCH", path, json={"content": "Wrong proof"},
                           headers={"X-CSRF-Token": other.csrf()}).status_code == 403
    assert browser.request("PATCH", path, json={"content": "Cross site"},
                           headers={"X-CSRF-Token": browser.csrf(), "Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert browser.request("POST", "/auth/logout").status_code == 403
    assert browser.get(path).json() == original
    assert browser.mutate("PATCH", path, json={"content": "Allowed edit"}).status_code == 200


def test_student_visibility_and_ownership(lab):
    app, _, users, _, subs = lab
    alice, bob, charlie = Browser(app), Browser(app), Browser(app)
    assert alice.login("alice").status_code == bob.login().status_code == charlie.login("charlie").status_code == 200
    assert len(alice.get("/api/assignments").json()) == 1
    assert len(alice.get("/api/submissions").json()) == 1
    a = alice.get("/api/assignments").json()[0]["id"]
    b = charlie.get("/api/assignments").json()[0]["id"]
    assert alice.get(f"/api/assignments/{b}").status_code == 404
    assert charlie.get(f"/api/assignments/{a}").status_code == 404
    own = f"/api/submissions/{subs[users['alice']]}"
    other = f"/api/submissions/{subs[users['bob']]}"
    assert alice.get(own).status_code == 200
    assert alice.get(other).json() == alice.get("/api/submissions/999999").json()
    for method in ["PATCH", "DELETE"]:
        kwargs = {"json": {"content": "forged"}} if method == "PATCH" else {}
        assert alice.mutate(method, other, **kwargs).status_code == 404
    assert alice.mutate("PATCH", own, json={"content": "graded edit"}).status_code == 403
    assert alice.mutate("DELETE", own).status_code == 403
    assert alice.mutate("PATCH", own + "/grade", json={"grade": 50}).status_code == 403
    assert bob.mutate("PATCH", "/api/submissions/999999/grade", json={"grade": 50}).status_code == 403


def test_student_create_duplicate_edit_delete_and_mass_assignment(lab):
    app, _, users, _, subs = lab
    bob, charlie = Browser(app), Browser(app)
    bob.login()
    charlie.login("charlie")
    assignment = bob.get("/api/assignments").json()[0]["id"]
    other_assignment = charlie.get("/api/assignments").json()[0]["id"]
    create = f"/api/assignments/{assignment}/submissions"
    own_path = f"/api/submissions/{subs[users['bob']]}"
    assert bob.mutate("POST", create, json={"content": "Duplicate"}).status_code == 409
    assert bob.mutate("POST", f"/api/assignments/{other_assignment}/submissions",
                      json={"content": "Wrong course"}).status_code == 404
    for extra in [{"role": "instructor"}, {"student_id": users["alice"]}, {"grade": 100}, {"assignment_id": 999}]:
        assert bob.mutate("PATCH", own_path, json={"content": "Injection", **extra}).status_code == 422
        assert bob.mutate("POST", create, json={"content": "Injection", **extra}).status_code == 422
    assert bob.mutate("DELETE", own_path).status_code == 204
    assert bob.get(own_path).status_code == 404
    created = bob.mutate("POST", create, json={"content": "New text"})
    assert created.status_code == 201 and created.json()["student_id"] == users["bob"]
    assert created.json()["grade"] is None
    path = f"/api/submissions/{created.json()['id']}"
    assert bob.mutate("PATCH", path, json={"content": "Updated"}).json()["content"] == "Updated"
    assert bob.get(path).json()["content"] == "Updated"


def test_instructor_scope_grading_and_student_readonly_transition(lab):
    app, _, users, _, subs = lab
    teacher, student = Browser(app), Browser(app)
    teacher.login("instructor_a")
    student.login()
    own = f"/api/submissions/{subs[users['bob']]}"
    outside = f"/api/submissions/{subs[users['charlie']]}"
    assert len(teacher.get("/api/submissions").json()) == 2
    assert teacher.get(outside).status_code == 404
    assert teacher.mutate("PATCH", outside + "/grade", json={"grade": 90}).status_code == 404
    assert teacher.mutate("PATCH", own, json={"content": "Changed by instructor"}).status_code == 403
    assert teacher.mutate("DELETE", own).status_code == 403
    assert teacher.mutate("POST", "/api/assignments/999999/submissions", json={"content": "Instructor text"}).status_code == 403
    for grade in [-1, 101, 90.5, True, "90"]:
        assert teacher.mutate("PATCH", own + "/grade", json={"grade": grade}).status_code == 422
    assert teacher.mutate("PATCH", own + "/grade", json={"grade": 0, "student_id": users["alice"]}).status_code == 422
    assert teacher.mutate("PATCH", own + "/grade", json={"grade": 0}).json()["grade"] == 0
    assert student.mutate("PATCH", own, json={"content": "After grade"}).status_code == 403
    assert student.mutate("DELETE", own).status_code == 403
    assert teacher.mutate("PATCH", own + "/grade", json={"grade": None}).json()["grade"] is None
    assert student.mutate("PATCH", own, json={"content": "After grade cleared"}).status_code == 200


def test_current_role_and_memberships_not_client_claims(lab):
    app, _, users, _, subs = lab
    browser = Browser(app)
    browser.login()
    browser.client.cookies.set("role", "instructor")
    assert browser.get("/api/me").json()["role"] == "student"
    with Session(app.state.engine) as db:
        enrollment = db.scalar(select(Enrollment).where(Enrollment.student_id == users["bob"]))
        db.delete(enrollment)
        db.commit()
    assert browser.get("/api/assignments").json() == []
    # Existing ownership still grants read access, but enrollment is required for creation.
    assert browser.get(f"/api/submissions/{subs[users['bob']]}").status_code == 200
    with Session(app.state.engine) as db:
        db.get(User, users["bob"]).role = "instructor"
        db.commit()
    assert browser.get("/api/me").json()["role"] == "instructor"
    assert browser.get("/api/submissions").json() == []


def test_login_throttling_and_generic_errors(lab):
    browser = Browser(lab[0])
    for _ in range(5):
        assert browser.login("missing", "incorrect").status_code == 401
    response = browser.login("missing", "incorrect")
    assert response.status_code == 429
    assert 1 <= int(response.headers["retry-after"]) <= 300
    assert "password" not in response.json()["detail"]


def test_local_http_is_explicit_and_restricted(lab, monkeypatch):
    app, _, _, _, _ = lab
    insecure = Browser(app, origin="http://test")
    csrf_response = insecure.get("/auth/csrf")
    assert "Secure" in csrf_response.headers["set-cookie"]
    # Secure cookies are not sent over HTTP, so proof alone cannot sign in.
    proof = csrf_response.json()["csrf_token"]
    assert insecure.request("POST", "/auth/login", headers={"X-CSRF-Token": proof},
                            json={"username": "bob", "password": os.environ["DEV_BOB_PASSWORD"]}).status_code == 403
    local_app = create_app(app.state.engine, settings=Settings(local_http=True))
    local = Browser(local_app, origin="http://localhost")
    response = local.login()
    assert response.status_code == 200
    assert all("Secure" not in value for value in response.headers.get_list("set-cookie"))
    assert local.get("/api/me").status_code == 200
    assert Browser(local_app, origin="http://remote.test").get("/auth/csrf").status_code == 400
    monkeypatch.setenv("COURSEGUARD_ENV", "production")
    with pytest.raises(ValueError):
        Settings(local_http=True)


def test_legacy_password_upgrades_without_reset(lab):
    app, _, users, _, _ = lab
    password = os.environ["DEV_BOB_PASSWORD"]
    salt = secrets.token_bytes(16)
    legacy = f"scrypt$16384$8$1${salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1).hex()}"
    with Session(app.state.engine) as db:
        db.get(User, users["bob"]).password_hash = legacy
        db.commit()
    assert Browser(app).login().status_code == 200
    with Session(app.state.engine) as db:
        stored = db.get(User, users["bob"]).password_hash
        assert stored.startswith("$argon2id$") and verify_password(stored, password)


def test_browser_forms_login_edit_grade_denial_logout_and_replay(lab):
    app, _, users, _, subs = lab
    browser = Browser(app)
    assert browser.get("/portal").status_code == 401
    page = browser.get("/login")
    assert page.status_code == 200 and 'type="password"' in page.text
    proof = re.search(r'name="csrf_token" value="([^"]+)"', page.text)[1]
    response = browser.request("POST", "/auth/login", data={
        "username": "bob", "password": os.environ["DEV_BOB_PASSWORD"], "csrf_token": proof,
    })
    assert response.status_code == 303 and response.headers["location"] == "/portal"
    page = browser.get("/portal")
    assert page.status_code == 200 and "Welcome, Bob." in page.text
    assert "Development example submitted by Alice." not in page.text
    proof = re.search(r'name="csrf_token" value="([^"]+)"', page.text)[1]
    path = f"/portal/submissions/{subs[users['bob']]}/edit"
    assert browser.request("POST", path, data={"content": "Missing proof"}).status_code == 403
    assert browser.request("POST", path, data={"content": "Saved through the form", "csrf_token": proof}).status_code == 303
    assert "Saved through the form" in browser.get("/portal").text
    grade = f"/portal/submissions/{subs[users['bob']]}/grade"
    assert browser.request("POST", grade, data={"grade": "100", "csrf_token": proof}).status_code == 403
    token = browser.client.cookies.get("__Host-courseguard_session")
    assert browser.request("POST", "/auth/logout", data={"csrf_token": proof}).status_code == 303
    assert browser.get("/portal").status_code == 401
    browser.client.cookies.set("__Host-courseguard_session", token)
    assert browser.get("/api/me").status_code == 401


def test_instructor_b_scope_and_membership_revocation(lab):
    app, _, users, _, subs = lab
    teacher = Browser(app)
    assert teacher.login("instructor_b").status_code == 200
    inside = f"/api/submissions/{subs[users['charlie']]}"
    outside = f"/api/submissions/{subs[users['bob']]}"
    assert teacher.get(inside).status_code == 200
    assert teacher.get(outside).status_code == 404
    assert teacher.mutate("PATCH", inside + "/grade", json={"grade": 100}).status_code == 200
    with Session(app.state.engine) as db:
        membership = db.scalar(select(InstructorAssignment).where(
            InstructorAssignment.instructor_id == users["instructor_b"]
        ))
        db.delete(membership)
        db.commit()
    assert teacher.get("/api/submissions").json() == []
    assert teacher.get(inside).status_code == 404
    assert teacher.mutate("PATCH", inside + "/grade", json={"grade": 10}).status_code == 404


def test_browser_form_create_delete_and_instructor_grade(lab):
    app, _, users, _, subs = lab
    student, teacher = Browser(app), Browser(app)
    student.login()
    teacher.login("instructor_a")
    proof = student.csrf()
    submission_id = subs[users["bob"]]
    assignment = student.get("/api/assignments").json()[0]["id"]
    delete = f"/portal/submissions/{submission_id}/delete"
    assert student.request("POST", delete, data={"csrf_token": proof}).status_code == 303
    create = f"/portal/assignments/{assignment}/submissions"
    assert student.request("POST", create, data={"csrf_token": proof, "content": "A form submission"}).status_code == 303
    assert student.request("POST", create, data={"csrf_token": proof, "content": "Duplicate form"}).status_code == 409
    row = student.get("/api/submissions").json()[0]
    grade = f"/portal/submissions/{row['id']}/grade"
    teacher_proof = teacher.csrf()
    assert teacher.request("POST", grade, data={"csrf_token": teacher_proof, "grade": "90.5"}).status_code == 422
    assert teacher.request("POST", grade, data={"csrf_token": teacher_proof, "grade": "90"}).status_code == 303
    data = student.get(f"/api/submissions/{row['id']}").json()
    assert data["grade"] == 90 and data["content"] == "A form submission"
    assert "Graded work is read-only." in student.get("/portal").text
    assert student.request("POST", f"/portal/submissions/{row['id']}/delete",
                           data={"csrf_token": proof}).status_code == 403


def test_forged_session_login_mass_assignment_and_error_redaction(lab):
    browser = Browser(lab[0])
    browser.client.cookies.set("__Host-courseguard_session", secrets.token_urlsafe(32))
    assert browser.get("/api/me").status_code == 401
    proof = browser.csrf()
    credentials = {"username": "bob", "password": os.environ["DEV_BOB_PASSWORD"]}
    response = browser.request("POST", "/auth/login", headers={"X-CSRF-Token": proof},
                               json={**credentials, "role": "instructor"})
    assert response.status_code == 422
    assert credentials["password"] not in response.text
    assert proof not in response.text
    assert browser.login().status_code == 200
    before = browser.get("/api/me").json()
    assert before["role"] == "student"

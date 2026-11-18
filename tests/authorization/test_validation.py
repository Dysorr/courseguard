import re

import pytest

from .support import denied


@pytest.mark.matrix("AUTH-01", "AUTH-02")
def test_stale_page_cannot_submit_under_new_account(world, clients, alice, bob):
    api = clients(bob)
    denied(world, api, "POST", "/api/assignments/1002/submissions", 403,
           headers={"X-CSRF-Token": api.proof, "X-CourseGuard-User": str(alice.id)},
           json={"content": "Alice stale draft"})
    response = api.request("POST", "/api/assignments/1002/submissions",
                           headers={"X-CSRF-Token": api.proof, "X-CourseGuard-User": str(bob.id)},
                           json={"content": "Bob legitimate draft"})
    assert response.status_code == 201
    assert response.json()["student_id"] == bob.id


@pytest.mark.matrix("AUTH-01", "AUTH-02")
def test_missing_csrf_cookie_can_reauthenticate_and_revoke_old_session(world, clients, alice):
    api = clients(alice)
    old = api.browser.client.cookies.get("__Host-courseguard_session")
    api.browser.client.cookies.delete("__Host-courseguard_csrf")
    assert api.request("GET", "/auth/csrf").status_code == 403
    page = api.request("GET", "/login")
    assert page.status_code == 200
    proof = re.search(r'name="csrf_token" value="([^"]+)"', page.text)[1]
    response = api.request("POST", "/auth/login", headers={"X-CSRF-Token": proof},
                           json={"username": alice.username, "password": alice.password})
    assert response.status_code == 200
    assert api.browser.client.cookies.get("__Host-courseguard_session") != old
    from app.models import AuthSession
    from app.security import digest
    from sqlalchemy.orm import Session
    with Session(world.engine) as db:
        assert db.get(AuthSession, digest(old)).revoked_at is not None
    api.proof = api.browser.csrf()
    assert api.mutate("POST", "/auth/logout").status_code == 200


@pytest.mark.matrix("AUTH-02", "PROP-01")
def test_login_openapi_declares_credentials_and_csrf(world, anonymous):
    login = anonymous.request("GET", "/openapi.json").json()["paths"]["/auth/login"]["post"]
    schema = login["requestBody"]["content"]["application/json"]["schema"]
    assert set(schema["required"]) == {"username", "password"}
    assert schema["additionalProperties"] is False
    assert login["parameters"][0]["name"] == "X-CSRF-Token"

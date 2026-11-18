import pytest
from sqlalchemy.orm import Session

from app.models import AuthSession
from app.security import digest
from .support import OPERATIONS, denied


@pytest.mark.matrix("AUTH-01")
@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("state", ["anonymous", "expired", "revoked"])
def test_every_data_route_denies_inactive_sessions(world, clients, anonymous, state, operation):
    method, path, body, _, name = OPERATIONS[operation]
    if state == "anonymous":
        api = anonymous
    else:
        api = clients(world.actors[name])
        if state == "expired":
            world.now[0] += world.app.state.security.settings.session_seconds
        else:
            token = api.browser.client.cookies.get("__Host-courseguard_session")
            assert api.mutate("POST", "/auth/logout").status_code == 200
            with Session(world.engine) as db:
                assert db.get(AuthSession, digest(token)).revoked_at == world.now[0]
            # Replay the actual revoked cookie and its formerly valid CSRF proof.
            api.browser.client.cookies.set("__Host-courseguard_session", token)
    response = denied(world, api, method, path, 401, **({"json": body} if body else {}))
    assert response.json() == {"detail": "Authentication required."}


@pytest.mark.matrix("AUTH-01", "AUTH-02")
@pytest.mark.parametrize("operation", OPERATIONS)
def test_active_sessions_and_valid_csrf_allow_legitimate_routes(world, clients, operation):
    method, path, body, expected, name = OPERATIONS[operation]
    api = clients(world.actors[name])
    kwargs = {"json": body} if body else {}
    response = api.mutate(method, path, **kwargs) if method != "GET" else api.request(method, path)
    assert response.status_code == expected, response.text


@pytest.mark.matrix("AUTH-02")
@pytest.mark.parametrize("operation", ["create", "edit", "delete", "grade", "logout"])
@pytest.mark.parametrize("proof", ["missing", "invalid", "other_session", "cross_site"])
def test_all_authenticated_mutations_enforce_csrf(world, clients, operation, proof):
    method, path, body, _, name = OPERATIONS[operation]
    actor = world.actors[name]
    api = clients(actor)
    headers = {}
    if proof == "invalid":
        headers["X-CSRF-Token"] = "not-a-valid-proof"
    elif proof == "other_session":
        headers["X-CSRF-Token"] = clients(actor, fresh=True).proof
    elif proof == "cross_site":
        headers = {"X-CSRF-Token": api.proof, "Sec-Fetch-Site": "cross-site"}
    denied(world, api, method, path, 403, headers=headers, **({"json": body} if body else {}))


@pytest.mark.matrix("AUTH-02")
@pytest.mark.parametrize("proof", ["missing", "invalid", "other_browser", "expired"])
def test_login_requires_valid_browser_bound_csrf(world, anonymous, other_anonymous, alice, proof):
    challenge = anonymous.browser.csrf()
    headers = {}
    if proof == "invalid":
        headers["X-CSRF-Token"] = "not-a-valid-proof"
    elif proof == "other_browser":
        # A real valid token for a different cookie jar still cannot log Alice in.
        headers["X-CSRF-Token"] = other_anonymous.browser.csrf()
    elif proof == "expired":
        world.now[0] += world.app.state.security.settings.csrf_seconds
        headers["X-CSRF-Token"] = challenge
    denied(world, anonymous, "POST", "/auth/login", 403, headers=headers,
           json={"username": alice.username, "password": alice.password})

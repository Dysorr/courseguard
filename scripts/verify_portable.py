"""Real HTTP authorization and restart checks in a disposable seeded database."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

import httpx
from app.database import ROOT
from app.seed import PASSWORD_KEYS
from scripts._verification import loopback_port, running_server


def main():
    with tempfile.TemporaryDirectory(prefix="courseguard-portable-") as temporary:
        env = dict(os.environ)
        env.update(COURSEGUARD_DATABASE_URL=f"sqlite:///{Path(temporary) / 'test.db'}",
                   COURSEGUARD_ENV="development", COURSEGUARD_LOCAL_HTTP="true")
        passwords = {name: secrets.token_urlsafe(32) for name in PASSWORD_KEYS}
        env.update({PASSWORD_KEYS[name]: password for name, password in passwords.items()})
        for module in ("init_db", "seed_dev"):
            subprocess.run([sys.executable, "-m", "scripts.local", module], env=env, cwd=ROOT,
                           check=True, stdout=subprocess.DEVNULL)
        env["PORT"] = loopback_port()

        def mutate(client, method, url, body=None):
            csrf = client.get("/auth/csrf").json()["csrf_token"]
            return client.request(method, url, json=body, headers={"X-CSRF-Token": csrf})

        def login(client, name):
            client.cookies.clear()
            assert mutate(client, "POST", "/auth/login", {"username": name, "password": passwords[name]}).status_code == 200

        with running_server(env) as address, httpx.Client(base_url=address, trust_env=False) as client:
            login(client, "bob")
            bob = client.get("/api/submissions").json()[0]
            assert mutate(client, "DELETE", f"/api/submissions/{bob['id']}").status_code in (200, 204)
            result = mutate(client, "POST", f"/api/assignments/{bob['assignment_id']}/submissions",
                            {"content": "Synthetic portable verification"})
            assert result.status_code == 201
            sid = result.json()["id"]
            assert client.get(f"/api/submissions/{sid}").status_code == 200
            login(client, "alice")
            assert client.get(f"/api/submissions/{sid}").status_code == 404
            assert mutate(client, "PATCH", f"/api/submissions/{sid}/grade",
                          {"grade": 88, "feedback": "Synthetic feedback"}).status_code == 403
            login(client, "instructor_b")
            assert mutate(client, "PATCH", f"/api/submissions/{sid}/grade",
                          {"grade": 88, "feedback": "Synthetic feedback"}).status_code == 404
            login(client, "instructor_a")
            assert mutate(client, "PATCH", f"/api/submissions/{sid}/grade",
                          {"grade": 88, "feedback": "Synthetic feedback"}).status_code == 200
            assert mutate(client, "POST", "/auth/logout").status_code == 200
            assert client.get("/api/me").status_code == 401

        with running_server(env) as address, httpx.Client(base_url=address, trust_env=False) as client:
            login(client, "bob")
            saved = client.get(f"/api/submissions/{sid}").json()
            assert saved["grade"] == 88 and saved["content"] == "Synthetic portable verification"
    print("PASS: real HTTP login/logout, creation/read, cross-student denial, student grading denial,")
    print("instructor course scope, grading and persistence across process restart.")


if __name__ == "__main__":
    main()

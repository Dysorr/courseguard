"""Verify documented CLI setup against a disposable DB and loopback server."""

import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.database import ROOT
from app.seed import PASSWORD_KEYS
from scripts._verification import loopback_port, running_server


def main():
    with tempfile.TemporaryDirectory(prefix="courseguard-setup-") as temporary:
        env = dict(os.environ)
        database = Path(temporary) / "clean.db"
        env.update(COURSEGUARD_DATABASE_URL=f"sqlite:///{database}",
                   COURSEGUARD_ENV="development", COURSEGUARD_LOCAL_HTTP="true")
        passwords = {name: secrets.token_urlsafe(32) for name in PASSWORD_KEYS}
        env.update({PASSWORD_KEYS[name]: value for name, value in passwords.items()})
        def run(module):
            subprocess.run([sys.executable, "-m", module], cwd=ROOT, env=env,
                           check=True, stdout=subprocess.DEVNULL)
        run("scripts.init_db")
        engine = create_engine(env["COURSEGUARD_DATABASE_URL"], poolclass=NullPool)
        with engine.connect() as db:
            assert db.scalar(text("SELECT count(*) FROM users")) == 0
        run("scripts.seed_dev")
        with engine.connect() as db:
            before = tuple(db.execute(text("SELECT * FROM users ORDER BY id")))
        run("scripts.init_db")
        run("scripts.seed_dev")
        with engine.connect() as db:
            assert tuple(db.execute(text("SELECT * FROM users ORDER BY id"))) == before
            for table, count in [("users", 5), ("courses", 2), ("assignments", 2), ("submissions", 3)]:
                assert db.scalar(text(f"SELECT count(*) FROM {table}")) == count
        engine.dispose()
        env["PORT"] = loopback_port()
        with running_server(env) as address:
            with httpx.Client(base_url=address, trust_env=False) as client:
                assert client.get("/api/me").status_code == 401
                for name in PASSWORD_KEYS:
                    proof = client.get("/auth/csrf").json()["csrf_token"]
                    response = client.post("/auth/login", headers={"X-CSRF-Token": proof},
                                           json={"username": name, "password": passwords[name]})
                    assert response.status_code == 200
                    assert client.get("/api/me").json()["username"] == name
                    assert client.get("/portal").status_code == 200
                    proof = client.get("/auth/csrf").json()["csrf_token"]
                    assert client.post("/auth/logout", headers={"X-CSRF-Token": proof}).status_code == 200
                    assert client.get("/api/me").status_code == 401
    print("PASS: clean initialization, no automatic seed, repeatable seed/hash preservation,")
    print("documented startup, all five logins/portals/logout, temporary database cleanup.")


if __name__ == "__main__":
    main()

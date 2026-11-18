import secrets

import pytest

from app.database import build_engine, initialize
from app.seed import PASSWORD_KEYS, seed


@pytest.fixture
def engine(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'test.db'}")
    initialize(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def seeded(engine, monkeypatch):
    monkeypatch.setenv("COURSEGUARD_ENV", "development")
    for key in PASSWORD_KEYS.values():
        monkeypatch.setenv(key, secrets.token_urlsafe(24))
    seed(engine)
    return engine

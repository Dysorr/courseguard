"""SQLite connections with foreign-key enforcement on every connection."""

import os
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

ROOT = Path(__file__).resolve().parent.parent


class Base(DeclarativeBase):
    pass


def build_engine(url: str | None = None):
    url = url or os.getenv("COURSEGUARD_DATABASE_URL", f"sqlite:///{ROOT / 'data/courseguard.db'}")
    parsed = make_url(url)
    if parsed.drivername != "sqlite":
        raise ValueError("CourseGuard currently supports SQLite only.")
    if parsed.database and parsed.database != ":memory:":
        Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def configure_sqlite(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


def session_factory(engine):
    return sessionmaker(engine, expire_on_commit=False)


def initialize(engine):
    from app import models  # noqa: F401: register all tables

    Base.metadata.create_all(engine)
    # Additive, repeatable upgrade for existing milestone-1/2 SQLite stores.
    # create_all alone intentionally never alters existing tables.
    with engine.begin() as connection:
        columns = {column["name"] for column in inspect(connection).get_columns("submissions")}
        if "feedback" not in columns:
            connection.execute(text("ALTER TABLE submissions ADD COLUMN feedback TEXT"))

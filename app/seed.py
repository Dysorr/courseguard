"""Explicit, transactional development fixtures; never invoked at app startup."""

import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assignment, Course, Enrollment, InstructorAssignment, Submission, User
from app.passwords import hash_password

PASSWORD_KEYS = {
    "alice": "DEV_ALICE_PASSWORD",
    "bob": "DEV_BOB_PASSWORD",
    "charlie": "DEV_CHARLIE_PASSWORD",
    "instructor_a": "DEV_INSTRUCTOR_A_PASSWORD",
    "instructor_b": "DEV_INSTRUCTOR_B_PASSWORD",
}


def seed(engine):
    if os.getenv("COURSEGUARD_ENV", "development") != "development":
        raise ValueError("Development seeding is disabled outside development.")
    passwords = {name: os.getenv(key, "") for name, key in PASSWORD_KEYS.items()}
    missing = [key for name, key in PASSWORD_KEYS.items() if len(passwords[name]) < 12]
    if missing:
        raise ValueError("Set development passwords of at least 12 characters: " + ", ".join(missing))

    with Session(engine) as session, session.begin():
        def ensure(model, match, **values):
            row = session.scalar(select(model).filter_by(**match))
            if row is None:
                row = model(**match, **values)
                session.add(row)
                session.flush()
            return row

        users = {}
        for username, name, role in [
            ("alice", "Alice", "student"), ("bob", "Bob", "student"),
            ("charlie", "Charlie", "student"),
            ("instructor_a", "Instructor A", "instructor"),
            ("instructor_b", "Instructor B", "instructor"),
        ]:
            existing = session.scalar(select(User).where(User.username == username))
            users[username] = existing or ensure(
                User, {"username": username}, display_name=name, role=role,
                password_hash=hash_password(passwords[username]),
            )
        a = ensure(Course, {"code": "COURSE-A"}, title="Course A · API Security")
        b = ensure(Course, {"code": "COURSE-B"}, title="Course B · Secure Development")
        for student, course in [("alice", a), ("bob", a), ("charlie", b)]:
            ensure(Enrollment, {"student_id": users[student].id, "course_id": course.id})
        for instructor, course in [("instructor_a", a), ("instructor_b", b)]:
            ensure(InstructorAssignment, {"instructor_id": users[instructor].id, "course_id": course.id})
        for course, title, students in [
            (a, "Object-level authorization", ["alice", "bob"]),
            (b, "Trust boundaries", ["charlie"]),
        ]:
            assignment = ensure(
                Assignment, {"course_id": course.id, "title": title},
                description="Development fixture: explain the security boundary and how to test it.",
            )
            for student in students:
                ensure(
                    Submission,
                    {"assignment_id": assignment.id, "student_id": users[student].id},
                    content=f"Development example submitted by {users[student].display_name}.",
                    grade=90 if student == "alice" else None,
                )

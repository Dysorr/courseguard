"""Allowlisted audit fields only. Never accept a request body or arbitrary metadata."""

from datetime import UTC, datetime
import re
import uuid

from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.models import AuditEvent


def add_event(db, *, actor_id, action, resource_type, resource_id, outcome, request_id):
    db.add(AuditEvent(
        timestamp=datetime.now(UTC).isoformat(timespec="microseconds"),
        actor_id=actor_id, action=action, resource_type=resource_type,
        resource_id=resource_id, outcome=outcome, request_id=request_id,
    ))


def mutation_event(db, identity, action, resource_id):
    add_event(db, actor_id=identity.id, action=action, resource_type="submission",
              resource_id=resource_id, outcome="success",
              request_id=db.info.get("request_id") or uuid.uuid4().hex)


def resource_reference(path):
    """Classify fixed routes; never store raw paths, queries, headers or bodies."""
    for pattern, resource_type in [
        (r"/(?:api|portal)/submissions/([0-9]+)(?:/(?:grade|edit|delete))?/?", "submission"),
        (r"/(?:api|portal)/assignments/([0-9]+)(?:/submissions)?/?", "assignment"),
        (r"/api/courses/([0-9]+)/assignments/?", "course"),
    ]:
        match = re.fullmatch(pattern, path)
        if match:
            value = match[1]
            resource_id = int(value) if len(value) <= 19 else None
            if resource_id is not None and resource_id > 9223372036854775807:
                resource_id = None
            return resource_type, resource_id
    if path.startswith("/auth/") or path == "/login":
        return "authentication", None
    return "application", None


def record_request_event(request, response):
    """Failures/denials use their own committed transaction after rollback."""
    path, status = request.url.path, response.status_code
    identity = request.state.identity
    actor_id = getattr(request.state, "audit_actor_id", None)
    if actor_id is None and identity:
        actor_id = identity.id
    events = []
    if path == "/auth/login" and status not in {200, 303}:
        events.append(("login.failure", "authentication", None, "failure"))
    if status in {401, 403, 404} and (
        path.startswith(("/api/", "/portal", "/auth/"))
    ):
        kind, reference = resource_reference(path)
        events.append(("authorization.denied", kind, reference, "denied"))
    if status == 409:
        kind, reference = resource_reference(path)
        if kind == "assignment":
            events.append(("submission.create", kind, reference, "conflict"))
    if not events:
        return
    with Session(request.app.state.engine) as db, db.begin():
        for action, kind, reference, outcome in events:
            add_event(db, actor_id=actor_id, action=action, resource_type=kind,
                      resource_id=reference, outcome=outcome, request_id=request.state.request_id)


async def audit_response(request, response):
    await run_in_threadpool(record_request_event, request, response)

# CourseGuard security audit events

Audit records are stored in the local SQLite audit_events table. No public
or student/instructor endpoint exposes the audit table. Database operators
can inspect it using read-only SQLite queries.

## Recorded fields

- timestamp: ISO-8601 UTC with an explicit +00:00 offset
- actor_id: database user ID when known; NULL for unidentified requests
- action: fixed application action name, never a client-provided string
- resource_type and resource_id: a fixed kind plus a numeric reference when known
- outcome: success, failure, denied, or conflict
- request_id: server-generated random request identifier, also returned as X-Request-ID

Caller-provided request identifiers are deliberately ignored. Paths are
classified into fixed resource types; raw URLs, query strings, request
headers, form values, and JSON bodies are never stored in audit events.

## Events

- login.success: credential verification followed by session issuance
- login.failure: rejected login, including credential, CSRF, validation, and throttle failures
- logout.success: explicit session revocation
- submission.create / submission.edit / submission.delete: committed student mutations
- grade.change: committed instructor grade/feedback update or grade clearing
- authorization.denied: 401/403/404 data, browser-action, or authentication denial
- submission.create with conflict outcome: duplicate attempt (resource is the assignment)

Login success records a known actor. A failed password for an existing
username records its database user ID after lookup; an unknown username,
throttled pre-lookup attempt, or rejected pre-login proof may have no actor.
An inaccessible object and a nonexistent object deliberately produce the
same denial event shape and generic 404 response; logging does not expose
that distinction to clients.

## Excluded data

Events never include passwords or hashes of passwords, raw or hashed session
tokens, CSRF values, username input, submission content, or instructor feedback.
Old/new grades are also not copied into audit payloads. Actor/resource IDs
are sufficient to reference the operation; audit records remain when a
submission is deleted. IDs have no cascading foreign keys in the audit table.

## Transaction and failure policy

Submission writes and their success audit events commit in a single SQLAlchemy
transaction. Session issuance and login-success auditing are atomic; logout
revocation and its event are atomic too. If an audit write fails, the related
data/session mutation does not commit.

Denied requests and duplicate conflicts roll back resource work first, then
record the security event in a separate transaction. Failed attempts therefore
remain auditable without creating a false successful mutation event.
If denial/failure audit storage is unavailable, return 503 rather than silently
dropping the event. Unexpected infrastructure failures remain failures, not 409.

This is an application audit trail, not tamper-proof external logging. A
database administrator can alter local rows; durable off-host collection,
retention policies, alerting, volume limits, and multi-instance operations are
not implemented. Back up and protect the database before real deployment.

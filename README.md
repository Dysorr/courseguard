# PermitLab

![PermitLab Petra Gateway logo](app/static/images/permitlab-petra-gateway.png)

## Petra Modern interface

A Jordan-inspired theme combines sandstone backgrounds, charcoal text, copper
actions and emerald status indicators. Serif headings, arched brand details and
subtle geometric trim extend across the overview, sign-in, student/instructor
workspaces, documentation and application error pages. Fonts and styling are
served locally, with responsive layouts and visible keyboard focus states.

![PermitLab overview in the Petra Modern theme](docs/images/petra-overview.jpg)

## Updating an existing installation

The project now uses `PERMITLAB_*` environment variables; update existing
deployment settings and private `.env` files to match `.env.example`.
The default database filename is `data/permitlab.db`. To preserve an existing
database, set `PERMITLAB_DATABASE_URL` to its current path before starting;
the rename does not move or delete database files. Cookie names have changed,
so users must sign in again. API clients using the stale-page identity guard
must send `X-PermitLab-User`.

## Standalone quick start

Requires Python **3.12** and uv **0.13.4**. Install uv with
`python -m pip install uv==0.13.4` (on Windows use `py -3.12 -m pip`).
Run from the extracted `permitlab` directory. No Node, frontend build,
PostgreSQL, Docker or cloud account is required.

Linux/macOS:
```sh
uv sync --frozen
cp .env.example .env
# Edit .env as described below before seeding.
uv run --frozen python -m scripts.local init_db
uv run --frozen python -m scripts.local seed_dev
uv run --frozen python -m scripts.local start
```

Windows PowerShell:
```powershell
uv sync --frozen
Copy-Item .env.example .env
notepad .env
uv run --frozen python -m scripts.local init_db
uv run --frozen python -m scripts.local seed_dev
uv run --frozen python -m scripts.local start
```

In `.env`, set `PERMITLAB_LOCAL_HTTP=true` **only** for local HTTP and
choose separate synthetic passwords of at least 12 characters for all five
`DEV_*_PASSWORD` entries. Open `http://127.0.0.1:8080`. Usernames are
`alice`, `bob`, `charlie`, `instructor_a`, `instructor_b`.
Seeding is explicit and repeatable; it never resets an existing password.
Alice's seeded submission is graded. Bob's and Charlie's are ungraded.
Delete Bob's own ungraded submission if you want to demonstrate creating
a new one for the same assignment.

The loader accepts plain `KEY=value`, not shell expressions or quoted values.
It loads `.env` only when explicitly using `scripts.local`; exported environment
variables take precedence. Keep `.env` private. The database defaults to
`data/permitlab.db`; optional `PERMITLAB_DATABASE_URL` supports SQLite only.
Templates, CSS and JavaScript are included and served directly, without a build.

Tests (same commands on both platforms):
```sh
uv run --frozen python -m pytest -q
uv run --frozen python -m scripts.local verify_setup
uv run --frozen python -m scripts.local verify_portable
```

For HTTPS hosting use `PERMITLAB_LOCAL_HTTP=false`,
`PERMITLAB_ENV=production`, a persistent SQLite directory and a trusted
TLS reverse proxy forwarding to the configured `PORT`. Never use localhost
HTTP mode in production. The app is mounted at `/`, not a subpath.
Do not run the development seed in production.

See [export checklist](EXPORT_CHECKLIST.md) and
[portability audit](docs/portability.md) for included files, migration details,
executed checks and platform limitations.

A standalone cybersecurity portfolio lab: a university assignment portal for
testing, implementing, and verifying API authorization.

**Milestones 1–3:** scaffold, SQLite schema, development fixtures, startup,
session authentication, course-scoped APIs, feedback, transactional auditing,
and an API-backed student/instructor interface.
Do not use real student data or treat this as a production learning platform.

**Windows verification:** the renamed project passed 234 tests in 62.21 seconds.
Both live HTTP setup and portability checks passed, including authorization
and restart persistence.
See [validation](docs/validation.md) for the checks and environment.

## Architecture

```text
Browser (Jinja2 + progressively enhanced JavaScript) / HTTP API client
                         |
                         v
FastAPI middleware: database session identity, CSRF, stale-page identity guard
                         |
             +-----------+-----------+
             |                       |
      Strict JSON routes      Server-rendered forms
             +-----------+-----------+
                         |
Shared resource policy: student ownership / enrollment / instructor assignment
                         |
SQLAlchemy transactions: explicit field writes + success audit event
                         |
SQLite: users, hashed sessions, courses, memberships, assignments, submissions
        unique student/assignment constraint + grade checks + audit records
```

Failed authorization/conflict audit events are committed separately after
resource rollback. Argon2id verifies passwords; raw session tokens are not
stored. There is no React, Express or PostgreSQL dependency in PermitLab.

## Roles and authorization summary

| Action | Student | Instructor |
| --- | --- | --- |
| Courses / assignments | Enrolled courses | Assigned courses |
| Read submissions | Own only | Assigned courses |
| Create submission | Self, enrolled course | Forbidden |
| Edit / delete | Own, ungraded only | Forbidden |
| Grade / feedback | Forbidden | Assigned courses only |
| Supply role / owner through request | Rejected | Rejected |

Grade zero counts as graded. Lists and individual lookups share the same
scope; changing an ID never supplies authority. The full
[authorization matrix](docs/authorization-matrix.md) defines 401/403/404/422/409
behavior and stable test-mapping IDs.

## Portfolio reading guide

- [Case study](docs/case-study.md): requirements, lab defects, evidence, fixes and lessons.
- [Findings](docs/findings.md): complete technical findings and redacted captures.
- [Validation](docs/validation.md): executed commands/results and explicit limits.
- [Three-minute demonstration](docs/demo-script.md): target timings and preparation.
- [Screenshot checklist and CV bullets](docs/portfolio-materials.md).

## Stack and dependency versions

Python 3.12.12; FastAPI 0.163.1; SQLAlchemy 2.1.8; Pydantic 2.14.3;
Jinja2 3.1.6; Uvicorn 0.54.0; pytest 9.2.0; HTTPX 0.28.1.
Authentication uses argon2-cffi 25.1.0 and python-multipart 0.0.33.
`uv.lock` records the complete resolved dependency graph; `requirements.txt`
pins the direct dependencies for pip users. `pyproject.toml` is the package manifest.
CI exports and installs every locked dependency with hash verification; it
uses Python 3.12.12 and uv 0.13.4 without a virtual environment.

## Equivalent local setup

Use Python 3.12 and your Python package manager:

```sh
python -m pip install -r requirements.txt
python -m scripts.init_db
PERMITLAB_LOCAL_HTTP=true python -m scripts.start
```

Startup initializes missing tables without seeding accounts. The default database
is `data/permitlab.db`. The overview is at `/`, JSON readiness at `/healthz`,
and the API contract at `/openapi.json`.

Visit `http://localhost:8080` or `http://127.0.0.1:8080`. Local HTTP must be
explicitly enabled; it is restricted to loopback hostnames and forbidden in
production. Default startup uses Secure cookies
for HTTPS. To choose a different port, export `PORT`
before startup. For the fully recorded dependency graph, use the same
lockfile export as CI, without a virtual environment:

```sh
uv export --frozen --no-dev --no-emit-project --format requirements-txt \
  --output-file /tmp/permitlab-requirements.txt
uv pip install --system --require-hashes -r /tmp/permitlab-requirements.txt
PERMITLAB_LOCAL_HTTP=true python -m scripts.start
```

Configuration is explicit; `.env.example` is a reference, not an auto-loaded
file. `PERMITLAB_DATABASE_URL` optionally selects a separate SQLite file;
`PERMITLAB_ENV` defaults to development; `PERMITLAB_SESSION_SECONDS`
defaults to 3600; `PORT` defaults to 8080. Do not enable
`PERMITLAB_LOCAL_HTTP` for an HTTPS deployment.

## Explicit development seed

1. Initialize the database using `python -m scripts.init_db`.
2. Set all five password variables listed in `.env.example` in your local
   environment. Use distinct passwords of at least 12
   characters. Never paste passwords into source, documentation, or chat.
   `.env.example` is a variable reference only; `.env` files are not loaded automatically.
3. Run:

```sh
python -m scripts.seed_dev
```

Seeding is permitted only with `PERMITLAB_ENV=development` (the local
default). Missing/short passwords cause a nonzero exit before any writes.
The command expects initialized tables and is transactional. Reruns preserve
existing records, password hashes, submission text, and grades; it is not a
password rotation or data reset command. Do not delete the database to rerun it.

Clearly labeled development dataset on a fresh database:

| Username | Role | Membership |
|---|---|---|
| alice | student | Course A |
| bob | student | Course A |
| charlie | student | Course B |
| instructor_a | instructor | Course A |
| instructor_b | instructor | Course B |

Two assignments and three text submissions span both courses. Alice has
grade 90; Bob and Charlie are ungraded (`NULL`). New passwords are salted
Argon2id hashes, never plaintext. Existing milestone-1 scrypt hashes are upgraded
on valid login without resetting credentials.

## Sign in and use the portal

After seeding, open `/login` and enter a seeded account's username and the
password you supplied through its environment variable. The `/portal` interface
shows only available courses, course assignments, and readable submissions.
The interface reads actual JSON API responses and provides permitted
create/edit/delete or grade/feedback actions. Its sign-out button revokes the session.
Graded student work is read-only; instructors cannot edit student text.
Server-rendered forms remain available when JavaScript is disabled and use
the same authorization and mutation services. API failures keep unsaved drafts;
refresh/navigation warns before discarding them. Successful writes reload persisted data.

Every `/api` data endpoint requires an active session. JSON clients first fetch
`GET /auth/csrf` with a cookie jar, then send its `csrf_token` as `X-CSRF-Token`
to `POST /auth/login` with a JSON username/password body. Preserve the resulting
cookies. Fetch `/auth/csrf` again after login to get the new session-bound proof
for all POST/PATCH/DELETE requests, including `POST /auth/logout`.
Never put credentials or session tokens in URLs or source-controlled scripts.

### API usage example

Run this Python example locally against a **synthetic-data** server started
with explicit loopback HTTP mode. It prompts for a seeded account's password,
keeps cookies/proofs in memory, and prints no authentication response or tokens.
Use the HTTPS origin instead for Secure-cookie deployments.

```python
from getpass import getpass
import httpx

with httpx.Client(base_url="http://127.0.0.1:8080") as client:
    proof = client.get("/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/auth/login", headers={"X-CSRF-Token": proof},
        json={"username": "alice", "password": getpass("Alice password: ")},
    )
    response.raise_for_status()
    submissions = client.get("/api/submissions")
    submissions.raise_for_status()
    print(submissions.json())  # Alice's synthetic records only.
    proof = client.get("/auth/csrf").json()["csrf_token"]
    response = client.post("/auth/logout", headers={"X-CSRF-Token": proof})
    response.raise_for_status()
    assert client.get("/api/me").status_code == 401
```

JSON body examples, after login and with valid session-bound CSRF:

| Request | Body | Authorized caller / expected outcome |
| --- | --- | --- |
| `POST /api/assignments/<assignment_id>/submissions` | `{"content":"Synthetic answer"}` | Enrolled student, no prior submission: 201 |
| `PATCH /api/submissions/<submission_id>` | `{"content":"Synthetic revision"}` | Owner of ungraded work: 200 |
| `PATCH /api/submissions/<submission_id>/grade` | `{"grade":84,"feedback":"Synthetic feedback"}` | Assigned instructor: 200; student: 403 |
| `PATCH /api/submissions/<submission_id>` | `{"content":"Synthetic revision","grade":100}` | Student: 422, unchanged protected data |

Angle-bracket IDs are **placeholders**, not measured values or runnable URLs.
Use IDs from your own synthetic dataset. Never publish cookie jars, raw
request headers, passwords, session/CSRF values, or real student responses.

Read `docs/authentication.md` for the authentication/authorization distinction,
cookie configuration, session expiry, CSRF protocol, legacy hash upgrade, and
the login limiter's single-process/proxy/deployment limits.
Read `docs/authorization-matrix.md` for exact access rules and status codes.
Read `docs/api.md` for endpoint schemas and `docs/auditing.md` for audit events,
transaction guarantees, request IDs, excluded data, and operational limits.

## Schema upgrades and audit storage

`python -m scripts.init_db` now adds the nullable feedback column to existing
PermitLab SQLite submissions without deleting data, and creates the audit
table if needed. Repeated runs are safe. This is a narrowly scoped additive
upgrade, not a general-purpose migration framework.

Security events are stored in `audit_events` with UTC timestamp, known actor,
fixed action, resource reference, outcome, and server-generated request ID.
Responses include the same identifier in `X-Request-ID`; caller-provided IDs
are not trusted. The audit table is not exposed to students or instructors.
Events never contain passwords, password hashes, session/CSRF tokens,
submission text, or feedback.

Every submission mutation and its success audit event commit atomically.
The unique database constraint handles duplicate races as 409 without partial
records or false success events. Failure/denial events are recorded separately
after rollback. Local audit storage is not tamper-proof external logging.

## Checks

```sh
python -m pytest -q
python -m compileall -q app scripts tests
python -m scripts.verify_setup
```

`verify_setup` executes initialization, repeated explicit seeding, and startup
against a new disposable database and loopback HTTP server. It generates its
own synthetic passwords and verifies all five accounts, portals and logout.
It does not modify the normal development database.
The GitHub Actions definition is `.github/workflows/tests.yml`.
See `docs/validation.md` for current review results, exact local evidence and
the explicit GitHub execution status.

Tests use isolated temporary SQLite databases and randomly generated,
in-memory environment passwords; they never seed the live database.
See `PROJECT_SPEC.md` for actual results and remaining verification gaps.
Milestone 3 verification: 69 automated checks passed, including concurrent duplicates,
audit redaction, mutation rollback under audit failure, and list/detail scope.
A separate HTTPS browser journey verified student submission/edit and instructor
grade/feedback persistence, followed by the student's read-only graded view.
Only that browser journey used temporary QA records in the development store;
those records were cleaned up, preserving their audit evidence.

### Dedicated authorization integration suite

`python -m pytest -q tests/authorization` runs the actual ASGI API with a fresh
temporary SQLite database per case and explicit Alice/Bob/Charlie/instructor
fixtures. Denied mutations assert all protected database rows and fields are
unchanged, allowing only required append-only failure/denial audit evidence.
Every case maps to stable rows in `docs/authorization-matrix.md`.
See `docs/authorization-test-results.md` for the full mapping, methodology,
commands, actual execution results, and limitations.
Authorization-suite baseline: **220 passed in 38.54s** (151 dedicated authorization cases
plus 69 existing regressions), with zero failures, errors or skips.

### Recorded authorization checks

The [findings](docs/findings.md) describe the ownership, instructor role,
and protected field controls and link to captured results from synthetic
cases. Follow the [regression guide](docs/intentional-lab-guide.md) to run
the defensive tests.

## Structure

- `app/`: models, schemas, authentication, shared access policies, JSON/browser routes,
  FastAPI, Jinja2 templates, and CSS
- `tests/`: pytest + HTTPX foundation checks
- `scripts/`: explicit initialization, seed, and startup utilities
- `docs/`: intended authorization matrix, findings, and case study
- `PROJECT_SPEC.md`: scope, decisions, milestone evidence

## Important boundaries

`create_all` initializes missing tables; the initialization utility additionally
performs the documented additive feedback upgrade. Use versioned migrations
for further schema evolution. Database constraints do
not replace endpoint authorization. Local SQLite files are ignored by Git.
Production persistence, distributed login limiting, and deployment hardening
remain out of scope; do not present this development lab as a production-ready
university portal. Public pages contain no live application records or record
counts. Allowlisted, synthetic, redacted lab evidence is intentionally public.

## Security design decisions

- Authentication proves identity; resource queries and action-specific role
  checks independently decide access on the server.
- Request schemas reject extra fields. Ownership comes from the session;
  editing writes content only; grading writes grade/feedback only.
- Opaque expiring sessions are hashed in SQLite; logout revokes them. Cookies
  are HttpOnly, SameSite=Lax and Secure by default; CSRF also covers login/logout.
- Student writes require `grade IS NULL` at the SQL write, not just in the UI.
- Duplicate protection is a database constraint, not an optimistic pre-check.
- Success audit events are atomic with mutations; logs exclude credentials,
  tokens, submission text and feedback. Response DTOs exclude password hashes.
- Intentional vulnerability exercises run only in disposable local test
  processes, never behind a remote runtime toggle.

## AI assistance and verification provenance

AI tools assisted with implementation, tests, review, debugging and these
materials. Local automated/API checks, temporary-database setup checks,
browser-assisted journeys and screenshot inspection are recorded in
[validation](docs/validation.md). Those agent/tool checks must **not** be
described as independent human testing.

**Human verification recorded so far:** no independent human code review,
manual test sign-off or timed presentation rehearsal is evidenced in this
project record. Before publishing, the owner should inspect the implementation
and captures, rerun the documented checks, verify the demonstration personally,
and approve the CV wording. Record who checked what and when only after it
actually happens; do not fill this gap with an invented reviewer or result.

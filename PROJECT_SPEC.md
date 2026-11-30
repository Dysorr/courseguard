# PermitLab project specification

## Purpose and stack
Build a university assignment portal and demonstrate how to test, implement,
and verify API authorization. Use Python/FastAPI, SQLAlchemy/SQLite, Pydantic,
pytest/HTTPX, and server-rendered Jinja2. Use the Petra Modern theme: sandstone, charcoal, copper and emerald.
Dependency versions and startup instructions are recorded in README.md,
requirements.txt, pyproject.toml, and uv.lock.

## Milestone 1 scope
- Application scaffold in app/, tests/, scripts/, docs/.
- Students and instructors; courses; enrollments; instructor course
  assignments; course assignments; student text submissions.
- Database-enforced one submission per student per assignment.
- Grades nullable, strictly integer 0–100 at schema and database boundaries.
- Explicit, repeatable initialization and transactional development seeding.
- Alice/Bob in A, Charlie in B, instructors independently assigned to A/B.
- Environment-provided passwords only; no committed passwords.
- Local startup commands, health endpoint, and status interface.

## Implementation choices
- Python runs directly in the existing generic service, replacing its unused
  starter run command, without introducing a second frontend framework.
- SQLite foreign keys are enabled for each connection.
- Membership composite primary keys and submission uniqueness prevent duplicates.
- Seed runs preserve existing data and hashes; passwords are salted scrypt.
- Startup invokes initialization, never seeding. Importing the app does not
  create tables. Readiness returns 503 for missing tables.
- The public interface exposes aggregate counts only. No authentication,
  course listing, submission CRUD, or grading API is exposed prematurely.
- Authorization matrix is proposed policy, not implemented security.

## Milestone 1 check results (historical)
- `python -m pytest -q`: **22 passed** in 6.45 seconds. Includes isolated
  initialization, seed command reruns, expected memberships and counts,
  preservation of edits/hashes, scrypt verification, missing-password and
  production seed refusal, uniqueness, grade checks, foreign keys, role
  checks, Pydantic validation, HTTPX health and documentation requests,
  absence of protected resource APIs, and uninitialized-database responses.
- `python -m compileall -q app scripts tests`: passed.
- `uv lock --check`: passed; 27 resolved packages.
- `git diff --check`: passed.
- Managed development workflow: started successfully with Uvicorn on port 8080.
- Proxied `GET /healthz`: HTTP 200 with
  `{"status":"ok","database":"ready","milestone":1}`.
- Desktop screenshot: status page rendered in navy, white, and teal,
  displaying the truthful empty-database state and development warning.
- Mobile full-page screenshot at 390px: navigation, counts, setup commands,
  documentation link, and footer rendered without horizontal overflow.
- Live startup initialized the database without seeding. Seed commands
  were run twice against an isolated temporary database and left exactly
  5 users, 2 courses, 3 enrollments, 2 instructor assignments, 2 assignments,
  and 3 submissions, with no duplication.
- An initial test incorrectly reused an expired ORM object after closing
  its session; the test now captures its ID inside the session.
- Initial managed startup revealed artifact-relative working directories;
  an explicit repository-root launcher fixed startup.

## Milestone 2: authentication and authorization

The authorization matrix was updated first, before implementing protected
application routes. The current contract is docs/authorization-matrix.md.

Implemented:
- Login/logout with maintained argon2-cffi Argon2id password hashing.
- Cryptographically random opaque sessions; only SHA-256 token hashes stored.
- Absolute session expiry, database revocation on logout, secure cookie defaults.
- Explicit loopback-only HTTP mode, refused in production.
- Expiring pre-login CSRF challenges and independent session-bound CSRF proofs
  on every mutation, including login, logout, and server-rendered browser forms.
- Generic credential failures and bounded IP/username login throttling.
- Server-derived identity and live role/membership checks.
- Scoped assignment views; student-only self-submission creation; own ungraded
  edits/deletion; assigned-course instructor grading without text-edit permission.
- Strict request schemas reject role, owner, assignment, and grade over-posting.
- Consistent 401/403/404/422/409 responses; throttling returns 429.
- Public pages no longer display database aggregate counts.
- Accessible login, logout, and authorized server-rendered portal actions.

Important choices:
- JSON APIs and browser forms call the same resource policy layer.
- Membership scopes assignment access and creation; ownership scopes existing
  student submission reads/edits. A zero grade is graded, not “ungraded.”
- Student SQL mutation predicates require grade IS NULL to close stale-form races.
- Current role is loaded from the database on each request, never from a client claim.
- New authentication tables are added by repeatable initialization without
  destructive schema replacement. Existing records remain intact.
- Legacy scrypt hashes upgrade on valid login; seed reruns do not reset passwords.
- Throttling is a documented single-process defense, not a distributed guarantee.
- HTTPS cookies are the default even behind a TLS-terminating proxy; a forwarded
  header cannot silently disable Secure.

Verification:
- Full foundation/access suite: `python -m pytest -q` — **46 passed** in 25.29s.
- Focused follow-up after adding edge cases and making the unauthenticated
  portal return a 401 login page: **9 passed** in 3.93s. One test was repeated,
  so **54 distinct tests** passed across both runs.
- Coverage includes valid/invalid login, Argon2 hashes and legacy upgrade,
  hashed tokens at rest, cookie flags, session expiry, logout replay,
  pre-login and session CSRF, unauthenticated data/mutations, instructor
  course boundaries, graded work (including zero), owner/role over-posting,
  server-side membership changes, duplicate submissions, and browser form
  login/create/edit/delete/grade/logout paths through HTTPX.
- Login limiter edge checks covered account/IP budgets, window recovery,
  and fail-closed capacity limits; invalid password hashes failed closed.
- Python compilation, lockfile validation (32 packages), and whitespace
  checks passed.
- Managed service restarted cleanly. Proxied health returned HTTP 200,
  unauthenticated JSON reads and writes returned 401, and the signed-out
  portal returned 401. Authentication documentation returned HTTP 200.
- A desktop screenshot confirmed the login page rendered with labeled
  username/password fields and the existing navy/white/teal interface.
- No live credentials were used or displayed. Signed-in forms were tested
  with isolated HTTPX clients, not a live interactive browser session.

## Milestone 3: API, feedback, audit events, and interface

Implemented all requested routes, including /api/courses and
/api/courses/{course_id}/assignments. Lists and individual lookups share
authorized query scopes. Compatible existing assignment endpoints remain.

Request/response choices:
- Separate strict SubmissionCreate and SubmissionEdit content schemas.
- GradeUpdate accepts grade and optional feedback; omitted feedback is
  preserved, while null/empty clears it. Only assigned instructors may change it.
- Server-derived ownership and server-resolved assignment/course membership.
- Explicit response models include only intended fields.
- Strict positive 64-bit resource IDs; unexpected fields return 422.

Transactions and audit choices:
- Explicit transaction contexts cover submission writes and success events.
- Database uniqueness controls duplicates, including simultaneous requests.
- Only unique-constraint errors become 409; unrelated errors remain failures.
- Audit events include UTC timestamp, known actor, action, numeric resource
  reference, outcome, and server-generated request ID returned in X-Request-ID.
- Login success/failure, logout, submission create/edit/delete, grading, denials,
  and duplicate conflicts are recorded without passwords, tokens, content,
  feedback, raw paths, or arbitrary request metadata.
- Denial/failure events use independent transactions after resource rollback.
- Existing SQLite databases get a repeatable, data-preserving nullable-feedback
  column upgrade; no database replacement or destructive reset is performed.

Interface:
- Available courses and course-specific assignment navigation.
- Student submission list, creation, editor and confirmed deletion.
- Instructor review, grade and feedback editing.
- JSON API-backed rendering/mutations, database-backed Jinja2 fallbacks,
  persisted state after save/reload, preserved drafts on failed requests,
  and explicit warnings before discarding unsaved work.

Verification:
- `python -m pytest -q`: **69 passed** in 38.24 seconds.
- Python compilation, JavaScript syntax check, and whitespace check passed.
- New checks covered all five seeded identities, course/submission list-detail
  consistency, explicit OpenAPI field contracts, feedback scope and clearing,
  required audit fields/redaction/correlation, create/edit/delete/grade rollback
  under audit failure, two concurrent duplicate attempts (201 + 409), additive
  feedback migration, scoped HTML, escaping, and grade/feedback form persistence.
- HTTPS browser journey passed: student login → course-scoped assignment →
  submission creation → persisted edit → logout → instructor login →
  grade 84 with feedback → persisted reload → student login showing the
  persisted grade/feedback and read-only state with no editor/delete controls.
- The browser loaded actual JSON responses and did not show the unrelated QA
  course or submission. The browser error recorder observed no failed API
  calls or JavaScript errors after injection; first-load errors before its
  injection were not recorded.
- Temporary QA users, memberships, courses, assignments, submissions, and
  revoked sessions were removed in a foreign-key-safe transaction. No
  preexisting records were altered. Nine security audit events were preserved;
  temporary login challenges remain until normal expiry cleanup.
- Signed-in student and instructor screenshots were inspected.
- Final managed-service restart was clean. Proxied /healthz returned HTTP 200
  with milestone 3; /api/courses without a session returned 401. API/audit
  documentation rendered successfully, and X-Request-ID was present.
- Lockfile validation passed with 32 resolved packages.

## Comprehensive authorization integration suite

Added `tests/authorization/`: 151 parametrized API cases across 24 test
functions, using a fresh temporary SQLite database for every case. Explicit
Alice, Bob, Charlie, Instructor A and Instructor B fixtures are independent
of the development seed. All authenticated requests establish identity using
the actual login endpoint and cookie/session/CSRF stack; no authorization or
database calls are mocked.

Coverage:
- Object ownership, same-course and cross-course ID tampering, all five
  identities' filtered lists and consistent individual-resource scope.
- Student grading denials; assigned/unassigned instructor grading;
  instructor create/edit/delete denials, including nonexistent target IDs.
- Strict create/edit rejection of grade, feedback, owner_id, student_id,
  role and assignment_id; grading rejection of non-grading fields.
- Enrollments, duplicates, grade zero and nonzero read-only states, clearing
  grades, membership removal, and equivalent missing/inaccessible responses.
- Anonymous, exactly-expired and actually revoked/replayed sessions across
  all data operations; positive controls; login and mutation CSRF failures.

Every denied mutation snapshots every protected database row/column,
including authentication state. Only append-only non-success audit evidence
is exempt, and its request correlation is verified. Legitimate content
updates are checked to change content only.

Matrix rows now have stable IDs. Collection rejects unmarked new tests or
unknown IDs. `docs/authorization-test-results.md` maps every new test function
and its expanded cases to those rows and describes isolation and limits.

Actual verification (2026-11-15):
- `python -m pytest -q --junitxml=generated-artifacts/authorization-suite-results.xml`
  — **220 passed in 38.54s** (151 new + 69 existing), zero failures/errors/skips.
- Python compilation and whitespace checks passed.
- JUnit results verified each category's executed case count.
- All 151 new cases collected with valid matrix references; all 24 function
  counts and mappings matched the readable report and covered all 12 row IDs.
- Lockfile validation passed (32 packages); the public matrix page rendered.
- No changes to application behavior or the live development dataset.
- These are real in-process ASGI/SQLite integration checks, not new deployed
  network, interactive browser, production, or penetration-test verification.

## Not yet verified / out of scope
- Live dataset seeding with user-provided development password secrets.
- Live interactive sign-in against user-provided development accounts; regression
  tests use isolated databases and randomly generated fixture passwords.
- Production deployment, distributed throttling, durable hosting, migrations,
  proxy IP configuration, penetration testing, and security scanning.
- Real student data, file submissions, and multi-instance SQLite use.

## UI polish and final local verification

Polished existing Python templates/CSS: overview, sign-in, role-specific portal,
error pages, mobile navigation, active-page indication, keyboard focus and
empty/error states. Preserved all form fields, CSRF handling, API bindings and
authorization conditions. No React replacement or automatic live seeding.

Added escaped restricted documentation rendering, readable tables/code blocks,
additional registered documentation pages and an exact allowlist for public
synthetic redacted evidence captures served as plain text. No arbitrary file
serving or raw Markdown HTML execution. Eight focused regressions were added.

Actual verification: **235 passed in 37.12s**. Fresh-database setup and all
five account login/portal/logout checks passed, as did Python compilation,
JavaScript syntax and whitespace checks. Managed web startup was clean.
Desktop documentation and mobile login screenshots were inspected.
No fresh interactive signed-in browser run or GitHub run is claimed.
See docs/validation.md for current results and historical baselines.

## Preview link correction

The proxy-served HTML could contain absolute `http://localhost` stylesheet and
navigation URLs generated from the upstream request origin. Templates now
render URL paths, keeping assets and navigation on the browser's preview
origin. Authentication and resource policies were not changed.

`python -m pytest -q tests/test_preview.py`: **3 passed in 1.36s**.
The checks cover home, login and documentation with an upstream localhost
origin, asserting same-origin links and working stylesheets. Whitespace
checks passed. After one managed-service restart, proxied CSS returned 200,
health returned ready, logs were clean and a screenshot confirmed the styled
overview rendered. The full suite was not rerun for this template-only fix;
the earlier 223-pass result remains a historical baseline.

## Visible Preview registration correction

The user's screenshot showed “Nothing to preview yet” despite healthy HTTP
responses. The application had only API/design registrations, so the earlier
stylesheet correction did not address that separate empty-state cause.

Added a web-kind entry at `artifacts/permitlab-web`, presented at `/`, and
configured its managed `web` service to run the existing Python launcher,
not the generated React scaffold. The historical API-only registration moved
off root and its workflow was stopped, leaving one active PermitLab server.
Application code, database contents and authorization behavior were unchanged.

Verified the registry contains a web entry at root, the service starts cleanly,
the home page renders styled in a screenshot, login returns 200, health is
ready and unauthenticated `/api/me` still returns 401.
`python -m pytest -q tests/test_preview.py`: **4 passed in 1.43s**, including
a regression that asserts the visible web registration runs the Python app.
The full application suite was not rerun for this registration-only change.

## Portfolio materials

Prepared the README architecture diagram, role summary, configuration/setup
commands, safe API examples, security decisions, evidence links, limitations
and AI/human-verification provenance. Reworked the case study around the three
executed lab defects, exact evidence, fixes, regression tests and access-control
lessons. Added `docs/demo-script.md` with a three-minute target plan and
`docs/portfolio-materials.md` with a screenshot release checklist and two
draft CV bullets.

Used the recorded **223 passes in 38.69s**, not a new test/performance claim.
Explicitly left hosted CI execution, independent human review and presentation
duration unverified. Demo timings are planned, not measured.

Documentation-only verification: checked six public documents, 25 local
links, six saved evidence captures and 14 redacted request records. Persisted
capture IDs matched only the known synthetic fixture records; tested credential
patterns and authentication-table fields were absent. Whitespace checks
passed and the updated case-study page rendered in the running app.
This is a bounded public-content check, not a repository-wide secret scan.
No application code changed and the test suite was not rerun for prose edits.

## Contract review and continuous integration validation

Reviewed endpoints, policies, request/response schemas, session/CSRF handling,
audit transactions, explicit seed, duplicate races, templates and JavaScript.
Fixed stale-page cross-account submission using a server-checked page-identity
header; enabled reauthentication when a session's CSRF cookie is lost; declared
login credentials and CSRF requirements in OpenAPI. Three focused regressions
were added, each linked to the authorization matrix.

Actual results: **223 passed in 38.69s**. Fresh-database README commands,
repeated seed/hash preservation, actual startup and all five account
login/portal/logout checks passed. All three intentional vulnerability pairs
were re-executed successfully with their expected failures and fixed passes.
Lock export, installed-package compatibility, Python compilation, JavaScript
syntax and whitespace checks passed. Login screenshot and clean service logs
were inspected.

Added `.github/workflows/tests.yml` for pinned Python/uv, hash-checked locked
dependencies, synthetic CI credentials, isolated tests and setup verification.
**It has not run on GitHub.** There is no GitHub remote in this workspace.
Hosted installation and workflow syntax linting remain unverified; dependencies
were already installed locally. See `docs/validation.md` for the requirement
checklist, full commands/results and manual-versus-automated UI boundaries.

## Authorization portfolio evidence

The [security findings](docs/findings.md) cover ownership, instructor roles,
and protected fields. The repository includes the fixed application,
authorization regression tests, and redacted captures of passing tests.

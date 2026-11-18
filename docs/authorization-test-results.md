# CourseGuard authorization test results

This document records the 151-case authorization-suite baseline. The subsequent
contract review added three matrix-mapped tests in `test_validation.py`;
the latest full run is **223 passed** (154 dedicated authorization cases plus
69 existing regressions). See [validation](validation.md) for those fixes,
their matrix rows, execution evidence and CI status.

## Execution

Executed on **2026-11-15** using Python 3.12.12, pytest 9.2.0,
HTTPX 0.28.1, FastAPI 0.163.1 and the application's SQLAlchemy/SQLite backend.
The results below were read from the executed pytest run and JUnit output,
not inferred from collection or code inspection.

**220 passed in 38.54 seconds; 0 failures, 0 errors, 0 skipped.**

| Executed group | Passed |
| --- | ---: |
| New object-level authorization | 18 |
| New function-level authorization | 27 |
| New property-level authorization | 18 |
| New business rules | 16 |
| New session/CSRF security | 72 |
| **Dedicated authorization suite** | **151** |
| Existing regression suite | 69 |
| **Total** | **220** |

The 151 new cases span 24 test functions. All denied-mutation database
snapshots matched, required denial/conflict audit evidence was present, and
positive controls succeeded. No application implementation changes were
needed to make the tests pass.

Additional checks passed: all 151 cases collected with valid matrix markers;
the 24 documented function counts and row mappings matched the executed
JUnit results and source markers across all 12 matrix rows. Python compilation,
lockfile validation (32 packages), and whitespace checks also passed.

Commands (repository root):

```sh
# Whole project, including the dedicated authorization suite:
python -m pytest -q --junitxml=generated-artifacts/authorization-suite-results.xml

# Only the independently runnable authorization suite:
python -m pytest -q tests/authorization
```

`generated-artifacts/` is ignored by Git and deployment. The XML is local
machine-readable evidence; this document is the durable readable summary.

## What “against the real API” means

These tests send HTTP requests through HTTPX's ASGI transport into the actual
`create_app` application. They exercise the middleware, cookie jar, login,
CSRF validation, route dependencies, request/response schemas, shared resource
policies, ORM, SQLite constraints, transactions, and audit recording.
There are no policy stubs, forged authenticated identities, overridden
dependencies, or mocked database calls. Every authenticated client logs in
through `POST /auth/login` using Argon2-verified credentials.

This is in-process API integration testing, not a deployed-network or
interactive-browser test. The HTTPS client origin exercises Secure-cookie
handling without needing a public server or TLS certificate.

## Isolation and reproducibility

- Each test **and each parametrized case** gets a new temporary SQLite file
  from the function-scoped `engine` fixture, with foreign keys enabled.
- Explicit fixtures are named `alice`, `bob`, `charlie`, `instructor_a`, and
  `instructor_b`; they do not invoke or depend on the development seed script.
- Courses, memberships, assignments, and submissions have fixed IDs and data.
  Every test gets a fresh application, limiter, cookie jars, and injected clock.
- Clock advancement tests expiry at the exact boundary; there are no sleeps
  or wall-clock races. Revocation uses actual logout followed by cookie replay.
- Passwords are generated in memory, never read from workspace secrets or
  written to disk/environment. Only immutable Argon2 hashes/credentials are
  cached across tests to avoid repeatedly hashing fixture passwords.
- Clients are closed and engines disposed during fixture teardown. No test
  touches `data/courseguard.db`, requires seeded live users, or leaves live
  records behind.

| Fixture | Role | Membership | Initial submission |
| --- | --- | --- | --- |
| Alice (11) | student | Course A (101) | 501, assignment 1001, ungraded |
| Bob (22) | student | Course A (101) | 502, assignment 1001, ungraded |
| Charlie (33) | student | Course B (202) | 503, assignment 2001, ungraded |
| Instructor A (41) | instructor | Assigned Course A | None |
| Instructor B (42) | instructor | Assigned Course B | None |

Assignments 1002 (A) and 2002 (B) start without submissions. Existing
submissions have distinct content and nonempty feedback so unexpected resets
are detectable. Graded-state tests first grade through the real instructor API,
including grade zero; their setup does not bypass the grading endpoint.

## Database invariance for denied requests

The shared `denied` assertion snapshots **every column of every row in every
application and authentication table**, ordered by primary key, immediately
before and after the HTTP request. It checks the status as well as exact
database equality. This includes:

- submission IDs, content, grade, feedback, owner and assignment;
- every user's role and password hash;
- course/assignment definitions and student/instructor memberships;
- session hashes, CSRF hashes, expiry/revocation, and login challenges.

The sole exception is `audit_events`, because rejecting an unauthorized
request is required to write security evidence. Its existing rows must remain
unchanged, new rows must have a non-success outcome, and each new row must
match the response's request ID. A 401/403/404 denial or 409 conflict must
actually append evidence. A 422 schema rejection need not append an event.
Thus “unchanged” does not incorrectly mean suppressing required audit records.

Every denied mutation in the dedicated suite uses this assertion, including
login/logout, invalid sessions, missing/foreign CSRF, duplicate conflicts,
over-posting, graded work, wrong owners, and wrong instructor courses.

## Test-to-matrix traceability

Every expanded case inherits the matrix rows shown below. The collection hook
rejects tests without `matrix` markers or with IDs absent from
`docs/authorization-matrix.md`. Module-wide markers apply to all cases.

### Object-level authorization — `test_objects.py`

| Test | Cases | Matrix rows |
| --- | ---: | --- |
| `test_alice_reads_her_own_submission` | 1 | SUB-02 |
| `test_alice_cannot_read_other_or_missing_submissions` | 3 | SUB-02 |
| `test_alice_cannot_mutate_other_submissions` | 4 | SUB-03, SUB-04 |
| `test_lists_and_changed_detail_ids_have_identical_scope` | 5 | SUB-02 |
| `test_course_and_assignment_lists_resist_id_changes` | 5 | COURSE-01, COURSE-02 |

### Function-level authorization — `test_functions.py`

| Test | Cases | Matrix rows |
| --- | ---: | --- |
| `test_students_cannot_grade_even_when_ids_change` | 6 | GRADE-01 |
| `test_assigned_instructor_can_grade_without_editing_content` | 3 | GRADE-01 |
| `test_unassigned_instructor_cannot_grade` | 2 | GRADE-01 |
| `test_instructors_cannot_create_student_submissions` | 6 | SUB-01 |
| `test_instructors_cannot_edit_or_delete_student_content` | 8 | SUB-03, SUB-04 |
| `test_assignment_removal_takes_effect_in_existing_session` | 1 | GRADE-01, SUB-02 |
| `test_client_identity_claims_cannot_promote_alice` | 1 | PROP-01, AUTH-01, GRADE-01 |

### Property-level authorization — `test_properties.py`

| Test | Cases | Matrix rows |
| --- | ---: | --- |
| `test_student_overposting_is_rejected_without_any_write` | 12 | PROP-01, SUB-01, SUB-03 |
| `test_grading_schema_rejects_student_content_and_identity_fields` | 5 | PROP-01, GRADE-01 |
| `test_permitted_content_edit_changes_only_content` | 1 | PROP-01, SUB-03 |

The 12 student cases cover all six fields (`grade`, `feedback`, `owner_id`,
`student_id`, `role`, `assignment_id`) separately for both creation and editing.
Each payload otherwise contains valid content and targets accessible,
ungraded/nonduplicate work, avoiding misleading failures from other rules.

### Business rules — `test_business_rules.py`

| Test | Cases | Matrix rows |
| --- | ---: | --- |
| `test_unenrolled_students_cannot_submit` | 3 | SUB-01 |
| `test_creation_duplicate_conflict_edit_and_delete_positive_controls` | 1 | SUB-01, SUB-03, SUB-04, RULE-01 |
| `test_graded_submissions_are_read_only_until_instructor_clears_grade` | 4 | SUB-05, SUB-03, SUB-04, GRADE-01 |
| `test_removed_enrollment_blocks_new_work_but_not_owned_reads` | 1 | COURSE-02, SUB-01, SUB-02 |
| `test_missing_and_inaccessible_resources_return_identical_errors` | 7 | COURSE-02, SUB-01, SUB-02, SUB-03, SUB-04, GRADE-01 |

Missing and inaccessible IDs produce the same 404 JSON body for course,
assignment, submission, create, edit, delete and grade requests by otherwise
permitted roles. Wrong-role requests instead get 403 even for nonexistent IDs.
Duplicate retries retain exactly one row and permit a later edit/delete.

### Session security — `test_sessions.py`

| Test | Cases | Matrix rows |
| --- | ---: | --- |
| `test_every_data_route_denies_inactive_sessions` | 36 | AUTH-01 |
| `test_active_sessions_and_valid_csrf_allow_legitimate_routes` | 12 | AUTH-01, AUTH-02 |
| `test_all_authenticated_mutations_enforce_csrf` | 20 | AUTH-02 |
| `test_login_requires_valid_browser_bound_csrf` | 4 | AUTH-02 |

The 36 denial cases cover 12 routes/operations × anonymous, expired and revoked
sessions. Each has an independent active-session positive control with valid
input and an authorized actor. The 20 CSRF cases cover create, edit, delete,
grade and logout × missing, invalid, foreign-session and cross-site proofs.
Login separately rejects missing, invalid, foreign-browser and expired proofs.

## Limits

- Uses the application's real SQLite backend, not PostgreSQL or a hosted DB.
- The existing regression suite retains the concurrent duplicate/audit-failure
  rollback checks; the dedicated suite adds comprehensive denial invariance.
- Does not establish production TLS/proxy correctness, distributed login
  throttling, durable/tamper-proof audit storage, or penetration-test coverage.
- This test-only change does not introduce or rerun an interactive UI journey.

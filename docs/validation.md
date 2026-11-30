# PermitLab validation — 2026-11-15

## Petra Modern interface verification (2026-11-30)

Updated shared styles, forms, documentation tables and navigation branding.
The targeted interface, authentication and documentation regressions passed:
**38 tests in 13.38 seconds**. Browser checks with synthetic accounts verified
the overview, login, student and instructor workspaces, authorization matrix,
and the application resource-not-found screen. At a 390px viewport, the login
and documentation pages had no document-level horizontal overflow; wide
navigation and tables scroll within their containers. The desktop viewport was
restored after inspection. These are automated/browser checks, not human sign-off.

## PermitLab rename verification (2026-11-30)

Updated application branding, project metadata, configuration variables,
cookie names, the stale-page identity header, documentation and exports.
The Windows suite passed **234 tests in 62.21 seconds**. Both real-HTTP setup
and portability checks passed with the new names, including all five logins,
authorization boundaries, logout and persistence after restart. The lockfile
check passed. The rebuilt source archive contains only current project names.
Existing-installation configuration steps are documented in the README.

## Standalone configuration cleanup (2026-11-30)

Removed obsolete hosted-preview registration and its configuration-only test.
The application and all authorization checks remain intact. The current Windows
run passed **234 tests in 54.06 seconds**. The real-HTTP portability check passed,
including authorization, grading and persistence across server restart. The
source export was rebuilt successfully without the retired preview metadata.
Earlier counts below describe their historical versions.

## Windows portability verification (2026-11-18)

The original export passed 232 tests and failed three documentation tests
under the Windows default encoding. Explicit UTF-8 decoding restored the
documentation checks. Both HTTP verification scripts originally left a
SQLite file locked during cleanup. The shared verification server helper
now stops the Windows launcher and its child process before removing data.

With Python 3.12.14 and uv 0.12.18, a fresh locked install succeeded, all
235 tests passed in 60.13 seconds, and both live HTTP verification scripts
passed. The latter covered seed repeatability, login, logout, role and
course boundaries, and persisted grades after restarting the server.

## Subsequent polish and preview verification

Latest full local run: **235 passed in 37.12s**. The earlier 223-pass contract
review below is preserved as historical evidence; four preview regressions
and eight documentation regressions bring the current count to 235.

The UI was polished across overview, login, student/instructor portal and
error pages, preserving field names, actions, CSRF and JavaScript hooks.
Navigation highlights the active page, obsolete milestone labels are corrected,
focus/contrast/empty/error states are clearer, and mobile navigation is scrollable.
No external fonts, inline scripts or inline styles were added.

Local documentation now uses an escaped, restricted Markdown-subset renderer
with styled headings, paragraphs, code and tables. Registered document links
and explicitly allowlisted synthetic evidence files are accessible; arbitrary
HTML, URL schemes and file paths are not enabled. Evidence is served as
plain text with nosniff, never through a general-purpose file browser.
Eight focused tests cover escaped rendering, six registered pages and the
evidence allowlist. This is not a general-purpose Markdown implementation.

Executed after these changes:
`python -m pytest -q`, `python -m scripts.verify_setup`,
`python -m compileall -q app scripts tests`,
`node --check app/static/portal.js`, and `git diff --check` all passed.
The setup check verified all five temporary users' logins, portal responses
and logout. No live accounts were created or reset.

The managed web workflow restarted cleanly. Screenshots verified the
390px mobile login page and desktop rendered authorization matrix.
No new signed-in browser journey was run; role-specific forms and persisted
API behavior were covered by the automated suite and clean setup check.
GitHub execution and production limitations below remain unchanged.

## Environment and recorded dependencies

Linux development workspace; Python **3.12.12**, SQLite **3.51.1**, uv
**0.13.4**. Installed versions were queried from package metadata:

| Dependency | Version |
| --- | --- |
| FastAPI | 0.163.1 |
| SQLAlchemy | 2.1.8 |
| Pydantic | 2.14.3 |
| Jinja2 | 3.1.6 |
| Uvicorn | 0.54.0 |
| pytest | 9.2.0 |
| HTTPX | 0.28.1 |
| argon2-cffi | 25.1.0 |
| python-multipart | 0.0.33 |

`pyproject.toml` records direct requirements; `uv.lock` records the resolved
graph. CI exports the lockfile and installs with `--require-hashes`, without
creating a virtual environment. The local environment was already installed;
this review did not claim a fresh Python environment installation.

## Review against PROJECT_SPEC and the matrix

| Requirement | Implementation and executed evidence |
| --- | --- |
| Authenticate every data endpoint | Common middleware and API identity dependency; anonymous/expired/revoked tests across all routes |
| Read/mutation resource scope | Shared resource queries, owner predicates and instructor course membership; object/function tests |
| Consistent lists and individual reads | Same submission query; five-actor list/detail tests and course/assignment ID changes |
| Nested relationships | Creation resolves the actual assignment and its course through scoped lookup, never client course/owner fields; unenrolled and cross-course tests |
| Strict request fields | Separate content-create/edit and grade/feedback schemas forbid extras; over-posting tests check every protected database field |
| Responses exclude secrets | Explicit user/course/assignment/submission DTOs; schema and audit-redaction tests; CSRF bootstrap intentionally returns only its required proof |
| Logout revocation | Database revocation, cookie deletion and replay tests; clean-setup script logs every seeded account out |
| Browser CSRF | Shared unsafe-request middleware, pre-login proofs, browser forms and JSON headers; foreign/missing/expired proof tests |
| Denied mutation invariance | All application/authentication rows compared before/after; only required append-only non-success audit records may change |
| Explicit repeatable seed | Initialization seeds nothing; explicit seed preserves existing hashes/records; fresh-database CLI check repeated both commands |
| Concurrent duplicates | Database unique constraint, rollback and 409; existing two-request race test returns one 201 and one 409 |
| Auditing | Login success/failure, logout, create/edit/delete/grade, denials and conflicts; redaction/request-ID and atomic rollback tests |
| UI/server agreement | Template and JavaScript controls match roles and grade state; form/API tests, prior browser journey, and stale-page fix below |

Public exceptions remain documentation, static files, health, login and CSRF
bootstrap; none expose application records. Authentication establishes identity;
authorization is independently enforced for each resource/action.

## Defects fixed during this review

1. **Cross-account stale draft:** the enhanced portal fetched a fresh CSRF
   proof but could send a previous account's draft after another account logged
   in. Browser mutations now include the rendered page's user ID in
   `X-PermitLab-User`; the server rejects a mismatch with 403 before writing.
   This optional guard never establishes identity or grants access.
   `test_stale_page_cannot_submit_under_new_account` verifies complete database
   invariance for Bob attempting to submit Alice's stale draft, then verifies
   Bob's legitimate submission succeeds.
2. **Lost-CSRF-cookie recovery:** `/login` previously redirected a valid
   session back to a portal that also required the missing CSRF cookie.
   The login page can now issue a new pre-auth challenge in this state.
   `test_missing_csrf_cookie_can_reauthenticate_and_revoke_old_session`
   verifies successful reauthentication, rotation, old-session revocation
   and subsequent logout.
3. **Incomplete login OpenAPI:** the manually parsed login route did not
   declare its JSON credentials body or required CSRF header. Both now appear
   explicitly, with a strict body schema.
   `test_login_openapi_declares_credentials_and_csrf` guards the contract.

These three tests are in `tests/authorization/test_validation.py` with matrix
markers. The existing isolated tests and their positive controls remain intact.

| New test | Matrix rows |
| --- | --- |
| `test_stale_page_cannot_submit_under_new_account` | AUTH-01, AUTH-02 |
| `test_missing_csrf_cookie_can_reauthenticate_and_revoke_old_session` | AUTH-01, AUTH-02 |
| `test_login_openapi_declares_credentials_and_csrf` | AUTH-02, PROP-01 |

## Commands actually executed and results

```sh
python -m pytest -q
python -m scripts.verify_setup
uv export --frozen --no-dev --no-emit-project --format requirements-txt \
  --output-file generated-artifacts/ci-requirements.txt
uv pip check
python -m compileall -q app scripts tests
node --check app/static/portal.js
git diff --check
```

- **223 passed in 38.69s**, no failed/skipped tests. This includes the original
  220 checks plus three focused review regressions. Each case uses isolated
  temporary SQLite state, real ASGI middleware/routes, and real login/CSRF.
- Fresh setup check **passed**: empty initialization, no automatic seed,
  two explicit seed runs, stable password hashes and expected record counts,
  documented startup, actual loopback HTTP health, all five logins, authorized
  portal responses, logout, anonymous denial and cleanup.
- Lock export succeeded; `uv pip check` checked **31 installed packages** and
  reported all installed packages compatible.
- Python compilation, JavaScript syntax and whitespace checks passed.
- Managed service restarted successfully and logs showed clean startup.

## README setup verification

`scripts.verify_setup` invokes the documented `scripts.init_db`,
`scripts.seed_dev`, and `scripts.start` commands as subprocesses. It overrides
`PERMITLAB_DATABASE_URL` to a new temporary file, generates five synthetic
passwords only in memory, and explicitly enables loopback-only HTTP. It checks
an empty users table before seeding, preserves all user/hash rows on a second
seed, verifies 5 users / 2 courses / 2 assignments / 3 submissions, and starts
Uvicorn on a temporary loopback port. All five accounts log in, load their
portal and log out through actual network requests. Finally the server is
stopped and the temporary database directory is removed.

No live database was reset or seeded. Dependencies were checked in the existing
environment rather than reinstalled; the clean aspect verified here is the
database and documented command sequence, not an empty machine image.

## Manual UI checks and boundaries

- This review visually inspected the restarted `/login` page: labeled username
  and password controls, sign-in button, account guidance and navigation
  rendered correctly. This screenshot was unauthenticated.
- Code inspection checked student create/edit/delete controls, instructor
  grade/feedback controls, grade-zero read-only handling, escaped text rendering,
  draft preservation, and the new page-identity header on enhanced mutations.
- Automated HTTP form tests and the clean-setup script exercised generated
  portal HTML against actual database records.
- The earlier recorded interactive HTTPS journey verified student create/edit,
  instructor grade/feedback and student read-only persistence. That signed-in
  browser journey was **not rerun in this review**.
- Cross-tab interaction for the new stale-page fix was verified at the API
  boundary with a focused integration test and inspected at the JavaScript
  call site, not manually driven through two browser tabs.

## Authorization portfolio evidence

The [findings](findings.md) document three access boundaries and show test
evidence from the fixed application. The captures use synthetic records
and redact session and CSRF values.

## GitHub Actions

The workflow runs the locked dependency install, pytest, clean setup,
Python compilation, and restart checks on Ubuntu and Windows. It runs on
pushes, pull requests, and manual dispatch with read-only repository
permissions. The tests and verification scripts generate their own
synthetic credentials and use local SQLite.

## Remaining limitations

- No new signed-in interactive browser run, mobile-browser check, production
  TLS/proxy check, distributed throttling verification or penetration test.
- SQLite is a local development database, not a multi-instance durability
  guarantee. Additive feedback initialization is not a general migration tool.
- Audit rows are transactionally consistent but not external tamper-proof logs.
- Production hosting, live development password provisioning, public account
  management, real student data and file submissions remain out of scope.

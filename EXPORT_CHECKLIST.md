# CourseGuard export checklist

- [x] Python backend, models and repeatable additive schema initializer
- [x] Frontend templates, CSS, JavaScript, public findings and fixed-app test evidence
- [x] Synthetic seeding, tests/fixtures and real-HTTP verification scripts
- [x] pyproject.toml, uv.lock, requirements.txt
- [x] .env.example, .gitignore, .github/workflows/tests.yml
- [x] Findings, authorization matrix, validation, case study and demo script
- [x] Windows and Linux/macOS commands in README
- [x] Third-party attribution; no preexisting root LICENSE found
- [x] No required hosted auth/database/storage integration to replace
- [x] Explicit portable environment loader; HTTPS cookie defaults preserved

## Commands

Install: `uv sync --frozen`. Copy `.env.example` to `.env`, set localhost HTTP
and five private synthetic seed passwords as documented in README.
Initialize: `uv run --frozen python -m scripts.local init_db`.
Seed: `uv run --frozen python -m scripts.local seed_dev`.
Start: `uv run --frozen python -m scripts.local start`.
Test: `uv run --frozen python -m pytest -q`.
Verify setup: `uv run --frozen python -m scripts.local verify_setup`.
Verify authorization/restart: `uv run --frozen python -m scripts.local verify_portable`.
Build archive: `python -m scripts.export_project`.
There is no frontend compilation: shipped assets are served directly.

## Executed export validation

- Python 3.12.12, uv 0.13.4, Linux; fresh extraction in a temporary directory.
- Regenerated requirements.txt using `uv export --frozen --no-dev
  --no-emit-project --format requirements-txt --output-file requirements.txt`.
  The first hash-required install correctly failed because the old requirements
  lacked hashes. The regenerated file installed successfully with
  `uv pip install --target <fresh-packages> --require-hashes -r requirements.txt`.
- Tests ran with `python -S`, fresh PYTHONPATH, PYTHONNOUSERSITE=1, temporary HOME,
  PATH and an explicit disposable SQLite URL only; no inherited hosted-workspace settings.
  **235 passed in 38.87s** in the extracted copy.
- `python -S -m scripts.local verify_setup`: PASS fresh initialization, no implicit
  seeding, repeatable seed/hash preservation, all five logins/portals/logout.
- `python -S -m scripts.local verify_portable`: PASS real HTTP login/logout,
  student creation/read, Alice denied Bob's work, student grading denied,
  Instructor A grading permitted, Instructor B denied Course A grading,
  persisted content and grade after terminating/restarting the server.
- No frontend build is needed. Existing asset-response tests passed in the suite.
- Archive members inspected: required dotfiles and CI included; no .git,
  environment files, databases, installs, caches, logs, ZIP recursion or private
  key blocks. Public evidence remains synthetic and redacted. Test passwords
  were generated only in ephemeral subprocess environments.
- This Linux validation describes the original export. See the Windows section
  below for the verified publication copy.

Archive location: `generated-artifacts/courseguard-export.zip`.
The archive starts with a `courseguard/` directory; extract it, enter that
directory and initialize a new Git repository. Generated output is ignored.

## Limitations

Tests run on Linux inside the existing container, not an independent external
machine. See the Windows results below.
No production deployment or private database migration was performed.
Single-instance SQLite, process-local login throttling, demo-only accounts and
the existing documented production limitations remain. No original-code license
has been selected. No live database, credentials or session material is exported.

## Windows verification (2026-11-18)

Python 3.12.14 and uv 0.12.18 on Windows, using an extracted copy and
a fresh virtual environment.

- `uv sync --frozen` installed the locked dependencies.
- `uv run --frozen python -m pytest -q --tb=short` passed all 235 tests.
- The `verify_setup` and `verify_portable` commands above passed with
  disposable databases and actual loopback HTTP requests.
- `uv run --frozen python -m compileall -q app scripts tests` passed.

The publication copy includes the fixed application, authorization
regressions, and evidence of successful defensive checks. GitHub Actions
defines Ubuntu and Windows jobs. macOS was outside this verification.

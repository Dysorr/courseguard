# Portability audit

## Actual dependencies

- Identity: local Argon2 password hashes and hashed opaque sessions in SQLite.
  No Replit Auth, identity headers or OAuth callback URLs are consumed.
- Database: SQLite only, using SQLAlchemy and per-connection foreign keys.
  No hosted database or PostgreSQL-specific behavior. No replacement needed.
- Storage: no upload/object-storage feature. Templates, scripts, styles and
  public synthetic evidence are bundled. No required remote assets/fonts.
- Environment: app uses COURSEGUARD_ENV, COURSEGUARD_LOCAL_HTTP,
  COURSEGUARD_SESSION_SECONDS, COURSEGUARD_DATABASE_URL and PORT. Explicit
  seed uses five DEV_*_PASSWORD values. SESSION_SECRET is not consumed.
- Network: same-origin root paths; no hardcoded Replit hostname or callback.
  HTTPS Secure cookies remain the default. Explicit localhost HTTP binds
  loopback. Mount at root behind a trusted TLS proxy in deployment.
- Runtime: Python manifests/lockfile are required. The workspace's unused
  pnpm/React/Express starter packages, Vite/Replit plugins, mockup canvas,
  node_modules and workspace orchestration are not application dependencies
  and are excluded from the standalone distribution.
- One historical web artifact TOML is retained because an existing regression
  checks preview registration. It is inert outside Replit. No Replit package
  or injected value is needed to read it or run the app.
- `scripts.run_service` is an optional working-directory adapter. Portable
  startup is `python -m scripts.local start` from the repository directory.

## Database schema and private migration

All models are included in app/models.py. `scripts.init_db` creates the schema
and runs the existing repeatable additive feedback-column upgrade in
app/database.py. There is no separate migration framework; no missing migration
directory. Future destructive schema changes need a separately designed upgrade.

The public ZIP contains no database and needs no user-data migration. If moving
a private existing deployment, stop writes and all server processes, use SQLite's
backup API to create a consistent private backup (not a live file/WAL-only copy),
transfer it securely outside the public repository, set COURSEGUARD_DATABASE_URL,
and run init_db against a private staging copy first. Verify users, roles,
enrollments, submission ownership, grading and audit history before switching.
Never seed over private production data. Existing password hashes need no
conversion. Revoke existing session records at cutover and require a fresh login.
Preserve the original backup for rollback. This private migration was not run.

## Export exclusions and licenses

The allowlisted export includes runtime Python, complete templates/static files,
tests, docs/evidence, manifests, lockfile, synthetic seed and verification scripts,
GitHub workflow, environment example and ignore rules. It excludes workspace
metadata, private data, attachments, real environment files, caches, history,
generated output, package installs and unused starter projects.

No project LICENSE was found; no license grant is invented. The owner must
choose a project license before representing this as freely licensed open source.
Third-party package licenses are retained in installed distributions; see
THIRD_PARTY_NOTICES.md. See EXPORT_CHECKLIST.md for the Windows results.

## Reproducing the constrained-environment install check

The container does not support creating virtual environments. The extracted
validation therefore installed the lock-exported requirements into a new target
directory rather than using the documented external-machine `uv sync`.
Equivalent commands (use absolute temporary paths):

```sh
uv pip install --target /tmp/courseguard-packages --require-hashes -r requirements.txt
env -i PATH="$PATH" HOME=/tmp/courseguard-home \
  PYTHONPATH=/tmp/courseguard-packages PYTHONNOUSERSITE=1 \
  COURSEGUARD_DATABASE_URL=sqlite:////tmp/courseguard-bootstrap.db \
  python -S -m pytest -q
```

Use the same minimal environment for `python -S -m scripts.local verify_setup`
and `python -S -m scripts.local verify_portable`. They generate private ephemeral
synthetic passwords, use disposable databases and bind temporary localhost ports.
No passwords/tokens are printed. PATH and the Python executable are still supplied
by the host container; this is an independence test, not proof of every external OS.

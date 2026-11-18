# Authorization regression guide

Run the authorization suite from the repository root against its disposable
SQLite fixtures.

```sh
uv run --frozen python -m pytest -q tests/authorization
```

The suite checks object ownership, role and course boundaries, request
schemas, session expiry and revocation, CSRF, and submission business rules.
Denied mutations assert that protected data stays unchanged. Positive
controls exercise permitted reads, edits, and grades.

See the [authorization matrix](authorization-matrix.md) for policy and
[findings](findings.md) for the controls and recorded regression evidence.

# Authentication versus authorization

Authentication answers “Who is making this request?” Alice submits a username
and password. After Argon2id verification, the server issues a random opaque
session token. Every protected request resolves its SHA-256 hash to a database
session and loads Alice's current user record. No role or identity supplied
by a client is trusted.

Authorization answers “May this authenticated user perform this action on this
resource?” Alice's valid session does not let her read Bob's submission, even
though both are enrolled in Course A. Instructor A's valid session does not
permit grading Course B. See authorization-matrix.md for the complete contract.

## Passwords

argon2-cffi 25.1.0 supplies Argon2id with a random salt, 64 MiB of memory,
three iterations, and four lanes. All newly seeded passwords use Argon2id.
An unknown username verifies against a dummy Argon2 hash before returning
the same “Invalid username or password.” error as an incorrect password.
No password is included in response validation details or application logs.

Existing milestone-1 scrypt hashes are not reset or discarded. A correct
legacy password is verified using only its fixed historic work factors,
then rehashed with Argon2id before issuing a session. Unsupported or corrupt
hashes fail closed. Argon2 hashes are rehashed on login when parameters change.
Seed reruns do not reset passwords.

## Opaque sessions and revocation

Session and CSRF tokens are independent secrets.token_urlsafe(32) values
(256 random bits each). The database contains only SHA-256 token hashes,
user foreign keys, expiry timestamps, and optional revocation timestamps.
SHA-256 is appropriate for high-entropy tokens, not for human passwords.
Raw session tokens never appear in JSON, URLs, database rows, or logs.

Sessions expire absolutely after 3,600 seconds by default, without a sliding
renewal. COURSEGUARD_SESSION_SECONDS may be set between 60 and 86,400.
The server checks expiry and revocation on every data request; browser cookie
expiry alone is not the security boundary.
Logout is POST-only and marks the session revoked before clearing its cookies.
A replay of a copied session cookie after logout returns 401.
Expired session rows are cleaned up on subsequent successful login.
Current roles and memberships are looked up from the database, not snapshotted
into client cookies, so server-side role changes take effect on the next request.

## Cookies, HTTPS, and explicit localhost HTTP

Default session, CSRF, and pre-login cookies are host-only __Host-courseguard_*
cookies with Secure, HttpOnly, SameSite=Lax, Path=/, and Max-Age.
The __Host- prefix forbids Domain attributes and insecure cookie injection.
There is no dependence on a claimed X-Forwarded-Proto header to decide whether
to enable Secure. HTTPS is the default; TLS may terminate at a trusted proxy.
HSTS is emitted in default HTTPS mode.

For HTTP on your own machine ONLY, explicitly run:

    COURSEGUARD_LOCAL_HTTP=true python -m scripts.start

Then open http://localhost:8080 (or 127.0.0.1). Cookie names drop __Host- and
Secure only in this explicit mode; HttpOnly and SameSite remain enabled.
This mode binds Uvicorn to 127.0.0.1, rejects requests to non-loopback
hostnames, and refuses to start
with COURSEGUARD_ENV=production. Do not use it for the HTTPS Replit preview.
Local HTTP is vulnerable to local-network interception; it is not a deployment mode.

## CSRF, including login and logout

1. GET /auth/csrf or /login creates a 10-minute pre-authentication challenge.
   Only its hash is stored in login_challenges. The raw challenge is supplied
   in an HttpOnly cookie and the same-origin JSON response or hidden login field.
2. POST /auth/login must send that challenge as X-CSRF-Token or csrf_token.
   The server checks the cookie binding and database expiry. Successful login
   consumes the challenge atomically and issues new session and CSRF values;
   it does not adopt an arbitrary preexisting session cookie (fixation defense).
3. For a signed-in browser, GET /auth/csrf returns its session-bound CSRF
   value. All unsafe /api, /portal, and logout requests require that proof
   as an explicit header or hidden form field, matched against the stored hash.
   Cookies alone are insufficient. Login while signed in is not a re-login
   workflow; sign out first.
4. Cross-site Fetch Metadata requests are rejected. SameSite cookies and
   same-origin form-action CSP add defense in depth; CSRF proof is the primary
   check. Same-origin scripts must be trusted; CSRF does not defend against XSS.

Authentication is checked before CSRF/body validation on protected endpoints.
Expired sessions return 401, not misleading CSRF errors. Missing/invalid CSRF
on an otherwise authenticated mutation returns 403 without changing data.
GET never changes submissions, grades, or session revocation state.

## Login throttling and deployment limits

Every syntactically valid, CSRF-valid credential attempt (successful or failed)
counts against two sliding 5-minute windows: five attempts per username and
twenty per client IP. Blocked attempts return generic 429 with Retry-After.
Account keys are hashed, apply to nonexistent usernames too, and are not
reset after success. State is protected by a process lock and capped at
10,000 active buckets; capacity exhaustion fails closed.

This is a single-process, in-memory lab limiter. Restarting clears it;
multiple workers/replicas have independent limits. Shared/NAT client IPs can
share an IP budget, and account limits can be abused to temporarily lock out
a victim. Before multi-instance or public deployment, replace it with shared
atomic storage (for example Redis) and edge-level abuse protection, monitoring,
and account recovery. Challenge issuance itself has no distributed rate limit.

Client IP comes from the ASGI request, never a raw client-supplied forwarding
header read by application code. Uvicorn's trusted-proxy configuration still
matters: configure FORWARDED_ALLOW_IPS to the actual trusted proxy addresses,
never '*' on an untrusted network. Verify proxy behavior before production.
No production load test, distributed throttling, penetration test, or independent
security audit is claimed. Application audit events are documented in auditing.md.

## Browser and JSON usage

The server-rendered /login form and /portal include CSRF fields. The portal
offers scoped assignment/submission views and authorized create, edit,
delete, grade, and logout actions. HTML successes use 303 redirects.
HTML failures keep the real 401/403/404/409/422/429 status, not a false success.
JSON endpoints follow the matrix and never redirect unauthenticated clients.
Public health, overview, documentation, and static assets contain no user,
assignment, submission, grade, or aggregate-record counts.

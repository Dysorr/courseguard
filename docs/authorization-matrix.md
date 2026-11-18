# CourseGuard authorization rules

This contract was written before the protected application endpoints.
Authentication establishes identity; authorization decides what that identity
may do. Every /api endpoint requires an active, unexpired database session.
Public exceptions are the login/CSRF bootstrap, health, static assets,
project documentation and allowlisted synthetic lab evidence. Public pages
must not expose live application records.

## Access matrix

| Row ID | Operation | Student | Instructor |
| --- | --- | --- | --- |
| COURSE-01 | List available courses | Enrolled courses only | Assigned courses only |
| COURSE-02 | View course assignments | Enrolled courses only | Assigned courses only |
| SUB-01 | Create text submission | Self + enrolled course only | Forbidden (403) |
| SUB-02 | List / read submissions | Own only | Assigned courses only |
| SUB-03 | Edit submission content | Own + ungraded only | Forbidden (403) |
| SUB-04 | Delete submission | Own + ungraded only | Forbidden (403) |
| SUB-05 | Read graded submission | Own, read-only | Assigned courses only |
| GRADE-01 | Set / clear grade and feedback | Forbidden (403) | Assigned courses only |
| PROP-01 | Change role, owner, or other disallowed fields | Extra fields rejected (422); never assigned from input | Same; grading accepts grade/feedback only |
| RULE-01 | Duplicate student/assignment submission | Conflict (409); existing row unchanged | Creation forbidden (403) |
| AUTH-01 | Use application data routes | Active session required (401 otherwise); identity from session and current database | Same |
| AUTH-02 | Mutate through browser requests, including login/logout | Valid browser/session-bound CSRF required (403 otherwise) | Same |

These stable IDs are referenced by the executable tests in
`tests/authorization/`. Every collected case must have valid `matrix` markers;
collection fails for missing or unknown IDs. See
[the executed test summary](authorization-test-results.md) for the test-to-row
mapping, fixtures, commands, and actual results.

Course enrollment is required when viewing assignments or creating a
submission. Ownership is required when reading an existing student submission;
enrollment alone never grants access to another student's work. An existing
submission remains readable by its owner after enrollment removal.
Grades of zero count as graded. Students cannot change or delete graded work.
Instructors can grade or clear grades but cannot edit text, change owners,
delete student submissions, or submit through the student creation endpoint.

## Endpoints and response policy

GET    /api/me
GET    /api/courses
GET    /api/courses/{course_id}/assignments
GET    /api/assignments
GET    /api/assignments/{assignment_id}
POST   /api/assignments/{assignment_id}/submissions
GET    /api/submissions
GET    /api/submissions/{submission_id}
PATCH  /api/submissions/{submission_id}
DELETE /api/submissions/{submission_id}
PATCH  /api/submissions/{submission_id}/grade

Lists are filtered on the server; an empty authorized list returns 200.
User, course-membership, and role management are not exposed.
Identity comes only from the authenticated session. Creation derives student_id
from that identity; content edits accept content only; grading accepts grade
and optional feedback only.
Extra fields (role, owner/student_id, assignment_id, grade in a content edit)
are rejected rather than silently ignored.

Creation and editing use separate request schemas, each accepting content
only. Grading accepts a required nullable integer grade (0–100) and optional
feedback (up to 4,000 characters). Omitting feedback preserves it; null or an
empty string clears it. Feedback is read-only to students and can be changed
only by an instructor assigned to that submission's course.

The courses list uses the same membership scope as assignment lists and
individual assignment access. Course-assignment lists verify access to the
course first: an inaccessible or missing course is 404, not a misleading
empty 200. An accessible course with no assignments returns 200 [].
The existing /api/assignments routes remain compatible, with identical scope.
Submission lists and detail lookups share one authorization query.

- 401: absent, invalid, expired, or revoked session; generic login failure.
- 403: valid identity attempting a forbidden role-level action; also an owner's
  attempt to mutate graded work, or missing/invalid CSRF proof.
- 404: missing OR inaccessible individual assignment/submission, with the same
  response body. Another student's graded submission still returns 404, not 403.
- 422: invalid request body (including extra fields), after authentication and
  CSRF checks for unsafe requests.
- 409: a second submission by the same student to the same assignment.
- 429: login throttling, with Retry-After.

For correctly authenticated, CSRF-valid requests, role-level action checks
precede object lookups, so an instructor editing any submission receives 403
regardless of whether its ID exists. A permitted role looking up an inaccessible
object receives 404. Invalid payloads may be rejected before object lookup.

## Browser session contract

POST /auth/login and POST /auth/logout are CSRF-protected. Login first obtains
an expiring pre-authentication CSRF challenge from GET /auth/csrf (or /login).
Successful login rotates both authentication and CSRF tokens.
GET /auth/csrf for an authenticated browser supplies its session-bound CSRF
proof for subsequent unsafe requests; send it as X-CSRF-Token or a form field
named csrf_token. Merely sending cookies does not satisfy CSRF validation.
Session cookies are HttpOnly, SameSite=Lax, host-only, and Secure by default.

The JSON-enhanced portal also sends `X-CourseGuard-User` with its rendered
page's user ID. If supplied on an unsafe protected request, it must match the
authenticated session or the server returns 403 without mutation. This is a
stale-page safeguard, never a source of identity or authority. Ordinary API
clients need not send it; all normal scope/role rules still apply.
If a valid session loses its CSRF cookie, `/login` provides a new pre-login
challenge so successful reauthentication can rotate/revoke the old session.

## Required examples

- Alice's valid login establishes that she is Alice (authentication).
- Alice may read her own submission, not Bob's, even in Course A (authorization).
- Charlie cannot view Course A's assignment, even while correctly logged in.
- Instructor A can grade Course A but gets 404 for a Course B submission.
- Alice gets 403 on the grade endpoint; changing a request field cannot promote her.
- Bob can edit/delete his ungraded work, but cannot do either after grading.

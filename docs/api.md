# CourseGuard API reference

All application data routes require a valid session. Mutations additionally
require X-CSRF-Token; login/logout and cookie details are in authentication.md.
The authoritative machine-readable schema is GET /openapi.json.
Every response carries a server-generated X-Request-ID for audit correlation.

## Endpoints

POST /auth/login
  Strict credentials: username and password. CSRF proof is also required.
  Returns the explicit current-user response and issues HttpOnly cookies.
  Generic 401 on invalid credentials; 429 on login throttling.

POST /auth/logout
  Revokes the current database session and clears browser cookies.
  JSON response: {"detail": "Logged out."}

GET /api/me
  Response fields: id, username, display_name, role.
  No password or session fields are returned.

GET /api/courses
  Returns only enrolled courses (student) or assigned courses (instructor).
  Each response has id, code, title.

GET /api/courses/{course_id}/assignments
  Confirms accessible course membership, then selects assignments by course_id.
  Each response has id, course_id, title, description.
  Accessible empty course: 200 []; inaccessible/missing course: 404.

POST /api/assignments/{assignment_id}/submissions
  Student only. Strict SubmissionCreate body: {"content": "..."}.
  Server resolves the assignment's actual course and checks enrollment.
  Server sets student_id from the authenticated session; returns 201.

GET /api/submissions
  Student: only own submissions. Instructor: only assigned-course submissions.
  Uses the SAME authorized query as the individual-resource endpoint.

GET /api/submissions/{submission_id}
  Missing and inaccessible resources both return the same generic 404.
  Response fields: id, assignment_id, student_id, content, grade, feedback.

PATCH /api/submissions/{submission_id}
  Student only, own ungraded work. Separate strict SubmissionEdit schema:
  {"content": "..."}.
  Ownership and grade IS NULL are enforced at the SQL write.

DELETE /api/submissions/{submission_id}
  Student only, own ungraded work; returns 204 after commit.
  Grade zero counts as graded, and forbids deletion.

PATCH /api/submissions/{submission_id}/grade
  Instructor only, assigned course only. Strict GradeUpdate body:
  {"grade": 85, "feedback": "Explain the authorization boundary."}
  Grade is a required integer from 0–100 or null (clear).
  Feedback is optional text up to 4,000 characters or null.
  Omitting feedback preserves it; empty text or null clears it.
  Cannot change student content, assignment, ownership, or role.

Compatibility routes GET /api/assignments and GET /api/assignments/{id}
remain available, with the same server-side course scoping.

## Validation and errors

Creation and editing accept content only (1–20,000 characters).
Unexpected fields are rejected, not bound to database models or silently ignored.
All mutations assign permitted fields explicitly. Integer path IDs are bounded
to positive signed-64-bit IDs.

- 401: absent/invalid/expired/revoked session
- 403: forbidden role action, graded student mutation, or invalid CSRF proof
- 404: individual object outside scope or nonexistent
- 422: invalid payload/path, including unexpected fields
- 409: duplicate student/assignment submission
- 429: login throttle with Retry-After

Submission creation, editing, deletion, and grading use explicit database
transactions. Each committed success includes its audit event in that same
transaction; an audit-write failure rolls back the business mutation.
Duplicate attempts roll back before recording a conflict event. Other database
failures are not mislabeled as duplicates. Denials use independent audit writes.

## Interface contract

The Jinja2 /portal initially renders typed response objects from the same
authorized database queries as the API. Its progressive-enhancement script
loads /api/me, /api/courses, /api/submissions, and the selected course's
assignment endpoint. It builds views with textContent, not untrusted innerHTML.

Create/edit/delete/grade actions call the documented JSON endpoints with fresh
CSRF proof. Success reloads database-backed state; errors preserve drafts and
display a request reference. Other unsaved forms are not overwritten by saving
one form. Grade and feedback are displayed to the owning student after refresh.
No-JavaScript POST form fallbacks call the same authorized transaction services.

## Verification

PROJECT_SPEC.md records actual endpoint, transaction, interface, migration,
and audit checks for the current milestone.

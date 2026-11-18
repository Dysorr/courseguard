# CourseGuard: authorization engineering in an assignment portal

## Purpose and access requirements

CourseGuard is a synthetic-data cybersecurity portfolio lab, not a deployed
university platform. It separates proving identity from deciding what a
signed-in person may do.

Alice and Bob study Course A; Charlie studies Course B. Instructor A teaches A,
Instructor B teaches B. Students see assignments only in enrolled courses,
submit only as themselves, and read only their own submissions. Only ungraded
owned work is editable/deletable; zero is a real grade, not an ungraded marker.
Instructors review and grade only assigned-course submissions, cannot submit
as students, and cannot edit student text. Students cannot set grade/feedback.

These rules are specified in the [authorization matrix](authorization-matrix.md).
Every data endpoint authenticates; both list and individual queries enforce
scope. Missing and inaccessible objects share 404 responses. Forbidden
role-level operations return 403; invalid fields return 422; duplicate work
returns 409. Authentication failures return 401.

## Implementation and trust boundaries

FastAPI serves strict JSON endpoints and Jinja2 forms. JavaScript enhances the
same real workflows rather than supplying mock data. Shared SQLAlchemy resource
queries apply ownership, enrollment and instructor assignment. SQLite enforces
foreign keys, grade constraints and unique student/assignment pairs.

Argon2id protects passwords. Random session tokens are stored only as hashes,
expire, and are revoked on logout. Browser mutations require CSRF proof.
Explicit writes and response DTOs prevent request properties from becoming
authority and prevent database internals from becoming responses.
Submission mutations commit atomically with minimal security audit events.

## Three authorization boundaries

The project covers object ownership, instructor-only grading, and protected
fields in student edits. Each boundary has a server-side control, a denial
test, and a positive control. The [findings](findings.md) explain the controls
and link to recorded results with synthetic data and redacted session values.

## Evidence and regression approach

Denied-mutation tests compare protected tables and columns before and
after requests. Required audit events are recorded separately. Each case
uses a disposable SQLite file and distinct session fixtures. The
[authorization regression guide](intentional-lab-guide.md) gives the command
to run the suite, and [validation](validation.md) documents observed results
and remaining limits.

## Additional review lessons

Review also found a stale-account draft risk, lost-CSRF-cookie recovery gap
and missing login OpenAPI requirements. Focused fixes added page-identity
checking before mutations, safe reauthentication and explicit login contracts.
These are actual review findings, distinct from the three intentional defects.

## Lessons

1. **Authentication is necessary, not sufficient:** Alice's valid session
   does not authorize Bob's work or any grading action.
2. **Ownership is a resource boundary:** shared course membership does not
   justify horizontal student access; lists must not undo scoped detail reads.
3. **Roles limit functions, not just screens:** instructor-only operations
   require server checks even when students cannot see a grading button.
4. **Roles also need resource scope:** an instructor is not entitled to
   every course's submissions.
5. **Properties need authorization:** a valid grade value can still be a
   forbidden input. Separate schemas and explicit writes provide two safeguards.
6. **Evidence must show state:** status codes alone do not prove rollback,
   persistence, redaction or legitimate behavior.

## Honest scope and contribution

This work used Replit Agent assistance for code, tests, review and writing.
No independent human verification is recorded; agent/browser automation
must not be presented as human review. GitHub Actions is configured but
has not executed on GitHub. There is no measured user adoption, production
incident reduction, coverage percentage or production performance result.
Any such future metric is **[PLACEHOLDER — unmeasured; omit until verified]**.

SQLite durability across replicas, distributed throttling, production hosting,
penetration testing and use with real student data remain outside this lab.

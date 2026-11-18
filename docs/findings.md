# Authorization findings and controls

CourseGuard models three access-control risks in a university assignment
portal. Its regression suite exercises the application through its API
using synthetic students, instructors, courses, and submissions.

| Boundary | Risk | Implemented control | Evidence |
| --- | --- | --- | --- |
| Object | A student can see another student's work | Scope submission reads by owner for students and assigned courses for instructors, including list responses | [Ownership checks](evidence/intentional-labs/ownership-fixed.txt) |
| Function | A student can change a grade | Require an instructor role and restrict grading to submissions in the instructor's assigned courses | [Grading checks](evidence/intentional-labs/grading-role-fixed.txt) |
| Property | A content edit changes a protected grade | Accept only content in the student edit schema and assign only allowed fields in the update | [Protected field checks](evidence/intentional-labs/protected-grade-fixed.txt) |

The captured tests check permitted actions alongside denials. The main
suite also verifies that denied writes preserve protected database fields.
See the [authorization matrix](authorization-matrix.md) and
[validation results](validation.md) for policy and scope.

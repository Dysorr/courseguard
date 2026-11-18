# CourseGuard: three-minute demonstration script

**Target duration: 3:00. These timings are a plan, not a measured rehearsal.**
Demonstrate only synthetic records. Do not enable vulnerabilities in a server.

## Preparation, outside the three-minute window

- Follow README setup/explicit seed on a **new, separate** local synthetic database
  path using `COURSEGUARD_DATABASE_URL`.
  The seed is repeatable, not a reset. Do not delete an existing database.
- Prepare Alice and Instructor A in separate browser profiles/API client
  sessions. Hide passwords, cookie/CSRF inspectors, raw headers, terminal
  history and unrelated tabs. Log in off-camera.
- Discover actual submission IDs through authorized lists as Instructor A
  or the owning account; prepare Alice's and Bob's IDs privately. Never imply
  Alice is permitted to enumerate Bob's record.
- The development seed makes Alice's work graded (90), so her own read is
  legitimate but her edit controls should be absent. Use Bob's initially
  ungraded Course A submission for Instructor A's grading demonstration.
- Prepare an authenticated API client that keeps proof/cookies private and
  displays only method, path, status and synthetic JSON. A grade request must
  use a **valid Alice CSRF proof**, so its denial demonstrates role authorization,
  not missing CSRF. Do not type tokens into visible commands.
- Open README, matrix, validation, and redacted ownership capture. Use real
  IDs from this database; fixture ID 502 in saved evidence is not universal.
- Open a local terminal to run the ownership regression tests with
  `uv run --frozen python -m pytest -q tests/authorization/test_objects.py`.
- Use the screenshot checklist before recording. The script is a draft:
  an actual recorded presentation and independent human sign-off do not yet exist.

## 0:00–0:30 — Alice reads her submission

**Show:** Alice's portal and an authenticated GET of her own submission, 200.

**Say:** “CourseGuard is a synthetic assignment-portal authorization lab.
Alice is authenticated as a student. Her own submission is visible. The
server checks ownership; the screen is not the security boundary. This seed
grades Alice's work, so it is read-only.”

## 0:30–0:50 — Alice requests Bob's submission

**Show:** Change only the submission ID in Alice's API request to the prepared
Bob ID. Display 404 and `Resource not found.`; do not switch sessions.

**Say:** “Alice and Bob share Course A, but that does not permit reading
each other's work. An inaccessible object and a nonexistent ID return the
same response to limit existence disclosure.”

## 0:50–1:10 — Alice attempts grading

**Show:** Alice PATCHes her submission's `/grade` endpoint with grade 100 and
valid CSRF. Display 403. Refresh her own read to show the grade stayed 90.

**Say:** “A valid session and CSRF proof do not grant instructor authority.
The function-level check rejects this action, and protected state is unchanged.”

## 1:10–1:45 — Instructor A grades permitted work

**Show:** Switch visibly to Instructor A's separate session. Grade Bob's
Course A submission to 84 with `Synthetic demonstration feedback`. Show the
successful response and refresh the authorized record to show persistence.

**Say:** “Instructor A is assigned to this course, so grading and feedback
are allowed. Student text and ownership remain unchanged. An instructor in
another course would not have this access.”

## 1:45–2:30 — Verify the ownership boundary

**Show:** Run the ownership tests. Open the redacted capture if the terminal
scrolls too quickly.

**Say:** “The owner can read their own submission. Another student in the
same course receives a denial. Both outcomes are asserted against the API
in a disposable test database.”

## 2:30–3:00 — Matrix, results and boundaries

**Show:** Matrix SUB-02 and GRADE-01; `docs/validation.md` recorded
**223 passed in 38.69s**. Do not pretend a full suite ran during this segment.

**Say:** “The suite tests ownership, course scope, roles, protected fields,
sessions, CSRF and unchanged state after denial. Each case uses a temporary
database. These are recorded local results; GitHub Actions is configured but
has not run there. AI assistance is disclosed. This is a local security lab,
not a production platform or independent penetration test.”

## After recording

Sign out; stop the local server. Review the recording frame by frame for
credentials and real data before sharing. Record the actual duration and
human reviewer only after rehearsal/review:
**[PLACEHOLDER — actual duration / reviewer / date not yet measured or recorded]**.

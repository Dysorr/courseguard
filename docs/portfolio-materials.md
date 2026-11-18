# Portfolio screenshot checklist and CV drafts

## Screenshot checklist

This is a **capture plan**, not a claim that these new screenshots have already
been taken. Use local synthetic data only. Existing earlier browser screenshots
are test evidence, not a completed portfolio image set.

| Capture | Must show | Verify before sharing |
| --- | --- | --- |
| Architecture | README diagram and component labels | No invented infrastructure or production claims |
| Alice's own submission | Student identity, synthetic text, 200 or matching portal | Development-seed graded work has no editor/delete controls |
| Alice denied Bob's record | Same Alice session, changed resource ID, 404 | Crop Cookie/CSRF/request-header panes |
| Alice denied grading | PATCH grade, valid proof kept private, 403 | Do not mistake CSRF denial for role denial |
| Instructor A grading | Assigned Course A, saved grade 84/feedback after refresh | Text and owner unchanged; show synthetic data only |
| Intentional defect | Clear “INTENTIONAL LOCAL LAB” label and actual failed ownership test | Never label this as the normal application's current behavior |
| Fixed regression | Same test names, both passed, restored scoped query | Do not remove failure context or fabricate terminal output |
| Authorization matrix | Stable row IDs and student/instructor rules | Match current code and test markers |
| Normal test results | Actual 223-pass baseline and recorded 38.69s | Label as recorded local run, not live result or benchmark |
| Validation / CI | Limits and “GitHub not run” status | No green GitHub badge or fake hosted-run screenshot |

Release checks:

- [ ] Confirm every person/course/answer is a synthetic fixture.
- [ ] Hide passwords, token values, session cookies, CSRF proofs, cookie jars,
      authentication response headers and password/session hashes.
- [ ] Check address bars, consoles, terminal scrollback, shell history, open
      environment files, editor sidebars and unrelated tabs.
- [ ] Use an allowlisted request view, not a raw HAR or unredacted network export.
- [ ] Keep request IDs only if useful; never mistake a code-integrity hash in
      the manifest for a credential. Do not publish authentication-table dumps.
- [ ] Retain status codes, synthetic resource ownership and test names so
      redaction does not remove the proof.
- [ ] Remove account metadata, email addresses and personal names from unrelated UI.
- [ ] Label each image with actor, action, expected/observed outcome and capture date.
- [ ] Do not claim human approval until a person has checked the actual images.

## Two draft CV bullets

Use only after personally reviewing the implementation and being able to
explain the work. These are drafts, not claims of employment or independent
authorship; disclose AI assistance in the linked project README.

1. Built an AI-assisted FastAPI/SQLAlchemy assignment-portal lab with
   session-based authentication and server-enforced ownership, course and role
   authorization; validated behavior with **223 passing local tests** using
   isolated temporary databases.
2. Reproduced and fixed **three intentional authorization vulnerabilities**
   covering object, function and property access; documented real failing and
   passing regression evidence, transaction-safe audit events and a GitHub
   Actions workflow with synthetic credentials (**hosted execution pending**).

Do not add unmeasured business/security impact. Adoption, coverage percentage,
requests per second, latency improvement and incident reduction are
**[PLACEHOLDER — unmeasured; omit from published CV]**.

## Public-material review

README, case study, demo script, findings and validation describe synthetic
accounts. Saved lab captures contain synthetic submission data, redacted
authentication/CSRF headers, and actual pytest output. Passwords are neither
hardcoded in the examples nor included in the evidence. There is no independent
human verification claim or measured presentation duration.

This is a bounded content review, not a repository-wide secret scan or a
guarantee that future screenshots/recordings are safe. Recheck new media before
publication; the checklist does not automatically redact it.

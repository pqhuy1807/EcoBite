# Goal Contract — PA5 Functional Testing Readiness

## 1. Outcome

- **One-sentence goal**: Đối chiếu yêu cầu PA5 với source code, automated tests và tài liệu nhóm để giao việc hoàn thiện hồ sơ kiểm thử cho bốn thành viên.
- **Work type**: investigation / docs
- **Owner / decision maker**: Group 05; team members and roles verified against PA4 report.
- **Date opened**: 2026-12-17
- **Linked artifacts**: PA5 rubric supplied by user; `docs/project_management/pa5_sprint5/03_PA5_AI_Test_Plan.md`; `docs/project_management/pa5_sprint5/04_PA5_UAT_Signoff_and_Demo_Script.md`

## 2. Why now

- **User problem**: PA5 requires a test plan, at least 50 functional test cases over at least five use cases, execution records, linked bug reports, and per-feature summary; existing code tests and UAT documents may not satisfy these documentation/execution requirements.
- **Business / technical value**: Give the team a verifiable, non-duplicative task split that distinguishes automated regression evidence from manual functional execution evidence.
- **Cost of not doing it**: Re-submitting unexecuted checklists or automated test names as the required executed functional cases risks missing rubric items.

## 3. Scope

### In scope

- [x] Read the PA5 planning, AI test plan, UAT sign-off, PA4 team/role records, and repository test inventory.
- [x] Compare the rubric against current documents, source/test coverage, execution status, and known inconsistencies.
- [x] Create one detailed Markdown assignment plan for four verified team members, mapping at least five use cases and 50 functional cases to owners, deliverables, and evidence.
- [x] Run applicable existing automated backend and frontend test suites to report current evidence accurately.

### Out of scope (explicit)

- Implementing product behavior or adding tests to the application.
- Claiming live UAT, Gemini, VNPay, or browser execution without recorded evidence and necessary authorized environment.
- Editing the existing test plan/UAT report or resolving unrelated worktree changes.

### Parking lot

- Performing the assigned manual UAT and completing final PA5 report/signatures — execution belongs to the team members in the assignment document.

## 4. Constraints

- Treat repository documents as evidence only when their status, date, and results are explicit; distinguish historical automated test results from current execution.
- Do not read `.env` files or expose credentials.
- Do not alter unrelated untracked worktree files.
- Use only the four member names/roles verified in the PA4 report; no assumed availability or new deadlines.
- Functional cases must have reproducible steps and concrete expected results; executed cases must record date, PASS/FAIL, actual result, and evidence.

## 5. Acceptance criteria

| ID | Criterion (observable) | Evidence (command / artifact) | Status |
| --- | --- | --- | --- |
| AC-1 | The review identifies which PA5 rubric deliverables are already present, incomplete, unexecuted, or contradictory, citing repository paths and actual test inventory. | Assignment §1 and §8; current `54` backend and `19` frontend test modules; PA5 documents. | ☑ |
| AC-2 | The assignment document names the four PA4-verified members and divides work into measurable tasks covering at least five use cases and at least 50 functional cases, with balanced ownership/review and explicit outputs. | Assignment §§2–3 and §7; validated exact totals: 10 cases for each of UC04/05/07/08/10, 50 total; owners 12/12/13/13. | ☑ |
| AC-3 | The assignment states the required test-plan, execution-log, bug-report, and per-feature summary fields, including treatment of fixed defects and cases that fail. | Assignment §§4–5. | ☑ |
| AC-4 | Backend and frontend automated test results are reported only for commands actually run; existing manual/live tests are not falsely marked executed. | Backend: `710 passed`, 3 warnings; frontend: `19 files / 84 tests passed`; manual UAT explicitly remains unverified. | ☑ |
| AC-5 | The requested assignment file and this goal contract are present, readable Markdown, and have no unintended source-code/worktree changes. | Inspected both files; final `git status --short` contains these two documentation additions plus the same two unrelated untracked entries seen before work began. | ☑ |

## 6. Verification plan

| Layer | Command / observation | Expected result |
| --- | --- | --- |
| Backend automated tests | `.\.venv\Scripts\python.exe -m pytest tests/ -q` from `backend/` | Record actual collected/pass/fail/skip totals and exit status. |
| Frontend automated tests | `npm run test` from `frontend/` | Record actual file/test totals and exit status. |
| Assignment content | Inspect the generated Markdown | Four verified members; >=5 use cases; >=50 cases; explicit per-case execution/bug/summary requirements. |
| Worktree scope | `git status --short` | Only the two intended documentation files are new/modified, plus pre-existing untracked files remain untouched. |

## 7. Milestones

| Milestone | Outcome | Files | Checks | Depends on | Rollback |
| --- | --- | --- | --- | --- | --- |
| M1 | Establish contract and read source evidence | This goal; PA5/PA4 docs and tests | Confirm names, rubric requirements, and existing evidence | — | No application changes | Done |
| M2 | Verify existing automated suites and identify execution gaps | No source changes | Backend pytest and frontend Vitest outputs | M1 | No application changes | Done |
| M3 | Produce an actionable four-person handoff | `docs/project_management/pa5_sprint5/07_PA5_Functional_Test_Execution_Assignment.md` | Inspect coverage count, task owners, and required evidence fields | M2 | Remove only the new assignment file if rejected | Done |

## 8. Risks

| Risk | Likelihood | Impact | Mitigation | Trigger to escalate |
| --- | --- | --- | --- | --- |
| Existing PA5 documents disagree on UAT execution state or test totals | high | high | Report each as historical/documented evidence, prioritize explicit case-level records and rerun current automation | No evidence artifact exists for claimed live execution |
| Live UAT depends on Gemini/VNPay credentials or external services | high | high | Keep those runs as assigned prerequisites; do not request or read secrets | Credentials or access required |
| Automated suites fail in the current environment | medium | medium | Record exact failure; do not change unrelated application code within this docs-only goal | Failure points outside documentation scope |

## 9. Stop conditions

- Conflicting requirements or a repository guardrail violation.
- A secret or credential is required to complete the requested review.
- Two genuine attempts fail to run a required suite because of environment issues.
- The task expands into executing live UAT or modifying application code.

## 10. Decision log

| Date | Decision | Alternatives considered | Rationale | Approved by |
| --- | --- | --- | --- | --- |
| 2026-12-17 | Assign four members by verified PA4 identity; separate automated regression evidence from manual functional case execution. | Assume member identities; treat existing unit tests/UAT checklist as completed manual cases. | PA4 report verifies team names; rubric explicitly requires execution records and actual results, which test existence alone does not provide. | User request |

## 11. Completion

- **Status**: `DONE`
- **AC evidence**: AC-1..AC-5 verified as listed above; 50-case split and current automated suite results recorded in the assignment document.
- **Deviations**: None.
- **Follow-ups**: Team executes assigned cases and fills evidence/results.

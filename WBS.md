# Development WBS

All gates remain open until implementation and test evidence is recorded. No private ledger contents, credentials or personal data. Respect source terms; no broker contact; no changes to existing schedules.

| ID | Work | Dependencies | Acceptance evidence |
|---|---|---|---|
| 01 | Inventory source, tests, workflows | — | File inventory and baseline test result |
| 02 | P0–P7 requirements mapping | 01 | Traceability matrix |
| 03 | SUUMO discovery | 02 | Current list and detail samples |
| 04 | HOME'S discovery | 02 | Current list and detail samples |
| 05 | Third portal discovery | 02 | Current list and detail samples |
| 06 | Ten independent town searches | 03–05 | Per-town coverage, including Tagawa-kita |
| 07 | Pagination | 03–05 | Multi-page and termination tests |
| 08 | Errors and alternate sources | 03–07 | Bounded retries, explicit failure, no bypass |
| 09 | Detail retrieval | 03–08 | Direct unit advertisement evidence |
| 10 | Core field extraction | 09 | Unit-scoped fixtures |
| 11 | Standalone LDK extraction | 10 | Reject combined rooms |
| 12 | Renovation extraction | 10 | Date, scope, unknown vs partial |
| 13 | Listing validity | 09–10 | Expired/unknown vs current; disappearance not sale |
| 14 | Normalization | 10 | Unicode, addresses, units |
| 15 | Building identity | 14 | Stable keys and collision cases |
| 16 | Unit matching | 15 | Floor/area/layout/orientation and conflicts |
| 17 | Eligibility | 11–16 | Boundary tests and unknown state |
| 18 | External configuration | 17 | Validated overrides |
| 19 | Persistent history | 16 | Restart and replay tests |
| 20 | Meaningful differences | 19 | Price changes with provenance |
| 21 | Relisting | 19 | Distinguish discovery/publication/reappearance |
| 22 | 14/30-day history coverage | 19–21 | Gaps and weekly catch-up recorded |
| 23 | Master read | 02 | Private configuration and fallback |
| 24 | Intermediate checkpoint | 06,22,23 | Resume after interruption |
| 25 | Ledger update | 17,20,23 | Revision guard and meaningful differences |
| 26 | Operational logs | 24–25 | Per-source/town status and coverage |
| 27 | Read-back/idempotency | 25–26 | Replay without duplicate writes |
| 28 | Unit tests | 03–27 | Passing offline tests |
| 29 | Integration tests | 28 | End-to-end fixtures |
| 30 | Failure tests | 29 | Unavailable source, partial results, write failure |
| 31 | Live data tests | 30 | Permitted current data; explicit unknowns |
| 32 | Regression tests | 31 | Prior defect cases |
| 33 | GitHub Actions | 28–32 | CI and execution evidence |
| 34 | Notification | 26,33 | At most five meaningful differences; no false zero |
| 35 | Seven consecutive daily runs | 33–34 | Seven dated successful runs |
| 36 | Operations guide | 33–35 | Recovery, configuration, privacy |
| 37 | Final acceptance | 01–36 | All gates verified |

## Execution log
- 2026-12-15: README and latest commit read; private master requirements reviewed previously. Main WBS creation returned an internal error; read-back returned 404. No push CI runs returned for observed baseline commit.
- 2026-12-16: Created diagnostic branch from main. Small WBS creation succeeded (commit 81d973fc3e5da15a65b3753e7565bf3789534325ed8f0000dcc95eef930e183a); branch read-back matched. Testing expanded update on the same branch. No main change or merge. Root cause of earlier failures remains unconfirmed.

- 2026-12-16: Added deterministic Juso P1–P3 coverage/checkpoint contract (`juso_coverage.py`, 9cbf71ae787936869c298b82827d74cb17ba2941659e3e1f91559836696f4910) and seven test cases (`test_juso_coverage.py`, 2026a610c19eafafe5d94f0c6259dcdfe30ec5aa90e1544ce11716f5eb8f7116). Both file contents verified by read-back. Test execution not evidenced by connector; do not mark gates accepted. Existing code inspection found station walking criterion absent in district-wide mode, no live acquisition integration, and conservative unit matching requiring unit number. Added offline regression CI (`.github/workflows/ci.yml`, a82f0d5fe452a81af25ccb6c558fca731c72f1965e75d7a2b3a6ff713d466546); exact read-back confirmed. CI conclusion pending. No main merge. Next: inspect CI result, fix failures, implement Juso-specific station criterion and integrate permitted acquisition. Automated continuation remains paused; attempted reactivation rejected by scheduled-task limit. No existing tasks altered.

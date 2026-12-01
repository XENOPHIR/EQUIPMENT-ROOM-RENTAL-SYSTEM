# DEFECT LOG
## EQUIPMENT-ROOM-RENTAL-SYSTEM (ERRS)

Every defect found from the first requirements review to the final test run. A defect is any fault in an
artifact – requirement, design or code – that makes the system or its verification go wrong. Mistakes in test
scripts themselves are not listed (two, both fixed before their commit).

**Severity:** **High** – a Must requirement cannot work or data can become wrong; **Medium** – wrong result or
action in a normal situation, a workaround exists; **Low** – wrong wording, robustness or maintainability.

| ID | Found on | Type | Description | Severity | How it was found | Fix | Status |
|---|---|---|---|---|---|---|---|
| D-01 | 29.11.2026 | Requirements | FR-24, FR-26 and FR-27 said "at" / "after" the start or end without saying whether the minute itself counts; two readings were possible | Medium | Review: writing acceptance criteria with exact minutes | Exact conditions ("reaches", "later than") and boundary examples – `a6f0789` | Closed |
| D-02 | 29.11.2026 | Requirements | The example of AC-26.1 created a new reservation that broke BR-01 (less than 60 min ahead), so the criterion could never pass | Low | Review: checking every AC example against the business rules | Example times changed – `a6f0789` | Closed |
| D-03 | 30.11.2026 | Requirements | FR-25 allowed a check-out while the previous borrower still had the item (OVERDUE): one item on two loans | High | Modelling: guard of transition T7 in the state machine | FR-25 v1.1 + AC-25.3, UC-06 flow 2e, OI-05 – `db8f9a3` | Closed |
| D-04 | 30.11.2026 | Design | One repository method `due(status, before)` could not express "start ≤ now" (EXPIRED) and "end < now" (OVERDUE) at the same time | Medium | Modelling: sequence diagram of UC-09 | Three methods `to_expire()`, `to_no_show()`, `to_overdue()` – `caee6b1` | Closed |
| D-05 | 30.11.2026 | Design | `record_return()` calls `change_status()` while its own transaction is open; a second `BEGIN` fails in SQLite, so every damaged return would crash | High | Modelling: sequence diagram of UC-07 | Nested transactions as SAVEPOINTs, test IT-13 – `9ace518` | Closed |
| D-06 | 30.11.2026 | Design | The design let `Reservation.move_to()` raise `Refused`, a service-layer class: the domain would depend on the layer above it | Low | Coding the domain layer | `IllegalTransition` in the domain, converted by `BaseService` – `8ea11d2` | Closed |
| D-07 | 01.12.2026 | Design | No way to create the first account: registering a user needs a Lab Manager session, and an empty database has none | High | Coding the console (first start with an empty database) | `AuthService.bootstrap_manager()`, only on an empty database – `234d61c` | Closed |
| D-08 | 01.12.2026 | Code | The limit of BR-01 was printed as "1 h"; the specification and AC-18.1 say "60 min" | Low | Unit tests UT-11, UT-12, UT-20 failed on their first run (BVA) | `duration()` prints up to 60 minutes as "N min" – `8fca271` | Closed |
| D-09 | 01.12.2026 | Code | "My reservations" was sorted by start time; AC-20.1 asks for the newest reservation first | Low | Test design: deriving IT-40 from AC-20.1 | Sorted by creation time, newest first – `4649b1d` | Closed |
| D-10 | 01.12.2026 | Code | `main()` left the database file open after `--seed-demo` and after a crash; on Windows an open file cannot be deleted or copied | Low | Code review while adding the Windows job to CI | `try / finally` closes the database on every path – `cdfb70f` | Closed |
| D-11 | 01.12.2026 | Code (regression) | Change request CR-01 inserted "Extend a loan" in the middle of the Lab Manager menu and moved the numbers of four commands: typing the old number for "Register a user" changed a resource status | Medium | Regression run: system tests ST-05 and ST-09 failed | New menu items only at the end of a menu – `dfbec8f` | Closed |
| D-12 | 01.12.2026 | Requirements | NFR-03 said its input count is checked in the system test of UC-02 (browsing); creating a reservation is UC-03, so a tester following the spec would test the wrong flow | Low | Review: the generated test report put NFR-03 next to ST-03 (a UC-03 test) | NFR-03 now names UC-03 (specification v1.2) | Closed |

## Summary

| Type | Found | Of which High | Found while writing (review, modelling, coding) | Found by tests |
|---|---|---|---|---|
| Requirements | 4 | 1 | 4 | 0 |
| Design | 4 | 2 | 4 | 0 |
| Code | 4 | 0 | 2 | 2 |
| **Total** | **12** | **3** | **10** | **2** |

Two of the three High defects (D-03, D-05) were found before any code existed, by drawing the state machine
and the sequence diagrams; the third (D-07) appeared the first time the program was started on an empty
database. The tests found the defects that only show up when the code runs: a wording difference against an
acceptance criterion and a regression caused by a change request.

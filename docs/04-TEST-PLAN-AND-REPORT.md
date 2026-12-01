# TEST PLAN AND TEST REPORT
## EQUIPMENT-ROOM-RENTAL-SYSTEM (ERRS)

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0 | 01.12.2026 | Murad Babayev | Test plan; report generated from the full run of the suite (requirements v1.2, CR-01 included) |

Section 1 is the plan. Section 2 is the report: its tables are produced by `python tools/make_reports.py`
from one real run, so every "actual result" below is what the program really did. Defects are recorded in
[`05-DEFECT-LOG.md`](05-DEFECT-LOG.md); the link from every requirement to its tests is in
[`07-TRACEABILITY-MATRIX.md`](07-TRACEABILITY-MATRIX.md).

---

## 1. TEST PLAN

### 1.1 Scope and objectives

- **In scope:** all Must and Should requirements of specification v1.2 (FR-01 – FR-33, FR-45), the business
  rules BR-01 – BR-11 and the non-functional requirements NFR-01 – NFR-11.
- **Out of scope:** the Could and Won't requirements FR-34 – FR-44 (not in this release) and the look of the
  console beyond what the requirements ask.
- **Objectives:** show that every requirement behaves as its acceptance criteria say, find defects as early as
  possible, and protect the working system against regressions (for example by change request CR-01).

### 1.2 Test levels

| Level | Object under test | Files | Database / time |
|---|---|---|---|
| Unit | lifecycle table, rule objects, role policies, clocks – no database | `test_lifecycle.py`, `test_rules.py`, `test_clock.py` | none / fixed values |
| Integration | repositories and services working together on SQLite | `test_repositories.py`, `test_services.py` | SQLite in memory / `FixedClock` |
| System | the whole program through its console: `main()` → menus → services → SQLite file | `test_cli.py` | temporary file / `FixedClock`, typed input from a script |

The acceptance criteria (AC-xx.y) of the specification are the test oracle: each integration and system test
names the AC it checks in its docstring.

### 1.3 Test design techniques

| Technique | Used for | Examples |
|---|---|---|
| Equivalence partitioning (EP) | classes of input and of status | the 9 statuses split into active / not active (IT-05), invalid user and resource data (IT-66, IT-67) |
| Boundary value analysis (BVA) | every time and length limit, tested at the limit and one minute beyond | lead time 10:59 / 11:00 (UT-12, IT-32), room 4 h / 4 h 1 min (UT-14, IT-34), check-out window 10:44 / 10:45 / 11:30 / 11:31 (IT-48), login lock 10:04 / 10:05 (IT-22) |
| Decision table (DT) | initial status (FR-17) and access (FR-15) | the AC-17.1 table (IT-37), six combinations of flags and roles (UT-10) |
| State transition (ST) | the reservation lifecycle and the resource status | all 10 valid and all 71 invalid status pairs (UT-01, UT-02), resource status changes (IT-26), cancel / approve / return per state |
| Use-case scenarios (UC) | main and alternative flows of UC-01 – UC-11 | whole lending cycle at the desk (ST-05), extension of a loan (IT-60, ST-13) |
| Timed tests (PERF) | NFR-01, NFR-02 | 10 000 reservations, one request ≤ 200 ms (IT-59); login prompt ≤ 2 s (ST-10, automated instead of the manual run the spec planned) |
| Inspection (INSPECT) | NFR-05 | no PIN in a dump of the database (IT-24) or on the screen (ST-09) |

### 1.4 Tools and environment

- **pytest** with **pytest-cov** (statement and branch coverage) and **ruff** as linter.
- Time is a test input: `FixedClock` replaces the system clock, so time rules are tested at exact minutes.
- System tests give the program a `rich` console that writes into a string and a script of typed lines.
- **CI:** GitHub Actions on every push – Ubuntu and Windows × Python 3.11, 3.12, 3.13 (NFR-10).
- **One command:** `python run_tests.py` runs the linter and all tests with the 85 % coverage gate;
  `python tools/make_reports.py` repeats the run and regenerates Section 2 and the traceability matrix.

### 1.5 Entry and exit criteria

**Entry** (a feature is ready to be tested): its requirements have acceptance criteria; the code is on its
feature branch and passes the linter; the clock times and data needed by the AC are known.

**Exit** (a branch may be merged into `main`, the release may be submitted): all tests pass in all six CI
jobs; statement coverage ≥ 85 % (NFR-09); every Must requirement has at least one passing test; no open
defect of severity High or Medium. Section 2.5 checks these criteria against the run.

### 1.6 Test data

- Integration tests: the clock stands at **01.12.2026 10:00** unless the AC says otherwise; four users
  (S1 and S2 Students, T1 Staff, M1 Lab Manager) and four resources (CAM-01 needs approval, LAP-01 does not,
  OSC-01 is for Staff only, R-204 is a room).
- System tests start from a copy of a database filled with `--seed-demo` (the accounts of the README).

### 1.7 Risks and how the plan deals with them

| Risk | Handling |
|---|---|
| Tests that depend on the real time give random results | time is injected (`FixedClock`) and counted in whole minutes |
| Tests pass but a requirement is never tested | the traceability matrix is generated from the test markers and lists every requirement without a test |
| A change breaks old behaviour | the full suite runs in CI on every push; for CR-01 this found defect D-11 |
| PBKDF2 makes the suite slow | the test PIN is hashed once per run; system tests copy one seeded file |

---

## 2. TEST REPORT

<!-- GENERATED:START -->
Generated by `tools/make_reports.py` on 01.12.2026 from one run of the whole suite (Python 3.13.18, Linux).

### 2.1 Summary

| Level | Test cases (functions) | Executions incl. parameters | Passed | Failed |
|---|---|---|---|---|
| Unit | 22 | 136 | 136 | 0 |
| Integration | 68 | 139 | 139 | 0 |
| System | 13 | 13 | 13 | 0 |
| **Total** | **103** | **288** | **288** | **0** |

| Technique | Test cases |
|---|---|
| equivalence partitioning (EP) | 40 |
| boundary value analysis (BVA) | 26 |
| use-case scenario (UC) | 19 |
| state transition (ST) | 10 |
| no requirement – see the traceability matrix (-) | 2 |
| decision table (DT) | 2 |
| inspection of stored data / screen (INSPECT) | 2 |
| timed (performance) (PERF) | 2 |

### 2.2 Test cases

Input and expected result come from the docstring of each test (`input => expected`); the actual result and the verdict come from the run. A row with several executions is a parametrised test: every execution has its own input and boundary value.

| ID | Level | Requirement | Technique | Input | Expected | Actual | Result |
|---|---|---|---|---|---|---|---|
| UT-01 | Unit | FR-19, FR-23, FR-24, FR-25, FR-26, FR-27, FR-28, FR-30 | ST | each of the 10 transitions T3-T12 | allowed, check() raises nothing | as expected (10/10) | PASS |
| UT-02 | Unit | FR-19, FR-23, FR-24, FR-25, FR-26, FR-27, FR-28, FR-30 | ST | each of the other 71 status pairs | IllegalTransition | as expected (71/71) | PASS |
| UT-03 | Unit | FR-19, FR-23, FR-24, FR-26, FR-28 | ST | REJECTED, CANCELLED, EXPIRED, NO_SHOW, RETURNED | no outgoing transition | as expected (1/1) | PASS |
| UT-04 | Unit | FR-23 | ST | PENDING -> APPROVED, then APPROVED -> PENDING | second refused, status stays APPROVED | as expected (1/1) | PASS |
| UT-05 | Unit | FR-10 | BVA | 10:00-12:00 vs intervals touching / 1 min inside / inside | overlap only when really sharing time | as expected (5/5) | PASS |
| UT-06 | Unit | FR-28 | BVA | end 12:00, returned 11:50 / 12:00 / 12:01 | not late / not late / late | as expected (3/3) | PASS |
| UT-07 | Unit | FR-26 | EP | SystemClock().now() | seconds and microseconds are 0 (whole minutes, AC-26.1) | as expected (1/1) | PASS |
| UT-08 | Unit | – | – | FixedClock at 10:00, advance 31 min / 1 h, set | 10:31 / 11:31 / new time (test tool) | as expected (1/1) | PASS |
| UT-09 | Unit | BR-02, BR-05, BR-06, BR-08 | EP | StudentPolicy, StaffPolicy | 14 d / 72 h / 2 / 7 d and 30 d / 168 h / 5 / no block | as expected (1/1) | PASS |
| UT-10 | Unit | FR-15, FR-17 | DT | resource flags x requester role | may book? needs approval? (AC-15.1, AC-17.1) | as expected (6/6) | PASS |
| UT-11 | Unit | FR-18, NFR-04 | EP | 30, 60, 240, 270, 4320 minutes | "30 min", "60 min", "4 h", "4 h 30 min", "72 h" | as expected (5/5) | PASS |
| UT-12 | Unit | FR-11, BR-01, NFR-04 | BVA | now 10:00, start 10:59 / 11:00 / 09:00 | refused BR-01 with "60 min" / accepted / refused (AC-11.1) | as expected (3/3) | PASS |
| UT-13 | Unit | FR-12, BR-02, NFR-04 | BVA | now 01.12 10:00: Student 15.12 10:00 / 10:01, Staff 31.12 10:00 / 10:01 | ok / BR-02 (AC-12.1) | as expected (4/4) | PASS |
| UT-14 | Unit | FR-13, BR-03, BR-04, BR-05, NFR-04 | BVA | start 02.12 10:00, room 29 min / 30 min / 4 h / 4 h 1 min, equipment 72 h / 168 h +- 1 min (AC-13) |  | as expected (8/8) | PASS |
| UT-15 | Unit | FR-14, BR-06, NFR-04 | BVA | Student with 1 / 2 active, Staff with 4 / 5 active | ok / BR-06 (AC-14) | as expected (4/4) | PASS |
| UT-16 | Unit | FR-16 | EP | resource AVAILABLE / MAINTENANCE / RETIRED | ok / FR-16 / FR-16 (AC-16.1) | as expected (3/3) | PASS |
| UT-17 | Unit | FR-15 | EP | Staff-only oscilloscope requested by Student / Staff | FR-15 / ok (AC-15.1) | as expected (1/1) | PASS |
| UT-18 | Unit | FR-21, BR-08, NFR-04 | BVA | late return 01.12 10:00, request at 08.12 09:59 / 10:00, Staff, no late return | BR-08 / ok (AC-21) | as expected (4/4) | PASS |
| UT-19 | Unit | FR-10, NFR-07 | EP | blocking reservation of user S2 | FR-10 message with the busy time but without "S2" | as expected (1/1) | PASS |
| UT-20 | Unit | FR-18, NFR-04 | EP | room 10:30-14:31 asked at 10:00 | BR-01 ("60 min") and BR-04 ("4 h") in one list (AC-18.1) | as expected (1/1) | PASS |
| UT-21 | Unit | FR-18, NFR-04 | EP | worst possible request | 7 violations (BR-01 and BR-02 exclude each other), each with ID and limit | as expected (1/1) | PASS |
| UT-22 | Unit | FR-17 | EP | RolePolicy() without a role | TypeError (only StudentPolicy and StaffPolicy can exist) | as expected (1/1) | PASS |
| IT-01 | Integration | FR-04, FR-02 | EP | add user, save login state 3 / 10:05, unknown ID | same values back, None | as expected (1/1) | PASS |
| IT-02 | Integration | FR-04 | EP | user with role ADMIN | IntegrityError from the CHECK constraint | as expected (1/1) | PASS |
| IT-03 | Integration | FR-09 | BVA | end 2 h before start / end = start | IntegrityError | as expected (1/1) | PASS |
| IT-04 | Integration | FR-10 | BVA | APPROVED 10:00-12:00 vs 09-10, 12-13, 09-10:01, 11:59-13, other resource | only the two real overlaps | as expected (1/1) | PASS |
| IT-05 | Integration | FR-10, FR-14, BR-06 | EP | one reservation in each of the 9 statuses | only the 4 active ones block and count | as expected (9/9) | PASS |
| IT-06 | Integration | FR-24 | BVA | PENDING from 10:00 at 09:59 / 10:00 | not due / due (AC-24.1) | as expected (1/1) | PASS |
| IT-07 | Integration | FR-26, BR-07 | BVA | APPROVED from 10:00 at 10:30 / 10:31 | not due / due (AC-26.1) | as expected (1/1) | PASS |
| IT-08 | Integration | FR-27 | BVA | CHECKED_OUT until 12:00 at 12:00 / 12:01 | not due / due (AC-27.1) | as expected (1/1) | PASS |
| IT-09 | Integration | FR-30 | EP | 5 reservations around now 10:00 | only APPROVED 10:01 and PENDING next day | as expected (1/1) | PASS |
| IT-10 | Integration | FR-25 | EP | OVERDUE A + APPROVED B on CAM-01 | on_loan returns A | as expected (1/1) | PASS |
| IT-11 | Integration | FR-21 | EP | returns on time, 30 min late, 3 h late | latest late return; none for another user | as expected (1/1) | PASS |
| IT-12 | Integration | NFR-08 | EP | insert + status change, then error inside the transaction | nothing stored | as expected (1/1) | PASS |
| IT-13 | Integration | NFR-08 | EP | outer insert ok, inner status change fails | insert kept, status unchanged | as expected (1/1) | PASS |
| IT-14 | Integration | FR-32 | EP | entry about nothing / about two things / about one | refused, refused, stored; SYSTEM for no actor | as expected (1/1) | PASS |
| IT-15 | Integration | NFR-11 | EP | UPDATE and DELETE on audit_log | aborted by the triggers, entry still there | as expected (1/1) | PASS |
| IT-16 | Integration | FR-29 | EP | second report / blank description for the same reservation | IntegrityError | as expected (1/1) | PASS |
| IT-17 | Integration | FR-07 | EP | filters type, category in other case, status, combination | matching resources only | as expected (1/1) | PASS |
| IT-18 | Integration | FR-28 | EP | reservation checked out and returned DAMAGED late | all fields read back equal | as expected (1/1) | PASS |
| IT-19 | Integration | FR-22 | EP | PENDING 09.12, PENDING 08.12, APPROVED 07.12 | 08.12, 09.12 | as expected (1/1) | PASS |
| IT-20 | Integration | FR-09 | EP | reservation for unknown user / unknown resource | IntegrityError | as expected (1/1) | PASS |
| IT-21 | Integration | FR-01 | EP | S1 with 1234 / 9999 / unknown ID | session STUDENT / "invalid user ID or PIN" twice (AC-01.1, AC-01.2) | as expected (1/1) | PASS |
| IT-22 | Integration | FR-02, BR-09 | BVA | 3 wrong PINs at 10:00, correct PIN at 10:04 / 10:05 | "locked until 10:05" / session (AC-02.1, AC-02.2) | as expected (1/1) | PASS |
| IT-23 | Integration | FR-04, FR-01 | BVA | PIN 3 / 4 / 6 / 7 digits / letters, then the same ID again | refused / created and can log in (AC-04) | as expected (5/5) | PASS |
| IT-24 | Integration | NFR-05 | INSPECT | register two users with PIN 482913 | no "482913" anywhere in the database, different salts and hashes | as expected (1/1) | PASS |
| IT-25 | Integration | FR-05, FR-32 | EP | resource without name / with type TRUCK / valid camera | FR-05 / FR-05 / AVAILABLE + 1 audit entry (AC-05.1) | as expected (1/1) | PASS |
| IT-26 | Integration | FR-06, FR-32 | ST | AVAILABLE -> MAINTENANCE -> AVAILABLE -> RETIRED -> AVAILABLE | ok, ok, ok, refused; 3 audit entries (AC-06) | as expected (1/1) | PASS |
| IT-27 | Integration | FR-07 | EP | filter type ROOM / status AVAILABLE after LAP-01 -> MAINTENANCE | only R-204 / no LAP-01 (AC-07.1) | as expected (1/1) | PASS |
| IT-28 | Integration | FR-08, NFR-07 | EP | S1 holds CAM-01 12:00-14:00 on 01.12; S2 / Lab Manager view the day | "Busy" / "S1" (AC-08.1, AC-08.2) | as expected (1/1) | PASS |
| IT-29 | Integration | FR-09, FR-32 | UC | S1 books LAP-01 02.12 10:00-12:00 | one APPROVED reservation owned by S1, audit "- -> APPROVED" (AC-09.1) | as expected (1/1) | PASS |
| IT-30 | Integration | FR-10 | BVA | APPROVED 10:00-12:00, new 11:00-13:00 / 09:00-10:00 / 12:00-14:00 | FR-10 / ok / ok (AC-10.1) | as expected (3/3) | PASS |
| IT-31 | Integration | FR-10 | EP | CANCELLED 10:00-12:00, new request 10:00-12:00 | accepted (AC-10.2) | as expected (1/1) | PASS |
| IT-32 | Integration | FR-11, BR-01 | BVA | now 10:00, start 10:59 / 11:00 | BR-01 / accepted (AC-11.1) | as expected (2/2) | PASS |
| IT-33 | Integration | FR-12, BR-02 | BVA | now 01.12 10:00: Student 15.12 10:00 / 10:01, Staff 31.12 10:00 / 10:01 | ok / BR-02 (AC-12.1) | as expected (4/4) | PASS |
| IT-34 | Integration | FR-13, BR-03, BR-04, BR-05 | BVA | start 02.12 10:00: room 29 min / 30 min / 4 h / 4 h 1 min; laptop 72 h / 168 h +- 1 min (AC-13.1, AC-13.2) |  | as expected (8/8) | PASS |
| IT-35 | Integration | FR-14, BR-06 | BVA | Student: 2 active | 3rd refused; 1 active + 1 CANCELLED => accepted. Staff: 5 active => 6th refused (AC-14) | as expected (1/1) | PASS |
| IT-36 | Integration | FR-15, FR-16 | EP | Student / Staff ask for OSC-01 (Staff only); CAM-01 in MAINTENANCE | FR-15 / ok; FR-16 (AC-15.1, AC-16.1) | as expected (1/1) | PASS |
| IT-37 | Integration | FR-17 | DT | requires approval yes/no x Student/Staff | PENDING only for yes + Student (AC-17.1) | as expected (4/4) | PASS |
| IT-38 | Integration | FR-18, NFR-04 | EP | room 10:30-14:31 requested at 10:00 | BR-01 "60 min" and BR-04 "4 h" in one refusal (AC-18.1) | as expected (1/1) | PASS |
| IT-39 | Integration | FR-19 | ST | owner cancels APPROVED before start | CANCELLED; after start / other user / CHECKED_OUT => FR-19 (AC-19) | as expected (1/1) | PASS |
| IT-40 | Integration | FR-20, NFR-07 | UC | S1 has 2 reservations (2nd rejected "lens is broken"), S2 has 1 | S1 sees his 2, newest first, with reason | as expected (1/1) | PASS |
| IT-41 | Integration | FR-21, BR-08 | BVA | late return at 01.12 10:00; request made 08.12 09:59 / 10:00; Staff | BR-08 / ok / no block (AC-21) | as expected (3/3) | PASS |
| IT-42 | Integration | FR-22 | UC | PENDING at 12:00, 09:00, 10:00 + one APPROVED | listed 09:00, 10:00, 12:00 (AC-22.1) | as expected (1/1) | PASS |
| IT-43 | Integration | FR-23 | ST | approve | APPROVED; reject "busy" => FR-23; reject "lens is broken" => REJECTED; again => FR-23 (AC-23) | as expected (1/1) | PASS |
| IT-44 | Integration | FR-24, FR-32 | BVA | PENDING starting 12:00: apply at 11:59 / 12:00 | PENDING / EXPIRED with actor SYSTEM (AC-24.1) | as expected (1/1) | PASS |
| IT-45 | Integration | FR-26, BR-07, FR-10 | BVA | APPROVED 11:00-15:00 not picked up: 11:30 / 11:31 | APPROVED / NO_SHOW; then 12:45-13:45 accepted (AC-26.1) | as expected (1/1) | PASS |
| IT-46 | Integration | FR-27 | BVA | CHECKED_OUT, end 12:00: apply at 12:00 / 12:01 | CHECKED_OUT / OVERDUE (AC-27.1) | as expected (1/1) | PASS |
| IT-47 | Integration | FR-31 | UC | PENDING for 11:00, program "closed", restarted at 13:00 with new services | EXPIRED after apply (AC-31.1) | as expected (1/1) | PASS |
| IT-48 | Integration | FR-25, BR-10, BR-07 | BVA | APPROVED from 11:00: check-out at 10:44 / 10:45 / 11:30 / 11:31 | BR-10 / ok / ok / BR-07 (AC-25.1) | as expected (4/4) | PASS |
| IT-49 | Integration | FR-25 | EP | resource in MAINTENANCE; reservation PENDING | FR-25 both (AC-25.2) | as expected (1/1) | PASS |
| IT-50 | Integration | FR-25, FR-28 | UC | A 11-12 OVERDUE at 12:10: check-out of B 12-13 | FR-25 "still on loan"; after return 12:15 ok (AC-25.3) | as expected (1/1) | PASS |
| IT-51 | Integration | FR-28 | ST | return 11:50 (end 12:00) | not late; OVERDUE returned 12:20 => late; return of APPROVED => FR-28 (AC-28) | as expected (1/1) | PASS |
| IT-52 | Integration | FR-29, FR-30, FR-32 | UC | DAMAGED, no text | FR-29; "screen cracked" => report, LAP-01 MAINTENANCE, later booking CANCELLED (AC-29) | as expected (1/1) | PASS |
| IT-53 | Integration | FR-30 | UC | at 10:00 LAP-01 -> MAINTENANCE: APPROVED 11:00 and PENDING 14:00 CANCELLED, CHECKED_OUT kept (AC-30.1) |  | as expected (1/1) | PASS |
| IT-54 | Integration | FR-32 | ST | request -> approve -> check out -> overdue -> return | 5 entries, oldest first, actors S1, M1, M1, SYSTEM, M1 | as expected (1/1) | PASS |
| IT-55 | Integration | FR-33, FR-03 | EP | Student asks for a history | "not allowed for role STUDENT"; manager without any ID => FR-33 (AC-33.1) | as expected (1/1) | PASS |
| IT-56 | Integration | FR-03, NFR-06 | EP | each of 10 Lab Manager commands run by Student and Staff | "not allowed for role X", no change (AC-03.1) | as expected (20/20) | PASS |
| IT-57 | Integration | FR-03 | EP | request / cancel / own list by the Lab Manager | "not allowed for role LAB_MANAGER" (AC-03.2, A-06) | as expected (3/3) | PASS |
| IT-58 | Integration | NFR-08 | EP | refused request (2 violations), reject with short reason, return of a PENDING one | same database dump | as expected (3/3) | PASS |
| IT-59 | Integration | NFR-01, FR-10 | PERF | 10 000 reservations in the database, one new request with all rule checks | at most 200 ms | as expected (1/1) | PASS |
| IT-60 | Integration | FR-45, FR-32 | UC | S1 has LAP-01 11:00-12:00 CHECKED_OUT, extend to 14:00 | end 14:00, CHECKED_OUT, note in audit (AC-45.1) | as expected (1/1) | PASS |
| IT-61 | Integration | FR-45, BR-11 | ST | 2nd extension | BR-11; APPROVED (not handed out) and OVERDUE loans => FR-45; earlier end => FR-45 (AC-45.2) | as expected (1/1) | PASS |
| IT-62 | Integration | FR-45, FR-10 | BVA | next reservation of LAP-01 from 13:00; extend 11-12 loan to 13:30 / 13:00 | FR-10 / ok (AC-45.3) | as expected (2/2) | PASS |
| IT-63 | Integration | FR-45, BR-04, BR-05 | BVA | Student loan from 01.12 11:00: laptop to 04.12 11:00 / 11:01, room to 15:00 / 15:01 | ok / BR-05, ok / BR-04 | as expected (4/4) | PASS |
| IT-64 | Integration | FR-45, FR-27, FR-28 | UC | loan 11-12 extended to 14:00: status at 12:30, return at 13:30 | still CHECKED_OUT, returned not late | as expected (1/1) | PASS |
| IT-65 | Integration | FR-45 | EP | file with the v1.1 schema (no extended_at, no note) + 1 reservation | columns added, reservation kept | as expected (1/1) | PASS |
| IT-66 | Integration | FR-04, FR-01 | EP | ID with a space / empty name / role ADMIN / everything wrong | FR-04 (and FR-01) for each problem, no user | as expected (4/4) | PASS |
| IT-67 | Integration | FR-05 | EP | resource ID with a space / minimum role LAB_MANAGER / four wrong fields | one FR-05 per problem | as expected (3/3) | PASS |
| IT-68 | Integration | FR-23, FR-25, FR-28, FR-45, FR-06, FR-01 | EP | reservation #999 / resource NOPE in every desk command; command without a session | refused with its FR | as expected (7/7) | PASS |
| ST-01 | System | FR-04, FR-01 | UC | empty database: create M9 / "Nigar Manager" / PIN 9876, log in, log out, quit | manager menu shown | as expected (1/1) | PASS |
| ST-02 | System | FR-04, FR-05 | UC | --seed-demo on the seeded copy | exit code 1; S1 / 1234 can log in and sees 5 resources | as expected (1/1) | PASS |
| ST-03 | System | FR-09, FR-17, FR-20, NFR-03 | UC | S1: menu 3, LAP-01, 02.12.2026, 10:00, 12:00, y | "#1 is APPROVED" after exactly 5 inputs, listed in menu 4 | as expected (1/1) | PASS |
| ST-04 | System | FR-18, NFR-04, FR-11, FR-13 | UC | S1 books room R-204 today 10:30-14:31 at 10:00 | "Refused BR-01 ... 60 min" and "Refused BR-04 ... 4 h" | as expected (1/1) | PASS |
| ST-05 | System | FR-17, FR-22, FR-23, FR-25, FR-28, FR-29, FR-30, FR-33 | UC | S1 asks for CAM-01 (PENDING); M1 approves, hands out 11:50, takes back DAMAGED | history of #1 shows all | as expected (1/1) | PASS |
| ST-06 | System | FR-08, NFR-07 | UC | S1 books LAP-01 02.12 10-12; S2 opens the schedule of LAP-01 for 02.12 | "Busy", no "S1" | as expected (1/1) | PASS |
| ST-07 | System | FR-02, BR-09 | UC | S1 types 0000 three times, then the right PIN at 10:03 | three refusals and "locked until 10:05" | as expected (1/1) | PASS |
| ST-08 | System | FR-31, FR-24 | UC | S1 asks for CAM-01 at 12:00 (PENDING); program started again at 13:00, S1 opens menu 4 | EXPIRED (AC-31.1) | as expected (1/1) | PASS |
| ST-09 | System | NFR-05 | INSPECT | log in with PIN 1234, register T9 with PIN 482913 | neither PIN printed, "****" printed instead | as expected (1/1) | PASS |
| ST-10 | System | NFR-02 | PERF | start the program and quit at once | first prompt printed in under 2 s | as expected (1/1) | PASS |
| ST-11 | System | FR-03 | UC | S1 and M1 log in | student menu has no "Check out"; manager menu has no "New reservation" | as expected (1/1) | PASS |
| ST-12 | System | – | – | S1: menu 3 with date "32.13.2026", then menu 9, then menu 4 | input error, unknown choice, still running | as expected (1/1) | PASS |
| ST-13 | System | FR-45, FR-32 | UC | S1 books LAP-01 11-12, M1 hands it out at 11:00, extends it to 14:00 (menu 10) | due 14:00, note in history | as expected (1/1) | PASS |

### 2.3 Coverage

Statement and branch coverage of `src/errs` (pytest-cov):

| Module | Statements | Missed | Branches | Coverage |
|---|---|---|---|---|
| `__init__.py` | 1 | 0 | 0 | 100 % |
| `__main__.py` | 3 | 3 | 0 | 0 % |
| `cli.py` | 256 | 31 | 66 | 86 % |
| `clock.py` | 16 | 0 | 0 | 100 % |
| `db.py` | 49 | 0 | 10 | 100 % |
| `domain.py` | 151 | 1 | 8 | 99 % |
| `repositories.py` | 120 | 2 | 12 | 97 % |
| `rules.py` | 97 | 0 | 22 | 100 % |
| `services.py` | 360 | 1 | 116 | 99 % |
| **Total** | **1053** | **38** | **234** | **95.6 %** |

### 2.4 Non-functional requirements

| NFR | How the specification says to verify it | Test cases | Result |
|---|---|---|---|
| NFR-01 | Timed automated test with 10 000 generated reservations | IT-59 | PASS |
| NFR-02 | Timed manual run, recorded in the test report | ST-10 | PASS |
| NFR-03 | Count inputs in the system test of UC-03 | ST-03 | PASS |
| NFR-04 | Every rule test asserts the rule ID in the message | UT-11, UT-12, UT-13, UT-14, UT-15, UT-18, UT-20, UT-21, IT-38, ST-04 | PASS |
| NFR-05 | Unit test of the hash function; inspection of the database file | IT-24, ST-09 | PASS |
| NFR-06 | One automated test per Lab Manager function and role | IT-56 | PASS |
| NFR-07 | Automated test of FR-08 and FR-20 output | UT-19, IT-28, IT-40, ST-06 | PASS |
| NFR-08 | Integration tests compare the database before and after a refused command | IT-12, IT-13, IT-58 | PASS |
| NFR-09 | Coverage report and linter output in CI | CI + `run_tests.py`: ruff, coverage gate 85 % (2.3) | see CI |
| NFR-10 | CI run on Ubuntu; manual run on Windows | CI: Ubuntu + Windows, Python 3.11 / 3.12 / 3.13 | see CI |
| NFR-11 | No update or delete function exists for the audit table; code review checklist | IT-15 | PASS |

### 2.5 Exit criteria

| Criterion | Target | Result | Met |
|---|---|---|---|
| All tests pass | 0 failed | 0 failed of 288 | yes |
| Coverage of `src/errs` (NFR-09) | ≥ 85 % | 95.6 % | yes |
| Must requirements verified (passing test or CI gate) | 38 | 38 | yes |
| Open High / Medium defects (defect log) | 0 | 0 | yes |
| CI on every push | 6 / 6 jobs green | GitHub Actions, badge in the README | see GitHub |
<!-- GENERATED:END -->

### 2.6 What coverage tells us – and what it does not

- **It tells** which lines and branches ran at least once. The few uncovered lines are mostly in the console:
  the interactive `Prompt.ask` path (system tests type through a script instead), some messages for typing
  errors, and the two-line start wrapper `__main__.py`.
- **It does not tell** that a result was checked. A line can run without any assertion about it; therefore
  every test asserts the expected value of its acceptance criterion (status, rule ID, limit text).
- **It does not show missing code.** A requirement that was never implemented has no lines that could be
  "missed"; only the traceability matrix shows such a gap.
- **It does not cover combinations.** Each rule reaches 100 % branch coverage alone, but not every
  combination of rules is tested; UT-21 checks only the worst case where seven rules fail together.
- **It says nothing about usability or speed.** NFR-02 and NFR-03 need their own measurements (ST-10, ST-03).

### 2.7 Defects found

Twelve defects were found and fixed: four in the requirements, four in the design and four in the code. One
of the code defects was a regression caused by change request CR-01 and was caught only by the system tests.
Details, severity and the fix of each are in [`05-DEFECT-LOG.md`](05-DEFECT-LOG.md). Two test-script mistakes
(a system test split the screen text at the wrong word) are not counted as product defects.

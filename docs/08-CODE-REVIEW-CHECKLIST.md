# CODE REVIEW CHECKLIST
## EQUIPMENT-ROOM-RENTAL-SYSTEM (ERRS)

| Field | Value |
|---|---|
| Reviewed | all files in `src/errs/` (domain, rules, clock, db, repositories, services, cli) after the merge of the business logic, the console and CR-01 (`main` at `556f6d0`) |
| Reviewer / date | Murad Babayev (self-review), 01.12.2026 |
| Method | every file read against the questions below; the coverage report, `ruff` and `grep` used where a question can be checked by a tool (commands in the last column) |
| Result | 22 questions: 16 passed at once, 6 failed and were fixed (R-01 – R-06; R-06 had already come up while adding Windows to CI) |

**Legend:** ✔ passed · ✘ → ✔ failed, fixed in the commit named in the findings.

## 1. Checklist

| # | Area | Question | Result | Evidence |
|---|---|---|---|---|
| 1 | Correctness | Does every Must requirement have code and at least one passing test? | ✔ | traceability matrix: 38 / 38 |
| 2 | Correctness | Are time limits compared exactly as the acceptance criteria say (≤ or <)? | ✔ | boundary tests at the limit and one minute beyond (UT-12 – UT-18, IT-06 – IT-08, IT-48) |
| 3 | Correctness | Does every reservation status change go through the lifecycle table? | ✔ | `grep "\.status ="` finds only `move_to()` and the first status of a new resource |
| 4 | Correctness | Does a refused or failed command leave all tables unchanged? | ✔ | one transaction per command; IT-12, IT-13, IT-58 compare database dumps |
| 5 | Security | Are all SQL statements parameterised, with no user input in the SQL text? | ✘ → ✔ | R-05 |
| 6 | Security | Are PINs stored only as salted hashes and compared in constant time? | ✔ | PBKDF2-HMAC-SHA256, 200 000 iterations, `os.urandom` salt, `hmac.compare_digest`; IT-24, ST-09 |
| 7 | Security | Is every Lab Manager function checked in the service layer, not only hidden in the menu? | ✔ | `_require()` is the first line of every service command; IT-56 (10 commands × 2 roles) |
| 8 | Privacy | Can a Student or Staff member ever see another user's ID or name? | ✔ | schedule labels "Busy", overlap message without names; IT-28, ST-06, UT-19 |
| 9 | Design | Do imports follow the layers (the domain imports nothing above it)? | ✔ | `grep "^from errs"`: domain, clock, db import no project module; rules → domain only |
| 10 | Design | Do classes and methods match the design class diagrams? | ✔ | design v1.2 updated; every difference is listed in Section 8.4 of the design document |
| 11 | Design | Are the patterns used the way the design says (Repository, Strategy, state table, rule objects, injected clock)? | ✔ | one class per pattern element, see design Section 6.1 |
| 12 | Maintainability | Is any business logic written twice? | ✘ → ✔ | R-01 |
| 13 | Maintainability | Is there dead code? | ✘ → ✔ | R-03 |
| 14 | Maintainability | Are all limits named constants (no magic numbers)? | ✔ | BR-01 – BR-11 as constants in `domain.py` and in the role policies |
| 15 | Maintainability | Can an abstract concept be used by mistake as a concrete one? | ✘ → ✔ | R-02 |
| 16 | Maintainability | Does the code pass the linter? | ✔ | `ruff check src tests`: 0 errors, also in CI |
| 17 | Readability | Does every module start with a short statement of its job; are names clear? | ✔ | module docstrings; one service method per menu command |
| 18 | Reliability | Are files and connections closed on every path, also after an error? | ✘ → ✔ | R-06 |
| 19 | Reliability | Do typing errors in the console stop the program? | ✔ | `run_command()` prints the error and continues; ST-12 |
| 20 | Tests | Are the error paths tested, not only the main flow? | ✘ → ✔ | R-04 |
| 21 | Tests | Is time injected, so no test depends on the real clock? | ✔ | `FixedClock` in every time-based test |
| 22 | Tests | Do tests check results, not only that the code runs? | ✔ | each test asserts the value of its acceptance criterion (status, rule ID, limit) |

## 2. Findings and fixes

| ID | Question | Finding | Fix | Commit |
|---|---|---|---|---|
| R-01 | 12 | The choice "room → BR-04, equipment → BR-05 by role" was written twice: in the `Length` rule and again in `DeskService.extend_loan()` (CR-01). A later change of the limits could update one place only. | `RolePolicy.max_length(resource)` is the only place; both callers use it | `407db3a` |
| R-02 | 15 | `RolePolicy` raised `NotImplementedError` in its methods but could still be created, so a mistake would show only at run time. | `RolePolicy` is an `ABC` with `@abstractmethod`; UT-22 checks it | `407db3a` |
| R-03 | 13 | `ReservationLifecycle.INITIAL` was never used: the first status comes from the role policy (FR-17). | Removed | `407db3a` |
| R-04 | 20 | The coverage report showed untested lines: wrong user data, wrong resource data, unknown reservation numbers in the desk commands, a command without a session. | Tests IT-66, IT-67, IT-68; coverage of `services.py` from 95 % to 99 % | `3c315ae` |
| R-05 | 5 | Four SQL statements are built with f-strings. Checked: only fixed lists of placeholders, savepoint names and column names are inserted, never user input. One of them took the column name as a parameter. | `AuditRepository._history()` accepts only `reservation_id` or `resource_id` | `407db3a` |
| R-06 | 18 | `main()` did not close the database after `--seed-demo` or after an exception (defect D-10). | `try / finally` | `cdfb70f` |

## 3. Commands used

```bash
ruff check src tests                                   # question 16
pytest --cov --cov-report=term-missing                 # questions 1, 20 (untested lines)
grep -n "\.status = " src/errs/*.py                    # question 3
grep -n "^from errs" src/errs/*.py                     # question 9
grep -n 'f"SELECT\|f"ALTER\|f"PRAGMA' src/errs/*.py    # question 5
```

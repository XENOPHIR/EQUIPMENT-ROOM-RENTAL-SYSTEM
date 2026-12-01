# CHANGE REQUEST CR-01 – EXTEND A LOAN
## EQUIPMENT-ROOM-RENTAL-SYSTEM (ERRS)

| Field | Value |
|---|---|
| ID | CR-01 |
| Title | Extend a loan at the desk |
| Raised | 01.12.2026, after the first working version (all Must requirements implemented) |
| Raised by | Lab Manager (stakeholder role; in this course project the author plays it) |
| Priority | Should |
| Decision | Accepted, implemented in requirements v1.2 / design v1.2 / code on branch `cr-01-extend-loan` |

## 1. Request

"A student who still needs a camera at the end of the loan must bring it back and book again. The new
request is often refused – the start must be 60 minutes ahead (BR-01) and a camera needs approval again
(FR-17) – so the student waits without the item although nobody else booked it. Please let me extend the
loan at the desk when the item is free afterwards."

## 2. What exactly changes (decisions taken with the requester)

| Question | Decision | Why |
|---|---|---|
| Who extends? | The Lab Manager at the desk | the item is in the borrower's hands; same desk process as FR-25 and FR-28 |
| Which reservations? | Only CHECKED_OUT | an OVERDUE item is already late: it must come back first, otherwise BR-08 loses its meaning |
| New end | later than the current end; whole length within BR-04 (room) or BR-05 (equipment, by role) | the length limits stay the same for every loan |
| Conflicts | the new part must not overlap another active reservation of the resource (FR-10) | the next borrower keeps his slot |
| How often | once per reservation (new BR-11) | no endless loans; FR-44 "custody without end date" stays Won't |
| Record | an audit entry with the old and the new end | the audit log has to explain every later "late" decision |

## 3. New and changed requirements (specification v1.2)

| ID | Change | Text |
|---|---|---|
| FR-45 | new, S | The Lab Manager shall be able to extend a CHECKED_OUT reservation once to a later end time, if the new length respects BR-04 / BR-05 for the borrower's role and the added interval does not overlap another PENDING, APPROVED, CHECKED_OUT or OVERDUE reservation of the same resource. |
| BR-11 | new | Maximum number of extensions per reservation: 1 (Student and Staff). |
| FR-32 | changed | "... old status and new status, and every extension of a loan with the old and the new end time." |
| AC-45.1 – AC-45.4 | new | acceptance criteria, see the specification, Section 5.5 |

## 4. Impact analysis

| Artifact | Impact | Size |
|---|---|---|
| Requirements specification | FR-45, BR-11, FR-32 wording, AC-45.1 – AC-45.4, summary counts, version 1.2 | small |
| Use cases | new UC-11 "Extend a loan" (brief), use case diagram, UC-11 includes UC-09 | small |
| Domain model | Reservation gets "extended at"; AuditEntry gets "note" | small |
| State machine | new internal transition of CHECKED_OUT: `extend(new end)` {FR-45}, T13; no new status | small |
| ERD (logical) | new columns `reservations.extended_at`, `audit_log.note` | small |
| Existing database files | they lack the two columns → `Database.init_schema()` adds missing columns at start (migration) | medium (risk) |
| Design classes | `DeskService.extend_loan()`, `DeskService` needs `UserRepository`; `Reservation.extended_at`; `AuditEntry.note` | medium |
| Sequence diagrams | new UC-11 diagram with its error paths | small |
| Code | `domain`, `schema.sql`, `db` (migration), `repositories`, `services`, `cli` (menu item) | medium |
| Tests | new tests for AC-45.1 – AC-45.4 and for the migration; all earlier tests run again (regression) | medium |
| Traceability matrix | rows for FR-45 and BR-11, changed FR-32 | small |
| Not affected | rules for new requests (FR-10 – FR-18), the nine statuses, UC-01 – UC-10 flows, NFRs | – |

**Risks.**
1. *Old database files* (created with v1.0/v1.1) would crash on the new columns → automatic migration
   on start, covered by a test that opens a v1.1 schema file.
2. *"Late" now depends on the extended end.* A loan extended to 14:00 and returned at 13:30 is not late.
   This is intended and written into FR-28 through FR-45 ("the end time" is the current end).
3. *Overlap check on the added part only.* The extension checks `[old end, new end)`; the loan itself
   cannot overlap its own extension, so no special case is needed.

**Estimate.** About 3 hours (documents 1 h, code 1 h, tests 1 h). The actual effort is noted in
Section 6 after the implementation.

## 5. Updated artifacts (checklist)

- [x] Requirements specification v1.2
- [x] Use cases v0.4 and use case diagram
- [x] Design models v1.2: domain model, state machine, logical ERD, design classes, sequence UC-11
- [x] Code and database migration
- [x] Tests (new + full regression run)
- [x] Traceability matrix

## 6. Result

| Item | Result |
|---|---|
| Commits | 5 on branch `cr-01-extend-loan`: request + impact analysis → requirements v1.2 + UC-11 → models v1.2 → code + tests → this result |
| Code | 6 source files, +90 / −19 lines (`domain`, `schema.sql`, `db`, `repositories`, `services`, `cli`) |
| Tests | 7 new test functions (IT-60 – IT-65, ST-13) with 12 cases, plus "extend loan" in the role test IT-56 |
| Regression | the full run found one regression: the new menu item had moved the numbers of four Lab Manager commands (ST-05 and ST-09 failed) → new items only at the end, defect log |
| Estimate vs actual | estimated 3 h; done the same day. Updating seven documents and diagrams took longer than the code itself |
| Lesson | the impact analysis listed "cli: menu item" as small; it missed that menu numbers are an interface that users and the system tests rely on |

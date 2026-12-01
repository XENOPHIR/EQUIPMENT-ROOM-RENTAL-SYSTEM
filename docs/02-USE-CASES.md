# USE CASES
## EQUIPMENT-ROOM-RENTAL-SYSTEM (ERRS)

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 29.11.2026 | Murad Babayev | Use case list and full descriptions |
| 0.2 | 30.11.2026 | Murad Babayev | Use case diagram; log in shown as a precondition instead of «include» |
| 0.3 | 30.11.2026 | Murad Babayev | UC-06: alternative flow 2e "item still on loan" (FR-25 v1.1) |
| 0.4 | 01.12.2026 | Murad Babayev | UC-11 "Extend a loan" (change request CR-01) |

Requirement IDs (FR, BR) refer to [`01-REQUIREMENTS-SPECIFICATION.md`](01-REQUIREMENTS-SPECIFICATION.md).
Source of the diagram: [`diagrams/01-use-case.puml`](diagrams/01-use-case.puml).

![Use case diagram](diagrams/01-use-case.png)

The diagram shows the eleven use cases and who starts them. Student and Staff are generalised into the
abstract actor Borrower because they have the same use cases and differ only in their limits; this is
why the design uses one role policy (Strategy) instead of separate code for each role.

---

## 1. ACTORS

| Actor | Description |
|---|---|
| Student | Registered student; borrows equipment and books rooms within the student limits |
| Staff | Teacher or researcher; same goals as a Student, higher limits, no approval needed (A-04) |
| Borrower | Abstract actor: Student or Staff (generalisation in the diagram) |
| Lab Manager | Administers resources and users, approves requests, checks items out and in |
| Time | Secondary actor: the passing of time triggers automatic status changes (UC-09) |

## 2. USE CASE LIST

| ID | Name | Primary actor | Requirements | Level of detail |
|---|---|---|---|---|
| UC-01 | Log in | Student, Staff, Lab Manager | FR-01 – FR-03 | brief |
| UC-02 | Browse resources and schedule | Student, Staff, Lab Manager | FR-07, FR-08 | brief |
| UC-03 | Request a reservation | Borrower | FR-09 – FR-18, FR-21 | **full** |
| UC-04 | View and cancel own reservations | Borrower | FR-19, FR-20 | **full** |
| UC-05 | Review a pending reservation | Lab Manager | FR-22, FR-23 | **full** |
| UC-06 | Check out a resource | Lab Manager | FR-25 | **full** |
| UC-07 | Record a return | Lab Manager | FR-21, FR-28, FR-29 | **full** |
| UC-08 | Manage resources and users | Lab Manager | FR-04 – FR-06, FR-30 | brief |
| UC-09 | Apply time-based status changes | Time | FR-24, FR-26, FR-27, FR-31 | **full** |
| UC-10 | View audit history | Lab Manager | FR-32, FR-33 | brief |
| UC-11 | Extend a loan (CR-01) | Lab Manager | FR-45, BR-11, FR-32 | brief |

Logging in (UC-01) is a precondition of every other use case started by a person, so it is written in
their preconditions and not drawn as «include» (this keeps the diagram readable). UC-09 runs before
every command (FR-31), so it is included («include») by UC-02 – UC-08, UC-10 and UC-11.

---

## 3. FULL DESCRIPTIONS

### UC-03 REQUEST A RESERVATION

| | |
|---|---|
| **Primary actor** | Borrower (Student or Staff) |
| **Goal** | Reserve one resource for a time interval |
| **Trigger** | The borrower selects "New reservation" |
| **Preconditions** | 1. The borrower is logged in (UC-01). 2. Time-based changes are applied (UC-09). |

**Main flow**
1. The system shows the list of AVAILABLE resources the borrower's role may book.
2. The borrower chooses a resource.
3. The borrower enters the date, start time and end time.
4. The system checks the rules in this order: resource AVAILABLE (FR-16), minimum role (FR-15),
   booking block (FR-21), lead time (BR-01), horizon (BR-02), length (BR-03 – BR-05),
   active reservation limit (BR-06), overlap (FR-10).
5. All checks pass. The system shows a summary (resource, interval, resulting status) and asks for confirmation.
6. The borrower confirms.
7. The system stores the reservation with status PENDING or APPROVED according to FR-17, writes an audit
   entry (FR-32) and shows the reservation ID and status.

**Alternative flows**
- **4a. One or more rules are broken.** The system lists every broken rule with its ID and limit (FR-18),
  stores nothing and returns to step 3. The borrower may change the interval or cancel.
- **5a. The resource requires approval and the borrower is a Student.** The summary says that the request
  will wait for the Lab Manager's decision (status PENDING).
- **6a. The borrower does not confirm.** Nothing is stored; the use case ends.

**Postconditions**
- Success: one new reservation exists, status PENDING or APPROVED, one audit entry is written.
- Failure: no data has changed (NFR-08).

---

### UC-04 VIEW AND CANCEL OWN RESERVATIONS

| | |
|---|---|
| **Primary actor** | Borrower |
| **Goal** | See own reservations and cancel one that is no longer needed |
| **Trigger** | The borrower selects "My reservations" |
| **Preconditions** | The borrower is logged in; UC-09 has run. |

**Main flow**
1. The system lists the borrower's reservations, newest first, with resource, interval and status;
   rejected ones show the reason (FR-20).
2. The borrower selects a PENDING or APPROVED reservation that has not started and chooses "Cancel".
3. The system asks for confirmation.
4. The borrower confirms.
5. The system sets the status to CANCELLED, writes an audit entry and shows the updated list.

**Alternative flows**
- **2a. The reservation has already started, is CHECKED_OUT, or is in a final status.** The system refuses
  the cancellation with the reason (FR-19) and stays on the list.
- **2b. The borrower only wanted to look.** The borrower leaves the list; nothing changes.
- **4a. The borrower does not confirm.** Nothing changes.

**Postconditions**
- Success: the reservation is CANCELLED; its interval is free for others (FR-10).
- Failure: no data has changed.

---

### UC-05 REVIEW A PENDING RESERVATION

| | |
|---|---|
| **Primary actor** | Lab Manager |
| **Goal** | Approve or reject a student request for a resource that requires approval |
| **Trigger** | The Lab Manager selects "Pending requests" |
| **Preconditions** | The Lab Manager is logged in; UC-09 has run (expired requests are already EXPIRED). |

**Main flow**
1. The system lists PENDING reservations ordered by start time (FR-22).
2. The Lab Manager selects one reservation.
3. The system shows the details: requester, resource, interval.
4. The Lab Manager chooses "Approve".
5. The system sets the status to APPROVED, writes an audit entry and returns to the list.

**Alternative flows**
- **1a. There are no pending requests.** The system says so; the use case ends.
- **4a. The Lab Manager chooses "Reject".**
  1. The system asks for a reason.
  2. The Lab Manager enters a reason.
  3. If the reason is shorter than 5 characters, the system asks again (FR-23).
  4. The system sets the status to REJECTED, stores the reason and writes an audit entry.
- **5a. The reservation is no longer PENDING** (for example it expired a moment ago). The system refuses the
  decision and refreshes the list (AC-23.2).

**Postconditions**
- Success: the reservation is APPROVED or REJECTED (with reason); one audit entry is written.
- Failure: no data has changed.

---

### UC-06 CHECK OUT A RESOURCE

| | |
|---|---|
| **Primary actor** | Lab Manager |
| **Secondary actor** | Borrower (present at the desk) |
| **Goal** | Hand the item or room key to the borrower and record it |
| **Trigger** | The borrower comes to the desk |
| **Preconditions** | The Lab Manager is logged in; UC-09 has run. |

**Main flow**
1. The Lab Manager selects "Check out" and enters the reservation ID (or picks it from today's list).
2. The system checks that the reservation is APPROVED, that now is between start − BR-10 and start + BR-07,
   that the resource is AVAILABLE and that the item is not still on loan under another reservation (FR-25).
3. The system shows borrower, resource and end time.
4. The Lab Manager confirms the handover.
5. The system sets the status to CHECKED_OUT, stores the check-out time, writes an audit entry and shows the
   due time.

**Alternative flows**
- **2a. Too early** (before start − 15 min). The system refuses with BR-10 and shows the earliest check-out time.
- **2b. Too late.** The reservation is already NO_SHOW (UC-09); the system refuses and shows the status.
- **2c. Reservation is not APPROVED** (PENDING, CANCELLED, …). The system refuses and shows the status.
- **2d. Resource is not AVAILABLE** (in MAINTENANCE). The system refuses (AC-25.2).
- **2e. Item still on loan.** Another reservation of the same resource is CHECKED_OUT or OVERDUE (the previous
  borrower is late). The system refuses with "item still on loan (FR-25)" (AC-25.3, OI-05).
- **4a. The Lab Manager does not confirm.** Nothing changes.

**Postconditions**
- Success: the reservation is CHECKED_OUT with a check-out time; one audit entry is written.
- Failure: no data has changed.

---

### UC-07 RECORD A RETURN

| | |
|---|---|
| **Primary actor** | Lab Manager |
| **Secondary actor** | Borrower |
| **Goal** | Take the item back, record its condition and close the reservation |
| **Trigger** | The borrower brings the item (or room key) back |
| **Preconditions** | The Lab Manager is logged in; UC-09 has run. |

**Main flow**
1. The Lab Manager selects "Return" and enters the reservation ID.
2. The system checks that the reservation is CHECKED_OUT or OVERDUE (FR-28).
3. The system asks for the condition: OK or DAMAGED.
4. The Lab Manager chooses OK.
5. The system sets the status to RETURNED, stores the return time, marks the return as late when now is
   after the end time, writes an audit entry and shows a summary.

**Alternative flows**
- **2a. The reservation is not CHECKED_OUT or OVERDUE.** The system refuses (AC-28.2).
- **4a. The Lab Manager chooses DAMAGED.**
  1. The system asks for a description; an empty description is refused (FR-29).
  2. The system stores a damage report, sets the resource to MAINTENANCE and continues with step 5.
  3. The system cancels the future PENDING / APPROVED reservations of this resource (FR-30, see UC-08).
- **5a. The return is late and the borrower is a Student.** The system also records a booking block until
  return time + BR-08 (FR-21) and shows its end date.

**Postconditions**
- Success: the reservation is RETURNED (late or on time); a damage report and a block exist when they apply;
  all changes have audit entries.
- Failure: no data has changed.

---

### UC-09 APPLY TIME-BASED STATUS CHANGES

| | |
|---|---|
| **Primary actor** | Time |
| **Goal** | Keep statuses correct without manual work |
| **Trigger** | Any command is started (FR-31) |
| **Preconditions** | The database is reachable. |

**Main flow**
1. The system reads the current time.
2. Every PENDING reservation with start ≤ now becomes EXPIRED (FR-24).
3. Every APPROVED reservation with start + BR-07 < now becomes NO_SHOW (FR-26).
4. Every CHECKED_OUT reservation with end < now becomes OVERDUE (FR-27).
5. For every change the system writes an audit entry with the actor SYSTEM (FR-32).
6. The started command continues.

**Alternative flows**
- **2a – 4a. Nothing matches.** No change; the command continues.
- **5a. The database write fails.** All changes of this run are rolled back (NFR-08); the command is aborted
  with an error message.

**Postconditions**
- No PENDING reservation has a start in the past, no APPROVED reservation is past its grace period,
  and every late check-out is OVERDUE.

---

## 4. BRIEF DESCRIPTIONS

**UC-01 Log in.** The user enters user ID and PIN. The system checks the PIN hash, starts a session with the
user's role and shows the menu of that role (FR-01, FR-03). After 3 failures in a row the ID is locked for
5 minutes (FR-02). Alternative: wrong ID or PIN → "invalid user ID or PIN".

**UC-02 Browse resources and schedule.** The user filters resources by type, category and status (FR-07),
chooses one and a date, and sees its busy intervals; Students and Staff see "Busy" without names (FR-08).

**UC-08 Manage resources and users.** The Lab Manager registers users (FR-04), adds resources (FR-05) and
changes a resource status (FR-06). When a resource goes to MAINTENANCE or RETIRED, its future PENDING and
APPROVED reservations are cancelled with the reason "resource unavailable" (FR-30). Alternatives: duplicate
user ID, invalid PIN format, change from RETIRED → refused.

**UC-10 View audit history.** The Lab Manager enters a reservation ID or resource ID and sees all its status
changes in time order with actor, old and new status (FR-33).

**UC-11 Extend a loan (CR-01).** The borrower is at the desk with a CHECKED_OUT item. The Lab Manager enters
the reservation number and the new end. The system checks that the loan was not extended before (BR-11),
that the new end is later, that the whole length stays within BR-04 / BR-05 for the borrower's role and that
the added interval is free (FR-10); then it changes the end and records an audit entry with the old and the
new end (FR-45, FR-32). Alternatives: OVERDUE or APPROVED reservation, second extension, too long, next
reservation in the way → refused with the rule ID; nothing changes.

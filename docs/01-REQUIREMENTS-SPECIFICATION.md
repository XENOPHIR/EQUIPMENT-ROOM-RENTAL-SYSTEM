# REQUIREMENTS SPECIFICATION
## EQUIPMENT-ROOM-RENTAL-SYSTEM (ERRS)

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 29.11.2026 | Murad Babayev | Introduction, scope, stakeholders, existing systems |
| 0.2 | 29.11.2026 | Murad Babayev | Business rules, roles, functional requirements |
| 0.3 | 29.11.2026 | Murad Babayev | Acceptance criteria, exact time boundaries in FR-24, FR-26, FR-27 |
| 0.4 | 29.11.2026 | Murad Babayev | Non-functional requirements |
| 1.0 | 29.11.2026 | Murad Babayev | Assumptions, constraints, open issues; first complete version |
| 1.1 | 30.11.2026 | Murad Babayev | FR-25 + AC-25.3: check-out also needs the item back from the previous loan; OI-05 (gap found while modelling the check-out transition) |
| 1.2 | 01.12.2026 | Murad Babayev | Change request CR-01 "extend a loan": FR-45, BR-11, FR-32 extended, AC-45.1 – AC-45.4; NFR-03 is verified in the system test of UC-03 (was UC-02, defect D-12) |

---

## 1. INTRODUCTION

### 1.1 Purpose
This document defines what the Equipment and Room Rental System (ERRS) must do and how well it must do it.
It is the reference for the design models, the implementation, the tests and the traceability matrix
of this project.

### 1.2 Current situation
A university department owns shared equipment (laptops, cameras, measuring devices, projectors)
and a few rooms (a computer lab, a seminar room, a recording room). Today the lab manager keeps loans
in a paper logbook and a shared spreadsheet. This causes four recurring problems:

1. **Double bookings** — two people are promised the same camera or room for the same hour.
2. **No clear custody** — nobody can say quickly who holds an item right now.
3. **Late returns are not followed up** — the next borrower finds out at the desk.
4. **Damage is found late** — a broken item goes out again because nobody recorded the damage.

### 1.3 Product overview
ERRS keeps one catalogue of resources and one calendar of reservations. Students and staff request
a resource for a time interval; the system checks the booking rules immediately. Some resources need
the lab manager's approval. At the desk the lab manager checks the item out and later records its
return and condition. Every status change is logged.

The first release is a command-line application with a local SQLite database, used on the lab desk
computer (see assumption A-01).

### 1.4 Definitions

| Term | Meaning |
|---|---|
| Resource | Anything that can be reserved: an **equipment item** (one physical device) or a **room** |
| Reservation | A request by one user for one resource for the interval `[start, end)` |
| Active reservation | A reservation in status PENDING, APPROVED, CHECKED_OUT or OVERDUE |
| Check-out | The moment the lab manager hands the item (or the room key) to the user |
| Return | The moment the lab manager takes the item back and records its condition |
| Overdue | Checked out and not returned after the reservation end |
| No-show | Approved but not collected in time (see BR-07) |
| Lead time | Minimum time between "now" and the reservation start |
| Booking horizon | Maximum time between "now" and the reservation start |
| Lab Manager | Staff member responsible for the equipment and rooms; administrator of ERRS |

### 1.5 References
- Course brief "Individual Project: Engineering a Small Software System", 2026.
- LibreBooking documentation — https://librebooking.readthedocs.io
- Cheqroom user guides of UC Berkeley and Syracuse University (see Appendix A).

---

## 2. SCOPE

### 2.1 Core (implemented in this release)
- User login and role-based access (Student, Staff, Lab Manager).
- Resource catalogue: equipment items and rooms, their status and booking restrictions.
- Reservations with automatic rule checks (overlap, lead time, horizon, duration, limits, access).
- Approval workflow for resources that require it.
- Check-out, return, overdue and no-show handling, damage reports.
- Audit log of all status changes.

### 2.2 Extensions (specified, not implemented)
- Waiting list for a fully booked slot.
- Reminders before the reservation end.
- Kits (several items booked together).
- Recurring weekly room reservations.
- Monthly usage report.

### 2.3 Out of scope
Payments and fines in money, web or mobile interface, e-mail or SMS notifications, barcode / RFID
scanning, synchronisation with external calendars, single sign-on with the university account.

---

## 3. STAKEHOLDERS

| Stakeholder | Role in the system | Main interests and concerns |
|---|---|---|
| Student | Borrows equipment, books rooms | Fast booking, clear reasons when a request is refused, privacy of own data |
| Staff (teacher, researcher) | Borrows equipment, books rooms for classes and research | Priority for teaching needs, longer loans, no approval delay |
| Lab Manager | Administers the catalogue, approves, checks out, records returns | One place to see who holds what, fewer conflicts at the desk, evidence of damage |
| Head of Department | Sponsor, owner of the equipment budget | Fair access, protection of expensive items, usage figures |
| University IT | Installs and backs up the system | Simple installation, no extra servers, data security |
| Data protection officer | Oversight of personal data | Only necessary personal data stored, access limited by role |

---

## 4. FUNCTIONAL REQUIREMENTS

Requirements are written as "shall" statements. Each has a unique ID, a MoSCoW priority
(**M**ust, **S**hould, **C**ould, **W**on't) and a source:
**T** – topic description of the course brief, **P1–P4** – problems from Section 1.2,
**LB** – LibreBooking, **CQ** – Cheqroom, **ST** – stakeholder interest, **A** – assumption.

### 4.1 Business rules
All numeric limits are kept in one place. The functional requirements refer to these IDs.

| ID | Rule | Student | Staff |
|---|---|---|---|
| BR-01 | Minimum lead time between now and the reservation start | 60 min | 60 min |
| BR-02 | Booking horizon (latest possible start, counted from now) | 14 days | 30 days |
| BR-03 | Minimum reservation length (any resource) | 30 min | 30 min |
| BR-04 | Maximum reservation length for a ROOM | 4 h | 4 h |
| BR-05 | Maximum reservation length for EQUIPMENT | 72 h | 168 h |
| BR-06 | Maximum number of active reservations per user | 2 | 5 |
| BR-07 | Grace period after start for the check-out; afterwards the reservation is a no-show | 30 min | 30 min |
| BR-08 | Booking block after a late return | 7 days | — |
| BR-09 | Failed logins before a temporary lock / lock length | 3 / 5 min | 3 / 5 min |
| BR-10 | Earliest check-out before the reservation start | 15 min | 15 min |
| BR-11 | Maximum number of extensions of one loan (CR-01) | 1 | 1 |

Interval rule: a reservation covers `[start, end)`. Two reservations overlap when
`new.start < old.end` and `new.end > old.start`; reservations that only touch (one ends exactly when
the other starts) do not overlap.

### 4.2 Roles and permissions

| Function | Student | Staff | Lab Manager |
|---|:---:|:---:|:---:|
| Log in, list resources, view a resource schedule | ✔ | ✔ | ✔ |
| Create, cancel and list own reservations | ✔ | ✔ | — |
| Register users, add resources, change resource status | — | — | ✔ |
| Approve / reject, check out, record return | — | — | ✔ |
| View audit log | — | — | ✔ |

### 4.3 Accounts and access

| ID | Requirement | Pr. | Source |
|---|---|:---:|---|
| FR-01 | The system shall require a user ID and a 4–6 digit PIN before any other command and shall start a session for the matching user and role. | M | T, ST |
| FR-02 | The system shall lock a user ID for the period defined in BR-09 after the number of consecutive failed logins defined in BR-09. | S | ST |
| FR-03 | The system shall allow each function only to the roles marked in Section 4.2 and shall refuse it for all other roles with the message "not allowed for role X". | M | T |
| FR-04 | The Lab Manager shall be able to register a user with a unique user ID, full name, role (Student, Staff, Lab Manager) and initial PIN. | M | A-08 |

### 4.4 Resource catalogue

| ID | Requirement | Pr. | Source |
|---|---|:---:|---|
| FR-05 | The system shall store for every resource: unique ID, name, type (EQUIPMENT or ROOM), category, location, "requires approval" flag, minimum role (Student or Staff) and status (AVAILABLE, MAINTENANCE or RETIRED). | M | T, LB, CQ |
| FR-06 | The Lab Manager shall be able to add a resource and change its status between AVAILABLE and MAINTENANCE, or to RETIRED. RETIRED is final. | M | LB, CQ |
| FR-07 | Every logged-in user shall be able to list resources, filtered by type, category and status. | M | T |
| FR-08 | Every logged-in user shall be able to see the busy intervals of one resource for a chosen date. Students and Staff see other users' intervals only as "Busy", without names; the Lab Manager sees the names. | M | T, ST |

### 4.5 Reservations

| ID | Requirement | Pr. | Source |
|---|---|:---:|---|
| FR-09 | A Student or Staff member shall be able to request a reservation of one resource for an interval `[start, end)`. | M | T |
| FR-10 | The system shall refuse a reservation that overlaps (Section 4.1) a PENDING, APPROVED, CHECKED_OUT or OVERDUE reservation of the same resource. | M | T, P1 |
| FR-11 | The system shall refuse a reservation whose start is earlier than now + BR-01. | M | LB, CQ |
| FR-12 | The system shall refuse a reservation whose start is later than now + BR-02 for the requester's role. | M | LB, T |
| FR-13 | The system shall refuse a reservation shorter than BR-03, or longer than BR-04 (ROOM) or BR-05 (EQUIPMENT, by role). | M | LB |
| FR-14 | The system shall refuse a reservation when the requester already has the number of active reservations defined in BR-06. | M | LB, ST |
| FR-15 | The system shall refuse a reservation by a Student for a resource whose minimum role is Staff. | M | T, LB, CQ |
| FR-16 | The system shall refuse a reservation for a resource that is not AVAILABLE. | M | CQ |
| FR-17 | The system shall give a new reservation the status PENDING when the resource requires approval and the requester is a Student, and the status APPROVED in all other cases. | M | T, LB, A-04 |
| FR-18 | When a reservation is refused, the system shall show the ID of every violated rule (FR or BR) and the limit that applies. | M | ST |
| FR-19 | A user shall be able to cancel his or her own PENDING or APPROVED reservation before its start; the status becomes CANCELLED. | M | T |
| FR-20 | A user shall be able to list his or her own reservations with status and, for rejected ones, the reason. | S | ST |
| FR-21 | The system shall refuse new reservations from a Student for the period BR-08 after that Student returned an item late. | S | T, P3 |

### 4.6 Approval

| ID | Requirement | Pr. | Source |
|---|---|:---:|---|
| FR-22 | The Lab Manager shall be able to list all PENDING reservations ordered by start time. | M | T |
| FR-23 | The Lab Manager shall be able to approve a PENDING reservation (status APPROVED) or reject it (status REJECTED). A rejection requires a reason of at least 5 characters. | M | T, LB |
| FR-24 | The system shall change a PENDING reservation to EXPIRED when the current time reaches its start time without a decision. | M | A-05 |

### 4.7 Check-out and return

| ID | Requirement | Pr. | Source |
|---|---|:---:|---|
| FR-25 | The Lab Manager shall be able to check out an APPROVED reservation only from start − BR-10 until start + BR-07, only if the resource is AVAILABLE, and only if no other reservation of the same resource is CHECKED_OUT or OVERDUE (the item is back from the previous loan); the status becomes CHECKED_OUT. | M | CQ, P2 |
| FR-26 | The system shall change an APPROVED reservation to NO_SHOW when the current time is later than start + BR-07 and the item was not checked out; the interval becomes free again. | M | LB |
| FR-27 | The system shall change a CHECKED_OUT reservation to OVERDUE when the current time is later than its end time. | M | CQ, P3 |
| FR-28 | The Lab Manager shall be able to record the return of a CHECKED_OUT or OVERDUE reservation with the condition OK or DAMAGED; the status becomes RETURNED and the return is marked late when it happens after the end time. | M | T, CQ, P3 |
| FR-29 | When the condition is DAMAGED, the system shall require a damage description, store a damage report and set the resource status to MAINTENANCE. | M | T, CQ, P4 |
| FR-30 | When a resource becomes MAINTENANCE or RETIRED, the system shall cancel all its PENDING and APPROVED reservations that have not started, with the reason "resource unavailable". | M | CQ, P4 |
| FR-31 | The system shall apply the time-based changes FR-24, FR-26 and FR-27 before it executes any command or shows any data. | M | A-01 |
| FR-45 | The Lab Manager shall be able to extend a CHECKED_OUT reservation once (BR-11) to a later end time, if the new length respects BR-04 / BR-05 for the borrower's role and the added interval does not overlap another PENDING, APPROVED, CHECKED_OUT or OVERDUE reservation of the same resource. | S | CR-01 |

### 4.8 Audit

| ID | Requirement | Pr. | Source |
|---|---|:---:|---|
| FR-32 | The system shall record every status change of a reservation or a resource with time, acting user (or SYSTEM), old status and new status, and every extension of a loan with the old and the new end time. | M | ST, P2, CR-01 |
| FR-33 | The Lab Manager shall be able to view the audit history of one reservation or one resource. | S | ST |

### 4.9 Extensions (specified, not implemented)

| ID | Requirement | Pr. | Source |
|---|---|:---:|---|
| FR-34 | A user shall be able to join a waiting list for a busy interval and get the reservation when it becomes free. | C | LB |
| FR-35 | At login, the system shall remind a user of reservations that end within the next hour. | C | CQ |
| FR-36 | The Lab Manager shall be able to define kits; reserving a kit reserves all its items. | C | CQ |
| FR-37 | Staff shall be able to create a weekly recurring room reservation for up to one semester. | C | ST |
| FR-38 | The Lab Manager shall be able to produce a monthly usage report per resource. | C | ST |
| FR-39 | The Lab Manager shall be able to define blackout periods (e.g. holidays) in which no reservation may start. | C | LB |
| FR-40 | Web or mobile interface. | W | — |
| FR-41 | E-mail or SMS notifications. | W | — |
| FR-42 | Barcode or RFID scanning at the desk. | W | — |
| FR-43 | Monetary fines and payments. | W | — |
| FR-44 | Long-term custody of an item without an end date. | W | CQ |

Summary: 29 Must, 5 Should, 6 Could, 5 Won't (FR-45 added by CR-01 after FR-44, so the numbers stay unique).

---

## 5. ACCEPTANCE CRITERIA

Every Must and Should requirement has acceptance criteria. Times are examples on one day unless a date
is given; "now" is the time when the command runs. Interval limits are inclusive where the text says
"exactly".

### 5.1 Accounts and access
- **FR-01**
  - AC-01.1 Given user S1 with PIN 1234, when S1 logs in with 1234, a session starts and the role STUDENT is shown.
  - AC-01.2 When S1 logs in with 9999, the message is "invalid user ID or PIN" (it does not say which part is wrong) and no session starts.
- **FR-02**
  - AC-02.1 After 2 failed attempts, the 3rd failure locks S1; the correct PIN within the next 5 minutes is refused with "locked until HH:MM".
  - AC-02.2 After exactly 5 minutes the correct PIN is accepted and the failure counter is reset.
- **FR-03**
  - AC-03.1 A Student who runs "approve" gets "not allowed for role STUDENT" and no data changes.
  - AC-03.2 Every function of Section 4.2 is accepted for each role marked ✔ and refused for each role marked —.
- **FR-04**
  - AC-04.1 Registering the user ID S100 a second time is refused with "user ID already exists".
  - AC-04.2 A PIN with 3 or 7 digits, or with letters, is refused; a new user can log in with a valid initial PIN.

### 5.2 Resource catalogue
- **FR-05** — AC-05.1 A resource without a name, or with a type other than EQUIPMENT / ROOM, is refused.
- **FR-06**
  - AC-06.1 AVAILABLE → MAINTENANCE → AVAILABLE is allowed; any change from RETIRED is refused.
  - AC-06.2 Every status change creates one audit entry (FR-32).
- **FR-07** — AC-07.1 The filter type = ROOM returns only rooms; status = AVAILABLE returns no MAINTENANCE or RETIRED resource.
- **FR-08**
  - AC-08.1 Given S1 holds camera C1 from 10:00 to 12:00, Student S2 sees "10:00–12:00 Busy" for C1 without S1's ID; the Lab Manager sees S1.
  - AC-08.2 CANCELLED, REJECTED, EXPIRED, NO_SHOW and RETURNED reservations are not shown as busy.

### 5.3 Reservations
- **FR-09** — AC-09.1 A valid request creates exactly one reservation with a new ID and the requester as owner.
- **FR-10**
  - AC-10.1 With an APPROVED reservation 10:00–12:00, a request 11:00–13:00 is refused (FR-10); 09:00–10:00 and 12:00–14:00 are accepted.
  - AC-10.2 A CANCELLED reservation 10:00–12:00 does not block a new request 10:00–12:00.
- **FR-11** — AC-11.1 Now 10:00: a start at 10:59 is refused (BR-01); a start at 11:00 is accepted.
- **FR-12** — AC-12.1 Now 01.12 10:00: a Student start at 15.12 10:00 is accepted, at 15.12 10:01 refused (BR-02); a Staff start at 31.12 10:00 is accepted, at 31.12 10:01 refused.
- **FR-13**
  - AC-13.1 ROOM: 29 min refused (BR-03); 30 min and exactly 4 h accepted; 4 h 1 min refused (BR-04).
  - AC-13.2 EQUIPMENT: Student 72 h accepted, 72 h 1 min refused (BR-05); Staff 168 h accepted, 168 h 1 min refused.
- **FR-14**
  - AC-14.1 A Student with 2 active reservations is refused a 3rd (BR-06); with 1 active and 1 CANCELLED the request is accepted.
  - AC-14.2 A Staff member with 5 active reservations is refused a 6th.
- **FR-15** — AC-15.1 For a resource with minimum role Staff, a Student request is refused (FR-15) and a Staff request is accepted.
- **FR-16** — AC-16.1 A request for a resource in MAINTENANCE or RETIRED is refused (FR-16).
- **FR-17** — AC-17.1 Decision table:

  | Resource requires approval | Requester | Initial status |
  |---|---|---|
  | yes | Student | PENDING |
  | yes | Staff | APPROVED |
  | no | Student | APPROVED |
  | no | Staff | APPROVED |

- **FR-18** — AC-18.1 A request that breaks BR-01 and BR-04 at the same time lists both IDs with their limits ("60 min", "4 h").
- **FR-19**
  - AC-19.1 The owner cancels an APPROVED reservation before its start → CANCELLED.
  - AC-19.2 Cancelling after the start, cancelling another user's reservation, or cancelling a CHECKED_OUT reservation is refused.
- **FR-20** — AC-20.1 The list contains only the user's own reservations, newest first; a REJECTED one shows its reason.
- **FR-21**
  - AC-21.1 Student S1 returned an item late at 01.12 10:00: a request at 08.12 09:59 is refused (BR-08), a request at 08.12 10:00 is accepted.
  - AC-21.2 A late return by a Staff member creates no block.

### 5.4 Approval
- **FR-22** — AC-22.1 PENDING reservations starting at 12:00, 09:00 and 10:00 are listed as 09:00, 10:00, 12:00; APPROVED ones are not listed.
- **FR-23**
  - AC-23.1 Approve → APPROVED. Reject with the reason "busy" (4 characters) is refused; reject with "lens is broken" → REJECTED with that reason.
  - AC-23.2 Approving or rejecting a reservation that is not PENDING is refused.
- **FR-24** — AC-24.1 A PENDING reservation starting at 10:00 is still PENDING at 09:59 and EXPIRED at 10:00; the audit entry shows the actor SYSTEM.

### 5.5 Check-out and return
- **FR-25**
  - AC-25.1 APPROVED reservation starting at 10:00: check-out at 09:44 is refused (BR-10); at 09:45 and at 10:30 it is accepted → CHECKED_OUT.
  - AC-25.2 Check-out is refused when the resource is not AVAILABLE.
  - AC-25.3 Reservation A (10:00–12:00) is OVERDUE at 12:10: check-out of reservation B (12:00–13:00) at 12:10 is refused with "item still on loan (FR-25)"; after A is returned at 12:15, B is checked out at 12:20.
- **FR-26** — AC-26.1 Reservation 10:00–14:00, not checked out: at 10:30 the status is APPROVED; at 10:31 it is NO_SHOW, and a new request for 11:45–12:45 is accepted.
- **FR-27** — AC-27.1 CHECKED_OUT, end 12:00: at 12:00 the status is CHECKED_OUT; at 12:01 it is OVERDUE.
- **FR-28**
  - AC-28.1 Return at 11:50 (end 12:00) → RETURNED, not late. Return at 12:20 of an OVERDUE reservation → RETURNED, late.
  - AC-28.2 Recording a return for an APPROVED (not checked out) reservation is refused.
- **FR-29**
  - AC-29.1 Condition DAMAGED without a description is refused.
  - AC-29.2 DAMAGED with "screen cracked" stores a damage report and sets the resource to MAINTENANCE.
- **FR-30** — AC-30.1 Resource set to MAINTENANCE at 09:00: its APPROVED reservation at 10:00 and PENDING reservation at 14:00 become CANCELLED with "resource unavailable"; its CHECKED_OUT reservation stays CHECKED_OUT.
- **FR-45** (CR-01)
  - AC-45.1 Student loan of LAP-01 01.12 11:00–12:00 is CHECKED_OUT: extend to 14:00 → end 14:00, still CHECKED_OUT; the audit entry shows "end 01.12 12:00 → 01.12 14:00".
  - AC-45.2 A second extension of the same loan is refused (BR-11); extending an APPROVED or an OVERDUE reservation is refused (FR-45).
  - AC-45.3 Another reservation of LAP-01 starts at 13:00: extending the loan to 13:30 is refused (FR-10); to 13:00 it is accepted (touching).
  - AC-45.4 Student equipment loan from 01.12 11:00: new end 04.12 11:00 (72 h) is accepted, 04.12 11:01 is refused (BR-05); a room loan from 11:00 to 15:01 is refused (BR-04).
- **FR-31** — AC-31.1 A PENDING reservation whose start passed while the program was closed is shown as EXPIRED in the first command after start-up, without any manual action.

### 5.6 Audit
- **FR-32** — AC-32.1 Every status change in FR-06, FR-17, FR-19, FR-23 – FR-30 creates exactly one audit entry with time, actor (user ID or SYSTEM), old and new status.
- **FR-33** — AC-33.1 The Lab Manager sees the history of a reservation in time order; a Student who asks for it is refused (FR-03).

---

## 6. NON-FUNCTIONAL REQUIREMENTS

| ID | Category | Requirement | How it is verified | Pr. |
|---|---|---|---|:---:|
| NFR-01 | Performance | Creating a reservation, including all rule checks, takes at most 200 ms on a database with 10 000 reservations on a standard laptop. | Timed automated test with 10 000 generated reservations | M |
| NFR-02 | Performance | The program starts and shows the login prompt within 2 s. | Timed manual run, recorded in the test report | S |
| NFR-03 | Usability | A reservation can be created with at most 5 inputs after login (resource, date, start, end, confirmation). | Count inputs in the system test of UC-03 | M |
| NFR-04 | Usability | 100 % of refusals state the violated rule ID and the limit (see FR-18). | Every rule test asserts the rule ID in the message | M |
| NFR-05 | Security | PINs are stored only as salted PBKDF2-HMAC-SHA256 hashes with at least 100 000 iterations; no PIN appears in plain text in the database, in logs or on screen. | Unit test of the hash function; inspection of the database file | M |
| NFR-06 | Security | 100 % of Lab Manager functions are refused for Student and Staff sessions. | One automated test per Lab Manager function and role | M |
| NFR-07 | Privacy | Students and Staff can never see another user's ID or name in schedules or lists. | Automated test of FR-08 and FR-20 output | M |
| NFR-08 | Reliability | Each command runs in one database transaction: a refused or failed command leaves all tables unchanged. | Integration tests compare the database before and after a refused command | M |
| NFR-09 | Maintainability | Automated tests cover at least 85 % of the statements in `src/`; the code passes the linter (`ruff`) with zero errors. | Coverage report and linter output in CI | M |
| NFR-10 | Portability | The system runs on Python 3.11–3.13 on Windows 10+, Ubuntu 22.04+ and macOS 13+, needs no server and is installed with one `pip install` command. | CI run on Ubuntu; manual run on Windows | S |
| NFR-11 | Auditability | Audit entries cannot be changed or deleted through the application (append-only). | No update or delete function exists for the audit table; code review checklist | M |

---

## 7. ASSUMPTIONS, CONSTRAINTS AND OPEN ISSUES

### 7.1 Assumptions

| ID | Assumption | Justification |
|---|---|---|
| A-01 | The first release runs on the lab desk computer with one local SQLite database; users log in at that computer. | The course allows a command-line application; one machine avoids network and concurrency problems in the first release. |
| A-02 | All times are local department time (one time zone). | All users and resources are on one campus. |
| A-03 | One reservation covers exactly one resource; several items need several reservations. | Keeps the rules simple; kits are an extension (FR-36). |
| A-04 | Staff reservations are approved automatically, even for resources that require approval. | The topic asks for "priority users"; staff book for teaching and are responsible for the equipment. |
| A-05 | A PENDING reservation blocks its interval (first come, first served); if nobody decides, it expires at its start. | Otherwise two users could wait for approval of the same slot. |
| A-06 | The Lab Manager does not reserve resources through the system. | The Lab Manager manages the stock; personal use would be booked under a Staff account. |
| A-07 | Repair costs and fines are handled outside the system. | Payments are out of scope (Section 2.3). |
| A-08 | Users are registered by the Lab Manager from the official course lists; there is no self-registration. | Prevents fake accounts; the university already holds these lists. |
| A-09 | Rooms are handed over with a key at the lab desk, so check-out and return apply to rooms as well. | Gives one process for both resource types. |

### 7.2 Constraints

| ID | Constraint |
|---|---|
| C-01 | Programming language Python 3.11 or newer; storage SQLite (standard library). |
| C-02 | Command-line interface; a polished graphical interface is not required by the course. |
| C-03 | Individual project with a fixed deadline of 02.12.2026. |
| C-04 | No external services (mail server, cloud database, authentication provider). |
| C-05 | Only data needed for lending is stored: user ID, full name, role, PIN hash. |

### 7.3 Open issues

| ID | Open issue | Current handling |
|---|---|---|
| OI-01 | May Staff override (bump) an existing Student reservation for teaching needs? | Not allowed; to be decided by the Head of Department. |
| OI-02 | How long should audit entries and personal data be kept? | Kept without limit; retention period to be agreed with the data protection officer. |
| OI-03 | Do rooms need a buffer time between bookings (cleaning, setup)? | Back-to-back bookings are allowed (Appendix A, finding 15). |
| OI-04 | Should a no-show count like a late return for the booking block (FR-21)? | No; only late returns create a block. |
| OI-05 | The next borrower cannot collect an item while the previous borrower is late (FR-25 v1.1). What happens to his reservation? | It can be checked out as soon as the item is back, until start + BR-07; after that it becomes NO_SHOW, which has no penalty (OI-04). |

---

## APPENDIX A. ANALYSIS OF EXISTING SYSTEMS

Two existing products were studied before writing the requirements: one general resource scheduler
and one equipment check-out system used by universities.

### A.1 Systems studied

| System | Type | How it was studied | Typical users |
|---|---|---|---|
| **LibreBooking** (fork of Booked Scheduler) | Open-source (GPL-3.0) web scheduler for rooms, equipment and other shared resources | Public demo instance and the administration guide (librebooking.readthedocs.io) | Universities, labs, companies that share rooms and devices |
| **Cheqroom** | Commercial cloud system for equipment reservations and check-outs | Help centre articles and student guides published by UC Berkeley, Syracuse University and Temple University (no public demo) | University media and equipment centres, production teams |

### A.2 Findings and decisions

| # | Observation | Seen in | Decision for ERRS | Trace |
|---|---|---|---|---|
| 1 | A resource can be marked "requires approval"; all its bookings stay pending until approved | LibreBooking | **Adopted** per resource, but only Student bookings wait for approval; Staff bookings are approved at once | FR-17, A-04 |
| 2 | Minimum notice (lead time) and maximum notice (how far ahead) per resource | LibreBooking | **Adopted** as global rules: 60 minutes lead time; 14 / 30 days horizon by role | FR-11, FR-12, BR-01, BR-02 |
| 3 | A booking made from the app must wait a processing time before the equipment can be collected | Cheqroom (Temple University guide) | Confirms the need for a lead time | BR-01 |
| 4 | Minimum and maximum reservation length per resource | LibreBooking | **Adopted** by resource type and role | FR-13, BR-03 – BR-05 |
| 5 | Quotas limit how much a user can book | LibreBooking | **Simplified**: limit on the number of active reservations per role | FR-14, BR-06 |
| 6 | Reservation released automatically if the user does not check in within a set time | LibreBooking | **Adopted** as NO_SHOW 30 minutes after start | FR-26, BR-07 |
| 7 | "Reservation" (request for later) and "check-out" (item has physically left) are separate records | Cheqroom | **Adopted**: APPROVED and CHECKED_OUT are separate states; only the Lab Manager performs the check-out | FR-25 |
| 8 | A check-out that is not returned by its due date becomes Overdue | Cheqroom | **Adopted** | FR-27 |
| 9 | Broken items are flagged with a description and taken out of bookings until repaired | Cheqroom | **Adopted** as a damage report that moves the resource to MAINTENANCE and cancels its future bookings | FR-29, FR-30 |
| 10 | Resource status: available / unavailable / hidden (LibreBooking); retired items cannot be reserved (Cheqroom) | Both | **Adopted** as AVAILABLE / MAINTENANCE / RETIRED | FR-05, FR-06, FR-16 |
| 11 | Access to resources granted by user group; some gear blocked for first-year students | Both | **Simplified** to a "minimum role" per resource | FR-15 |
| 12 | Waiting list for busy resources | LibreBooking | Extension | FR-34 |
| 13 | Kits — items that are usually booked together | Cheqroom | Extension | FR-36 |
| 14 | Blackout times when nobody can book | LibreBooking | Extension (department holidays) | FR-39 |
| 15 | Buffer time forced between two bookings | LibreBooking | **Not adopted** in this release: back-to-back bookings are allowed | OI-03 |
| 16 | Long-term custody without a due date | Cheqroom | **Not adopted**: the department lends only for limited periods | FR-44 |
| 17 | PDF loan agreement with digital signature at check-out | Cheqroom | **Not adopted**: the paper form at the desk stays | Out of scope |

### A.3 What we learned
- Both systems separate **booking** from **physical handover**. Our first idea had a single "rented" state,
  which could not express "approved but never collected". The state machine now has APPROVED, CHECKED_OUT,
  NO_SHOW and OVERDUE.
- Booking limits are **parameters**, not fixed logic. ERRS keeps all limits in one table of business rules
  (Section 4.1), so the department can change a number without changing the requirements.
- Both products make damaged or retired items unbookable automatically. Without this rule the lab manager
  would have to cancel every future booking of a broken item by hand.
- Both products are much larger than this department needs. ERRS takes over only the rules that address
  the four problems in Section 1.2.

### A.4 Sources
- LibreBooking — README and administration guide: https://librebooking.readthedocs.io/en/latest/ADMINISTRATION.html
- Cheqroom help centre: https://help.cheqroom.com, https://knowledge.cheqroom.com
- UC Berkeley, Instructional Equipment Checkout Guidelines: https://rtl.berkeley.edu/node/710
- Syracuse University, Cheqroom Essentials: https://answers.atlassian.syr.edu/wiki/spaces/whit/pages/152405176
- Temple University, Cheqroom Reservation Sheet: https://sites.temple.edu/tylerphoto/

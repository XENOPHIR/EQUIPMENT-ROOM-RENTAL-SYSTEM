# REQUIREMENTS SPECIFICATION
## EQUIPMENT-ROOM-RENTAL-SYSTEM (ERRS)

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 29.11.2026 | Murad Babayev | Introduction, scope, stakeholders, existing systems |
| 0.2 | 29.11.2026 | Murad Babayev | Business rules, roles, functional requirements |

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
| FR-24 | The system shall change a PENDING reservation to EXPIRED when its start time passes without a decision. | M | A-05 |

### 4.7 Check-out and return

| ID | Requirement | Pr. | Source |
|---|---|:---:|---|
| FR-25 | The Lab Manager shall be able to check out an APPROVED reservation only from start − BR-10 until start + BR-07, and only if the resource is AVAILABLE; the status becomes CHECKED_OUT. | M | CQ, P2 |
| FR-26 | The system shall change an APPROVED reservation to NO_SHOW when it is not checked out by start + BR-07; the interval becomes free again. | M | LB |
| FR-27 | The system shall change a CHECKED_OUT reservation to OVERDUE when its end time passes. | M | CQ, P3 |
| FR-28 | The Lab Manager shall be able to record the return of a CHECKED_OUT or OVERDUE reservation with the condition OK or DAMAGED; the status becomes RETURNED and the return is marked late when it happens after the end time. | M | T, CQ, P3 |
| FR-29 | When the condition is DAMAGED, the system shall require a damage description, store a damage report and set the resource status to MAINTENANCE. | M | T, CQ, P4 |
| FR-30 | When a resource becomes MAINTENANCE or RETIRED, the system shall cancel all its PENDING and APPROVED reservations that have not started, with the reason "resource unavailable". | M | CQ, P4 |
| FR-31 | The system shall apply the time-based changes FR-24, FR-26 and FR-27 before it executes any command or shows any data. | M | A-01 |

### 4.8 Audit

| ID | Requirement | Pr. | Source |
|---|---|:---:|---|
| FR-32 | The system shall record every status change of a reservation or a resource with time, acting user (or SYSTEM), old status and new status. | M | ST, P2 |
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

Summary: 29 Must, 4 Should, 6 Could, 5 Won't.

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

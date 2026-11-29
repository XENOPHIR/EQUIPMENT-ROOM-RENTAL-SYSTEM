# REQUIREMENTS SPECIFICATION
## EQUIPMENT-ROOM-RENTAL-SYSTEM (ERRS)

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 29.11.2026 | Murad Babayev | Introduction, scope, stakeholders, existing systems |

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

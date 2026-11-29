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

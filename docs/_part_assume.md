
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

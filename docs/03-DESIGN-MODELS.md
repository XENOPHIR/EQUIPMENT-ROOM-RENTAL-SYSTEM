# ANALYSIS AND DESIGN MODELS
## EQUIPMENT-ROOM-RENTAL-SYSTEM (ERRS)

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0 | 30.11.2026 | Murad Babayev | Use case, domain, state machine, ERDs, architecture, design classes, 10 sequence diagrams |
| 1.1 | 30.11.2026 | Murad Babayev | Changes found while coding the data layer: IllegalTransition, append-only triggers, damage report lookup |
| 1.2 | 01.12.2026 | Murad Babayev | Change request CR-01 (UC-11, T13, new columns, `extend_loan()`, sequence UC-11) + changes found while coding the services and the console (Section 8.4) |

All diagrams are drawn with PlantUML. The sources (`.puml`) and the exported images (`.png`) are in
[`diagrams/`](diagrams/); the common look is in `diagrams/_style.iuml`. Requirement IDs refer to the
requirements specification v1.1, use case IDs to [`02-USE-CASES.md`](02-USE-CASES.md).

**Contents.** 1 Use case diagram · 2 Domain model · 3 State machine · 4 ERDs and normalization ·
5 Architecture · 6 Design classes and patterns · 7 Sequence diagrams · 8 Consistency checks

---

## 1. USE CASE DIAGRAM

![Use case diagram](diagrams/01-use-case.png)

The diagram shows the eleven use cases (UC-11 came with change request CR-01) and the actors who start them. Student and Staff are generalised into
Borrower because they share the same use cases and differ only in their limits, which is why the design has
one role policy (Strategy, Section 6) instead of separate code for each role. Six use cases have full
descriptions in [`02-USE-CASES.md`](02-USE-CASES.md).

## 2. DOMAIN MODEL

![Domain model](diagrams/02-domain-model.png)

The domain model shows the five concepts of the problem, their attributes and multiplicities, without any
software detail. It supports the decision to keep check-out and return data on the Reservation itself instead
of a separate "Loan" concept, because a loan never exists without exactly one reservation and both share one
lifecycle.

## 3. STATE MACHINE OF A RESERVATION

![State machine of a Reservation](diagrams/03-state-reservation.png)

The Reservation is the most important entity: almost every requirement changes or checks its status. The
diagram shows its nine statuses and every allowed transition together with the requirement that causes it.
It supports the decision to keep all allowed transitions in one table (`ReservationLifecycle`) that every
status change must pass, so an illegal change such as RETURNED → APPROVED cannot happen anywhere in the code.

| # | From | To | Trigger and guard | Requirement |
|---|---|---|---|---|
| T1 | (new) | PENDING | request; resource requires approval and requester is a Student | FR-09, FR-17 |
| T2 | (new) | APPROVED | request; all other cases | FR-09, FR-17 |
| T3 | PENDING | APPROVED | Lab Manager approves | FR-23 |
| T4 | PENDING | REJECTED | Lab Manager rejects with a reason of at least 5 characters | FR-23 |
| T5 | PENDING | EXPIRED | now ≥ start without a decision | FR-24 |
| T6 | PENDING | CANCELLED | owner cancels before start, or the resource becomes unavailable | FR-19, FR-30 |
| T7 | APPROVED | CHECKED_OUT | check-out between start − 15 min and start + 30 min, resource AVAILABLE, item not on loan | FR-25 |
| T8 | APPROVED | NO_SHOW | now > start + 30 min | FR-26 |
| T9 | APPROVED | CANCELLED | owner cancels before start, or the resource becomes unavailable | FR-19, FR-30 |
| T10 | CHECKED_OUT | OVERDUE | now > end | FR-27 |
| T11 | CHECKED_OUT | RETURNED | return with condition OK or DAMAGED | FR-28, FR-29 |
| T12 | OVERDUE | RETURNED | return with condition; the return is late | FR-28, FR-29, FR-21 |
| T13 | CHECKED_OUT | CHECKED_OUT | extend(new end): not extended before, whole length within BR-04 / BR-05, added interval free; the end changes, the status does not (CR-01) | FR-45, BR-11 |

Every other pair of statuses is illegal. REJECTED, CANCELLED, EXPIRED, NO_SHOW and RETURNED are terminal.
T13 is a self-transition: it changes the end time but not the status, so the status table of
`ReservationLifecycle` stays the same and `DeskService.extend_loan()` checks its guards.
The same table is the basis of the state transition tests.

## 4. ENTITY-RELATIONSHIP DIAGRAMS

### 4.1 Conceptual ERD

![Conceptual ERD](diagrams/04-erd-conceptual.png)

The conceptual ERD shows the five entities and their relationships in crow's foot notation; every entity is
one concept of the domain model (Section 8.2). It supports the decision that a damage report belongs to
exactly one reservation, so damage is always linked to the borrower who had the item.

### 4.2 Logical ERD

![Logical ERD](diagrams/05-erd-logical.png)

The logical ERD shows the SQLite tables with primary and foreign keys, types, NOT NULL and CHECK constraints.
It supports the decision to let the database itself refuse impossible values (an unknown status, an end
before the start), so a bug in the code cannot store them. Version 1.2 (CR-01) adds `reservations.extended_at`
and `audit_log.note`; both depend only on their own key, so the tables stay in 3NF. Database files created by
older versions get the two columns when the program starts (`Database.init_schema()` → migration, test IT-65).

### 4.3 Normalization (3NF)

- **1NF.** Every column holds one atomic value and there are no repeating groups: one reservation is for one
  resource (kits, FR-36, are a Could and not part of this schema).
- **2NF.** Every table has a single-column primary key, so no attribute can depend on part of a key.
- **3NF.** No non-key attribute depends on another non-key attribute:
  - `reservations` stores only `user_id` and `resource_id`; names, roles and resource data stay in their tables;
  - `damage_reports` stores only `reservation_id`; the resource is reached through the reservation (a
    `resource_id` there would create the transitive dependency report → reservation → resource);
  - `audit_log` stores `actor_id`, not the actor's name.
- **Derived values are computed, not stored:** late return (`returned_at > end_at`), number of active
  reservations (BR-06), booking block after a late return (BR-08), busy intervals (FR-08).
- **Denormalization: none.** The only candidate was a `late` flag on `reservations`; it was left out because it
  can always be computed and would otherwise have to be kept in sync.
- **Other decisions.** `audit_log` has two nullable foreign keys (`reservation_id`, `resource_id`) with a CHECK
  "exactly one is set" instead of a generic pair (entity type, entity ID), so the database still enforces
  referential integrity. The index on `reservations(resource_id, start_at)` serves the overlap check (FR-10)
  within the time limit of NFR-01.

## 5. ARCHITECTURE OVERVIEW

![Architecture overview](diagrams/06-architecture.png)

The architecture has four layers, and dependencies only point down. It supports testability (NFR-09): the
domain layer imports neither `sqlite3` nor `rich`, so the business rules are tested with an injected
`FixedClock` and an in-memory database, and a later web interface (FR-40, Won't) would only replace the
presentation layer.

## 6. DESIGN CLASS DIAGRAMS AND DESIGN PATTERNS

The design class model is split into two diagrams to stay readable. Types used in diagram 1/2
(repositories, `BookingRules`, `Clock`) are defined in diagram 2/2. Visibility: `+` public, `−` private,
`#` protected.

![Design classes 1/2](diagrams/07a-design-class-application.png)

Diagram 1/2 shows the console and the six services. It supports the decision that every command is one call
of one service method, and that the role check (FR-03), the transaction (NFR-08) and the audit entry (FR-32)
are written once in `BaseService` and not repeated in every command.

![Design classes 2/2](diagrams/07b-design-class-domain.png)

Diagram 2/2 shows the domain entities, the rule objects, the clock and the repositories. It supports the
decision to keep every business rule as a small object with its rule ID, so a refusal can list all violated
rules (FR-18) and every rule can be tested on its own.

### 6.1 Design patterns

| Pattern | Where | Why |
|---|---|---|
| Repository | `Repository` and its five subclasses | SQL stays in one layer; services work with entities; tests run on an in-memory database |
| Strategy | `RolePolicy`, `StudentPolicy`, `StaffPolicy` | Limits depend on the role (BR-02, BR-05, BR-06, BR-08); a new role is a new class, not new if-branches |
| State (table-driven) | `ReservationLifecycle` | One table of allowed transitions (Section 3) guards every status change |
| Rule objects (Specification) | `Rule`, `BookingRules` | One class per rule with its ID; all rules run, so the user sees every violation (FR-18) |
| Layer supertype | `BaseService`, `Repository` | Role check, transaction and audit entry exist once for all services; the database link once for all repositories |
| Dependency injection | `Clock` with `SystemClock` and `FixedClock` | Time rules (BR-01, BR-07, BR-10, FR-24, FR-26, FR-27) are tested at exact minutes |

### 6.2 Further design decisions

- **Whole minutes.** `SystemClock` drops seconds, so "at 10:30 still APPROVED, at 10:31 NO_SHOW" (AC-26.1)
  holds exactly.
- **One refusal type.** `Refused` carries a list of `Violation(rule_id, message)`; the console prints them all.
- **One implementation of FR-30.** `DeskService` calls `CatalogService.change_status()` for a damaged item, so
  cancelling the future reservations of an unavailable resource exists in one place only.
- **Re-entrant transactions.** A nested call joins the open transaction, because `record_return()` calls
  `change_status()` while its own transaction is open.
- **Time rules run before every command** (UC-09) instead of in a background timer, which fits a program used
  by one person at the lab desk (A-01).
- **Domain errors stay in the domain.** `ReservationLifecycle` raises `IllegalTransition`; `BaseService` turns
  it into `Refused`. This keeps the dependency direction of Section 5 (the domain never imports a service).
- **Append-only audit in the database too.** Two triggers abort every UPDATE and DELETE on `audit_log`, so
  NFR-11 holds even for SQL typed by hand, not only for the application code.
- **One factory for the wiring (v1.2).** `Services.create(db, clock)` builds all repositories and services
  once; the console and the tests use the same wiring, so a test runs exactly the objects the user runs.
- **First start (v1.2).** Users are registered only by the Lab Manager (A-08), so the very first account
  cannot be registered that way. `AuthService.bootstrap_manager()` creates it, and only on an empty database.
- **Rule ID on screen (v1.2).** Each rule object has `requirement` (the FR it implements) and `rule_id` (what
  the user sees: the BR when there is one), because FR-18 and AC-18.1 show "BR-01" and "BR-04".
- **Stable menu numbers (v1.2).** New menu items are added only at the end; the numbers are part of the
  interface that the Lab Manager types every day (defect found with CR-01, see the defect log).

## 7. SEQUENCE DIAGRAMS

Every use case has one sequence diagram. The participants are instances of the design classes; error and
alternative paths are drawn as `alt` fragments; every command after the log in starts with `apply()` of the
`StatusUpdater` (UC-09, FR-31).

### UC-01 Log in
![UC-01](diagrams/08-seq-uc01-log-in.png)

Shows how `AuthService` checks the PIN hash and counts failed logins. It supports giving the same message
for an unknown ID and a wrong PIN, so the system does not reveal which user IDs exist.

### UC-02 Browse resources and schedule
![UC-02](diagrams/08-seq-uc02-browse.png)

Shows the two queries of browsing and where names are replaced by "Busy". The privacy filter sits in the
service, not in the console, so no later interface can show other users' names (NFR-07).

### UC-03 Request a reservation
![UC-03](diagrams/08-seq-uc03-request.png)

Shows the key scenario: the service collects one `BookingContext` and `BookingRules` checks all eight rules.
It supports refusing with the full list of violations (FR-18) and creating the reservation only when the list
is empty, inside one transaction.

### UC-04 View and cancel own reservations
![UC-04](diagrams/08-seq-uc04-cancel.png)

Shows listing and cancelling, with the lifecycle check inside `move_to()`. Ownership and start time are
checked by the service; whether the status may change is decided only by the transition table.

### UC-05 Review a pending reservation
![UC-05](diagrams/08-seq-uc05-review.png)

Shows approval and rejection; the reason is checked before anything changes. Because UC-09 runs first, a
request whose start has passed is already EXPIRED and can no longer be approved.

### UC-06 Check out a resource
![UC-06](diagrams/08-seq-uc06-check-out.png)

Shows the four guards of the check-out, including "item still on loan" added in requirements v1.1. Reading the
other loan of the same resource (`on_loan`) before the change makes it impossible for one item to be on two
loans.

### UC-07 Record a return
![UC-07](diagrams/08-seq-uc07-return.png)

Shows the return, the damage report and the call of `CatalogService.change_status()`, which cancels the
future reservations. It supports one implementation of FR-30 for both damaged returns and manual status
changes.

### UC-08 Manage resources and users
![UC-08](diagrams/08-seq-uc08-manage.png)

Shows the three administration tasks. The PIN is hashed in `AuthService` during registration, so a plain PIN
never reaches the repository or the database (NFR-05).

### UC-09 Apply time-based status changes
![UC-09](diagrams/08-seq-uc09-time.png)

Shows the three queries of the `StatusUpdater` and the audit entries with the actor SYSTEM. One failed write
rolls back the whole run (NFR-08), so statuses are never half updated.

### UC-10 View audit history
![UC-10](diagrams/08-seq-uc10-audit.png)

Shows the role check inside the service and the two kinds of history. Permissions are checked in the service
even though the console hides the menu entry from other roles (NFR-06).

### UC-11 Extend a loan (change request CR-01)
![UC-11](diagrams/08-seq-uc11-extend.png)

Shows the three preconditions (CHECKED_OUT, not extended before, later end) and the two rules checked
together (length, free interval). It supports reusing the role policy and the overlap query of UC-03, so the
extension cannot break a limit that a new request would have to respect.

## 8. CONSISTENCY CHECKS

### 8.1 Every use case appears in a sequence diagram

| Use case | Sequence diagram | Services involved |
|---|---|---|
| UC-01 Log in | `08-seq-uc01-log-in` | AuthService |
| UC-02 Browse resources and schedule | `08-seq-uc02-browse` | CatalogService |
| UC-03 Request a reservation | `08-seq-uc03-request` | ReservationService |
| UC-04 View and cancel own reservations | `08-seq-uc04-cancel` | ReservationService |
| UC-05 Review a pending reservation | `08-seq-uc05-review` | ReservationService |
| UC-06 Check out a resource | `08-seq-uc06-check-out` | DeskService |
| UC-07 Record a return | `08-seq-uc07-return` | DeskService, CatalogService |
| UC-08 Manage resources and users | `08-seq-uc08-manage` | AuthService, CatalogService |
| UC-09 Apply time-based status changes | `08-seq-uc09-time` | StatusUpdater |
| UC-10 View audit history | `08-seq-uc10-audit` | AuditService |
| UC-11 Extend a loan (CR-01) | `08-seq-uc11-extend` | DeskService |

### 8.2 Every ERD entity is a domain concept

| Domain concept | Conceptual ERD | Table | Design class | Repository |
|---|---|---|---|---|
| User | USER | `users` | `User` | `UserRepository` |
| Resource | RESOURCE | `resources` | `Resource` | `ResourceRepository` |
| Reservation | RESERVATION | `reservations` | `Reservation` | `ReservationRepository` |
| DamageReport | DAMAGE REPORT | `damage_reports` | `DamageReport` | `DamageReportRepository` |
| AuditEntry | AUDIT ENTRY | `audit_log` | `AuditEntry` | `AuditRepository` |

The enumerations of the domain model become CHECK constraints in the logical ERD and `Enum` classes in code.

### 8.3 Every state transition has a requirement

All thirteen transitions T1–T13 (Section 3) name their requirement. In the other direction, every requirement
that changes a reservation status (FR-17, FR-19, FR-23 – FR-28, FR-30) appears on at least one transition;
FR-29 (damage report, resource in MAINTENANCE) and FR-21 (booking block) are effects of T11 and T12, and
FR-45 (extension) is T13.

### 8.4 Problems found while modelling and coding (design vs code)

| Found in | Problem | Fix |
|---|---|---|
| State machine, T7 | FR-25 allowed a check-out while the previous borrower still had the item (OVERDUE) | Requirements v1.1: FR-25 + AC-25.3, UC-06 flow 2e, OI-05 |
| Use case diagram | «include» of UC-01 from nine use cases made the diagram unreadable | Log in is a precondition (as the full descriptions already said); only UC-09 stays «include» |
| Sequence diagram UC-09 | One generic `due(status, before)` could not express "start ≤ now" (EXPIRED) and "end < now" (OVERDUE) | Three methods: `to_expire()`, `to_no_show()`, `to_overdue()` |
| Sequence diagram UC-07 | `record_return()` calls `change_status()` inside its own transaction | Transactions are re-entrant (Section 6.2) |
| Coding the domain | `move_to()` was drawn as raising `Refused`, a class of the service layer: the domain would depend on the services | `IllegalTransition` in the domain, converted by `BaseService` (v1.1) |
| Coding the repositories | NFR-11 was only a promise of the code ("no delete function") | Triggers in the schema; test IT-15 tries UPDATE and DELETE (v1.1) |
| Coding the rules | FR-18 shows BR IDs, the design note listed FR IDs | Rule objects have `rule_id` (shown) and `requirement` (v1.2) |
| Coding the console | The first Lab Manager account could not be created: registering needs a Lab Manager session | `AuthService.bootstrap_manager()` on an empty database only (v1.2) |
| Coding the console | Console and tests needed the same wiring of 11 objects | `Services.create()` factory (v1.2) |
| Coding the console | Diagram 1/2 showed `borrower_menu()` / `manager_menu()`; one generic `menu(items)` was simpler | Diagram updated (v1.2) |
| Change request CR-01 | Inserting "Extend a loan" in the middle moved the menu numbers of four commands | New items only at the end (v1.2, defect log) |

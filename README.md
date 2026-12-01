# EQUIPMENT-ROOM-RENTAL-SYSTEM

Reservation system for a university department: students and staff book laptops, cameras,
lab devices and rooms; the lab manager approves requests, hands items out and takes them back.

Individual project for the **Software Engineering** course, AZTU master's programme.

| | |
|---|---|
| **Author** | MURAD BABAYEV |
| **Group** | M636i |
| **Deadline** | 02.12.2026 |

---

## REPOSITORY STRUCTURE

```
docs/      requirements, models, test plan and report, traceability matrix, reflection
src/       source code
tests/     automated tests
```

## DELIVERABLES

| Part | Document | Status |
|---|---|---|
| A | [Requirements specification](docs/01-REQUIREMENTS-SPECIFICATION.md) | v1.1 done |
| B | [Use cases](docs/02-USE-CASES.md) and [analysis and design models](docs/03-DESIGN-MODELS.md) (diagrams in [`docs/diagrams`](docs/diagrams)) | v1.0 done |
| C | Test plan and test report | planned |
| D | Traceability matrix | planned |
| E | Implementation (`src/`) | planned |
| F | Process evidence (issues, branches, CI, code review checklist) | in progress |
| G | Reflection | planned |

## SETUP AND RUN

Python 3.11 – 3.13 on Windows, Linux or macOS. No server is needed; all data is one SQLite file.

### 1. Install

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"            # the app + pytest, coverage and ruff
```

### 2. Configure

The only setting is the database file. Default: `errs.db` in the current folder.

```bash
errs --db lab.db                   # a different file
export ERRS_DB=lab.db              # or with a variable (Windows: set ERRS_DB=lab.db)
```

### 3. Run

```bash
errs --seed-demo                   # optional: demo users and resources in an EMPTY database
errs                               # start (same as: python -m errs)
```

On the very first start with an empty database, the program asks for the Lab Manager account.
With `--seed-demo` these accounts exist:

| User ID | PIN | Role |
|---|---|---|
| M1 | 1111 | Lab Manager |
| S1 | 1234 | Student |
| S2 | 2345 | Student |
| T1 | 2222 | Staff |

Students and Staff can list resources, see a schedule, book, list and cancel their reservations.
The Lab Manager decides pending requests, hands out and takes back items, manages resources and users
and reads the audit history. Dates are typed as `05.12.2026`, times as `14:30`.

### 4. Test

```bash
pytest --cov                       # all tests + coverage
ruff check src tests               # linter
```

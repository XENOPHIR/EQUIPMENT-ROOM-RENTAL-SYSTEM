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

Python 3.11 – 3.13. No server is needed; the data is one SQLite file.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"            # installs the app, pytest, coverage and ruff
```

Run the tests with coverage and the linter:

```bash
pytest --cov
ruff check src tests
```

The console app (menus, login, roles) is in progress; run instructions will follow with it.

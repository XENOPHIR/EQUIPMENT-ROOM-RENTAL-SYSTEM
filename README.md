# EQUIPMENT-ROOM-RENTAL-SYSTEM

[![TESTS](https://github.com/XENOPHIR/EQUIPMENT-ROOM-RENTAL-SYSTEM/actions/workflows/tests.yml/badge.svg)](https://github.com/XENOPHIR/EQUIPMENT-ROOM-RENTAL-SYSTEM/actions/workflows/tests.yml)

Reservation system for a university department: students and staff book laptops, cameras,
lab devices and rooms; the lab manager approves requests, hands items out and takes them back.
Python console application (`rich`) with one SQLite file.

Individual project for the **Software Engineering** course, AZTU master's programme.

| | |
|---|---|
| **Author** | MURAD BABAYEV |
| **Group** | M636i |
| **Deadline** | 02.12.2026 |

---

## REPOSITORY STRUCTURE

```
docs/                 requirements, use cases, models, test plan + report, defect log, change request,
                      traceability matrix, code review checklist (Markdown); docs/pdf = the same as PDF
docs/diagrams/        PlantUML sources (.puml) and exported images (.png)
src/errs/             source code: domain, rules, clock, db, repositories, services, cli
tests/                automated tests: unit, integration, system (console)
tools/                make_reports.py (test report + traceability from a real run), make_pdfs.py
reports/              output of the last report run: test results, coverage
.github/workflows/    CI: lint + tests + coverage on Ubuntu and Windows, Python 3.11 - 3.13
run_tests.py          all checks with one command
```

## DELIVERABLES

| Part | Document | Status |
|---|---|---|
| A | [Requirements specification](docs/01-REQUIREMENTS-SPECIFICATION.md) | v1.2 done |
| B | [Use cases](docs/02-USE-CASES.md) and [analysis and design models](docs/03-DESIGN-MODELS.md) (diagrams in [`docs/diagrams`](docs/diagrams)) | v1.2 done |
| C | [Test plan and test report](docs/04-TEST-PLAN-AND-REPORT.md), [defect log](docs/05-DEFECT-LOG.md) | done |
| D | [Traceability matrix](docs/07-TRACEABILITY-MATRIX.md) | done |
| E | Implementation in [`src/errs`](src/errs) – all Must requirements and CR-01 | done |
| F | Process evidence: Git history with feature branches, [issues and milestones](https://github.com/XENOPHIR/EQUIPMENT-ROOM-RENTAL-SYSTEM/issues?q=is%3Aissue), [CI](.github/workflows/tests.yml) + [`run_tests.py`](run_tests.py), [code review checklist](docs/08-CODE-REVIEW-CHECKLIST.md) | done |
| – | [Change request CR-01 "extend a loan"](docs/06-CHANGE-REQUEST-CR-01.md) with impact analysis | done |
| G | [Reflection](docs/09-REFLECTION.md) | done |

PDF versions of all documents are in [`docs/pdf`](docs/pdf).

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
The Lab Manager decides pending requests, hands out, extends and takes back loans, manages resources and users
and reads the audit history. Dates are typed as `05.12.2026`, times as `14:30`.

### 4. Test

```bash
python run_tests.py                # linter + all tests + coverage (fails under 85 %)
pytest --cov                       # only the tests
python tools/make_reports.py       # new run -> regenerates the test report and the traceability matrix
python tools/make_pdfs.py          # docs/*.md -> docs/pdf (needs pandoc and Chrome)
```

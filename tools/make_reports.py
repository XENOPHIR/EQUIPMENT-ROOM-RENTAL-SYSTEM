"""BUILDS THE GENERATED PARTS OF THE TEST REPORT AND THE TRACEABILITY MATRIX FROM ONE REAL TEST RUN.

    python tools/make_reports.py

1. RUNS ALL TESTS WITH COVERAGE -> reports/test-results.json, reports/coverage.json, reports/pytest-output.txt
2. READS THE REQUIREMENTS (SPEC), THE USE CASE LIST, THE STATE TABLE (DESIGN DOC) AND SCANS src/ FOR IDS
3. WRITES docs/04-TEST-PLAN-AND-REPORT.md (PLAN TEXT + GENERATED TABLES) AND docs/07-TRACEABILITY-MATRIX.md
NOTHING IN THE TABLES IS TYPED BY HAND, SO THEY CANNOT DRIFT AWAY FROM THE CODE AND THE TESTS.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CI_FILE = ROOT / ".github" / "workflows" / "tests.yml"
DOCS, REPORTS, SRC = ROOT / "docs", ROOT / "reports", ROOT / "src" / "errs"
ID = re.compile(r"\b((?:FR|NFR|BR)-\d{2})\b")
LEVEL = {"ut": "Unit", "it": "Integration", "st": "System"}
TECHNIQUE = {"EP": "equivalence partitioning", "BVA": "boundary value analysis", "DT": "decision table",
             "ST": "state transition", "UC": "use-case scenario", "PERF": "timed (performance)",
             "INSPECT": "inspection of stored data / screen"}
CLASS_DIAGRAM = {"cli": "07a", "services": "07a", "domain": "07b", "rules": "07b", "clock": "07b",
                 "repositories": "07b", "db": "07b"}


# ---------------------------------------------------------------------- 1. RUN THE TESTS


def run_tests() -> None:
    REPORTS.mkdir(exist_ok=True)
    # "--option=value" IN ONE TOKEN: A SEPARATE PATH WOULD BE TAKEN AS A TEST PATH BY PYTEST
    command = [sys.executable, "-m", "pytest", "tests", "-o", "addopts=",
               f"--results-json={REPORTS / 'test-results.json'}", "--cov",
               f"--cov-report=json:{REPORTS / 'coverage.json'}", "--cov-report=term-missing"]
    out = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    (REPORTS / "pytest-output.txt").write_text((out.stdout + out.stderr).replace(str(ROOT), "."),
                                              encoding="utf-8")
    print(out.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------------- 2. READ THE SOURCES


def expand(text: str) -> list[str]:
    # "FR-09 – FR-18, FR-21" -> FR-09 ... FR-18, FR-21
    ids = []
    for a, b in re.findall(r"(FR-\d{2})\s*[–-]\s*(FR-\d{2})", text):
        ids += [f"FR-{n:02d}" for n in range(int(a[3:]), int(b[3:]) + 1)]
    return ids + [i for i in ID.findall(text) if i not in ids]


def requirements() -> dict[str, dict]:
    spec = (DOCS / "01-REQUIREMENTS-SPECIFICATION.md").read_text(encoding="utf-8")
    found: dict[str, dict] = {}
    for line in spec.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells or not ID.fullmatch(cells[0]) or cells[0] in found:
            continue
        rid = cells[0]
        if rid.startswith("FR-") and len(cells) >= 4:
            found[rid] = {"text": cells[1], "priority": cells[2]}
        elif rid.startswith("NFR-") and len(cells) >= 5:
            found[rid] = {"text": f"{cells[1]}: {cells[2]}", "priority": cells[4], "verify": cells[3]}
        elif rid.startswith("BR-") and len(cells) >= 4:
            found[rid] = {"text": f"{cells[1]} ({cells[2]} / {cells[3]})", "priority": "rule"}
    return found


def use_cases() -> dict[str, list[str]]:
    table = (DOCS / "02-USE-CASES.md").read_text(encoding="utf-8")
    by_req = defaultdict(list)
    for line in table.splitlines():
        m = re.match(r"\| (UC-\d{2}) \| [^|]+\| [^|]+\| ([^|]+) \|", line)
        if m:
            for rid in expand(m.group(2)):
                by_req[rid].append(m.group(1))
    return by_req


def transitions() -> dict[str, list[str]]:
    design = (DOCS / "03-DESIGN-MODELS.md").read_text(encoding="utf-8")
    by_req = defaultdict(list)
    for line in design.splitlines():
        m = re.match(r"\| (T\d+) \|.*\| ([^|]+) \|\s*$", line)
        if m:
            for rid in ID.findall(m.group(2)):
                by_req[rid].append(m.group(1))
    return by_req


def code_places() -> tuple[dict[str, set], dict[str, set]]:
    """REQUIREMENT ID -> CLASSES / MODULES WHOSE CODE OR COMMENTS NAME IT."""
    classes, modules = defaultdict(set), defaultdict(set)
    for path in sorted(SRC.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        for rid in ID.findall(text):
            modules[rid].add(f"{path.stem}.py")
        for node in ast.parse(text).body:
            if isinstance(node, ast.ClassDef):
                body = "\n".join(lines[node.lineno - 1:node.end_lineno])
                for rid in ID.findall(body):
                    classes[rid].add(f"{node.name} ({CLASS_DIAGRAM.get(path.stem, '-')})")
    for extra in [SRC / "schema.sql", ROOT / "run_tests.py", CI_FILE]:
        for rid in ID.findall(extra.read_text(encoding="utf-8")):
            modules[rid].add(extra.name)
    return classes, modules


def test_cases() -> tuple[list[dict], dict]:
    data = json.loads((REPORTS / "test-results.json").read_text(encoding="utf-8"))
    groups: dict[str, dict] = {}
    for case in data["cases"]:
        m = re.match(r"test_(ut|it|st)(\d+)_", case["function"])
        test_id = f"{m.group(1).upper()}-{int(m.group(2)):02d}"
        g = groups.setdefault(test_id, {**case, "id": test_id, "level": LEVEL[m.group(1)], "cases": 0, "passed": 0,
                                        "failures": []})
        g["cases"] += 1
        g["passed"] += case["outcome"] == "passed"
        if case["outcome"] != "passed":
            g["failures"].append(f"{case['case']}: {case['message']}")
    ordered = sorted(groups.values(), key=lambda g: ("UIS".index(g["id"][0]), int(g["id"][3:])))
    return ordered, data


# ---------------------------------------------------------------------- 3. WRITE THE DOCUMENTS


def esc(text: str) -> str:
    return text.replace("|", "\\|")


def open_defects() -> list[str]:
    log = (DOCS / "05-DEFECT-LOG.md").read_text(encoding="utf-8")
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in log.splitlines()
            if re.match(r"\| D-\d{2} \|", line)]
    return [r[0] for r in rows if r[4] in ("High", "Medium") and r[-1] != "Closed"]


def test_report(tests: list[dict], run: dict, reqs: dict) -> str:
    cov = json.loads((REPORTS / "coverage.json").read_text(encoding="utf-8"))
    total_cases = sum(t["cases"] for t in tests)
    passed_cases = sum(t["passed"] for t in tests)
    lines = [f"Generated by `tools/make_reports.py` on {date.today():%d.%m.%Y} from one run of the whole suite "
             f"(Python {run['python']}, {run['platform']}).", "",
             "### 2.1 Summary", "",
             "| Level | Test cases (functions) | Executions incl. parameters | Passed | Failed |",
             "|---|---|---|---|---|"]
    for level in ("Unit", "Integration", "System"):
        part = [t for t in tests if t["level"] == level]
        lines.append(f"| {level} | {len(part)} | {sum(t['cases'] for t in part)} | "
                     f"{sum(t['passed'] for t in part)} | {sum(t['cases'] - t['passed'] for t in part)} |")
    lines.append(f"| **Total** | **{len(tests)}** | **{total_cases}** | **{passed_cases}** | "
                 f"**{total_cases - passed_cases}** |")
    lines += ["", "| Technique | Test cases |", "|---|---|"]
    by_tech = defaultdict(list)
    for t in tests:
        by_tech[t["technique"] or "-"].append(t["id"])
    for tech, ids in sorted(by_tech.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"| {TECHNIQUE.get(tech, 'no requirement – see the traceability matrix')} ({tech}) | {len(ids)} |")
    lines += ["", "### 2.2 Test cases", "",
              "Input and expected result come from the docstring of each test (`input => expected`); the actual "
              "result and the verdict come from the run. A row with several executions is a parametrised test: "
              "every execution has its own input and boundary value.", "",
              "| ID | Level | Requirement | Technique | Input | Expected | Actual | Result |",
              "|---|---|---|---|---|---|---|---|"]
    for t in tests:
        given, _, expected = t["doc"].partition("=>")
        actual = (f"as expected ({t['passed']}/{t['cases']})" if t["passed"] == t["cases"]
                  else "; ".join(t["failures"])[:200])
        verdict = "PASS" if t["passed"] == t["cases"] else "**FAIL**"
        lines.append(f"| {t['id']} | {t['level']} | {', '.join(t['requirements']) or '–'} | "
                     f"{t['technique'] or '–'} | {esc(given.strip())} | {esc(expected.strip())} | {actual} | "
                     f"{verdict} |")
    lines += ["", "### 2.3 Coverage", "", "Statement and branch coverage of `src/errs` (pytest-cov):", "",
              "| Module | Statements | Missed | Branches | Coverage |", "|---|---|---|---|---|"]
    for name, info in sorted(cov["files"].items()):
        s = info["summary"]
        lines.append(f"| `{Path(name).name}` | {s['num_statements']} | {s['missing_lines']} | {s['num_branches']} | "
                     f"{s['percent_covered']:.0f} % |")
    s = cov["totals"]
    lines.append(f"| **Total** | **{s['num_statements']}** | **{s['missing_lines']}** | **{s['num_branches']}** | "
                 f"**{s['percent_covered']:.1f} %** |")
    lines += ["", "### 2.4 Non-functional requirements", "",
              "| NFR | How the specification says to verify it | Test cases | Result |", "|---|---|---|---|"]
    for rid in sorted((r for r in reqs if r.startswith("NFR-")), key=lambda r: int(r[4:])):
        mine = [t for t in tests if rid in t["requirements"]]
        ok = mine and all(t["passed"] == t["cases"] for t in mine)
        extra = {"NFR-09": "CI + `run_tests.py`: ruff, coverage gate 85 % (2.3)",
                 "NFR-10": "CI: Ubuntu + Windows, Python 3.11 / 3.12 / 3.13"}.get(rid, "")
        verdict = "PASS" if ok else ("see CI" if extra else "**no test**")
        names = ", ".join(t["id"] for t in mine) or extra
        lines.append(f"| {rid} | {esc(reqs[rid]['verify'])} | {names} | {verdict} |")
    must = {r for r in reqs if reqs[r]["priority"] == "M"}
    traced = {rid for t in tests if t["passed"] == t["cases"] for rid in t["requirements"]}
    traced |= set(ID.findall(CI_FILE.read_text(encoding="utf-8")))      # NFR-09 / NFR-10: VERIFIED BY THE CI GATE
    failed = total_cases - passed_cases
    still_open = open_defects()
    lines += ["", "### 2.5 Exit criteria", "", "| Criterion | Target | Result | Met |", "|---|---|---|---|",
              f"| All tests pass | 0 failed | {failed} failed of {total_cases} | {'yes' if not failed else 'NO'} |",
              f"| Coverage of `src/errs` (NFR-09) | ≥ 85 % | {s['percent_covered']:.1f} % | "
              f"{'yes' if s['percent_covered'] >= 85 else 'NO'} |",
              f"| Must requirements verified (passing test or CI gate) | {len(must)} | {len(must & traced)} | "
              f"{'yes' if must <= traced else 'NO'} |",
              f"| Open High / Medium defects (defect log) | 0 | {len(still_open)} | "
              f"{'yes' if not still_open else 'NO'} |",
              "| CI on every push | 6 / 6 jobs green | GitHub Actions, badge in the README | see GitHub |"]
    return "\n".join(lines)


def matrix(reqs: dict, ucs: dict, trans: dict, classes: dict, modules: dict, tests: list[dict]) -> str:
    tested = defaultdict(list)
    for t in tests:
        for rid in t["requirements"]:
            tested[rid].append(t["id"])
    seq = {uc: f"SEQ {uc}" for ids in ucs.values() for uc in ids}
    in_ci = set(ID.findall(CI_FILE.read_text(encoding="utf-8")))
    rows, gaps = [], []
    for rid in sorted(reqs, key=lambda r: ({"FR": 0, "BR": 1, "NFR": 2}[r.split("-")[0]], int(r.split("-")[1]))):
        info = reqs[rid]
        implemented = info["priority"] in ("M", "S", "rule")
        if rid.startswith("BR-") and not ucs.get(rid):
            # A BUSINESS RULE INHERITS THE USE CASES OF THE REQUIREMENTS THAT USE IT (FR-11 USES BR-01, ...)
            users = [f for f in reqs if f.startswith("FR-") and rid in reqs[f]["text"]]
            ucs[rid] = sorted({uc for f in users for uc in ucs.get(f, [])})
        design = sorted({seq[uc] for uc in ucs.get(rid, [])})
        if trans.get(rid):
            design.append(f"state {', '.join(trans[rid])}")
        cells = [", ".join(ucs.get(rid, [])) or "–", "; ".join(design) or "–",
                 ", ".join(sorted(classes.get(rid, []))) or "–", ", ".join(sorted(modules.get(rid, []))) or "–",
                 ", ".join(tested.get(rid, [])) or ("CI gate (`tests.yml`)" if rid in in_ci else "–")]
        if not implemented:
            status = "not in this release (C/W)"
        elif not tested.get(rid) and rid in in_ci:
            status = "verified in CI"
        elif not tested.get(rid):
            status = "**NO TEST**"
            gaps.append(rid)
        elif modules.get(rid):
            status = "traced"
        else:
            status = "tested, no code reference"
        rows.append(f"| {rid} | {info['priority']} | " + " | ".join(cells) + f" | {status} |")
    must = [r for r in reqs if reqs[r]["priority"] == "M"]
    must_full = [r for r in must if (tested.get(r) or r in in_ci) and modules.get(r)]
    orphan_tests = [t for t in tests if not t["requirements"]]
    head = [f"Generated by `tools/make_reports.py` on {date.today():%d.%m.%Y} from the specification v1.2, the use "
            "case list, the state table of the design, a scan of `src/` and one real test run.", "",
            "**Columns.** *Use case* from the use case list. *Design*: sequence diagram of that use case (SEQ) and "
            "the transitions of the state machine (T1 – T13). *Classes*: classes whose code names the ID, with the "
            "design class diagram they are in (07a / 07b). *Code*: files that name the ID. *Tests*: test cases "
            "whose `req` marker names the ID (details in the test report).", "",
            "### Summary", "",
            f"- Must requirements: **{len(must)}**, fully traced (code + test or CI gate): **{len(must_full)}**.",
            f"- Requirements of this release (M / S / business rules) without any test: "
            f"**{len(gaps)}**{' – ' + ', '.join(gaps) if gaps else ''}.",
            f"- Tests without a requirement: **{len(orphan_tests)}** (see the last section).", "",
            "### Matrix", "",
            "| ID | Pr. | Use case | Design | Classes | Code | Tests | Status |",
            "|---|---|---|---|---|---|---|---|"]
    tail = ["", "### Requirements without a test", ""]
    tail += [f"- {g}" for g in gaps] or ["None. Every Must, Should and business rule has at least one test; only the "
                                         "Could and Won't requirements FR-34 – FR-44 have none, because they are "
                                         "not part of this release."]
    tail += ["", "### Tests without a requirement", ""]
    tail += [f"- **{t['id']}** – {esc(t['doc'])}" for t in orphan_tests]
    return "\n".join(head + rows + tail)


def replace_generated(path: Path, body: str) -> None:
    text = path.read_text(encoding="utf-8")
    start, end = "<!-- GENERATED:START -->", "<!-- GENERATED:END -->"
    before, rest = text.split(start)
    _, after = rest.split(end)
    path.write_text(f"{before}{start}\n{body}\n{end}{after}", encoding="utf-8")


if __name__ == "__main__":
    run_tests()
    tests, run = test_cases()
    reqs = requirements()
    classes, modules = code_places()
    replace_generated(DOCS / "04-TEST-PLAN-AND-REPORT.md", test_report(tests, run, reqs))
    replace_generated(DOCS / "07-TRACEABILITY-MATRIX.md", matrix(reqs, use_cases(), transitions(), classes,
                                                                 modules, tests))
    print(f"{len(tests)} test cases, {len(reqs)} requirements -> docs/04 and docs/07 updated")

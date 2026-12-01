"""ONE COMMAND FOR ALL CHECKS: python run_tests.py

1. LINT (ruff)  2. ALL TESTS WITH COVERAGE, FAILS UNDER 85 % (NFR-09)
"""

import subprocess
import sys

STEPS = [
    ("LINT", [sys.executable, "-m", "ruff", "check", "src", "tests"]),
    ("TESTS + COVERAGE", [sys.executable, "-m", "pytest", "--cov", "--cov-report=term-missing",
                          "--cov-fail-under=85"]),
]

for name, command in STEPS:
    print(f"\n=== {name} ===", flush=True)
    if subprocess.call(command) != 0:
        print(f"\n{name} FAILED")
        sys.exit(1)
print("\nALL CHECKS PASSED")

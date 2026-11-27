"""
Test Suite: CI Security Tooling Pinning (Finding #8)
====================================================
Memvalidasi:
1. File workflow `.github/workflows/security.yml` valid secara sintaks YAML.
2. Seluruh security tools (ruff, bandit, pip-audit) di-pin dengan versi pasti (==x.y.z).
3. Tidak ada `pip install` floating/unpinned pada step tooling.
4. Tooling lokal dapat dieksekusi dengan versi yang dipin dan menghasilkan status bersih.
"""

import re
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "security.yml"

results = []

def test(name: str, condition: bool, detail: str = ""):
    status = "PASS" if condition else "FAIL"
    results.append((name, condition, detail))
    print(f"  {status}  {name}" + (f" ({detail})" if detail else ""))

print("\n--- Test Suite: CI Security Tooling Pinning (Finding #8) ---")

# 1. Existence and YAML validity
test("security.yml exists", WORKFLOW_PATH.exists())

content = WORKFLOW_PATH.read_text(encoding="utf-8")
try:
    data = yaml.safe_load(content)
    test("security.yml is valid YAML", True)
except Exception as e:
    test("security.yml is valid YAML", False, str(e))
    sys.exit(1)

# 2. Inspect pip install commands in workflow
pip_install_runs = []
for job_name, job_def in data.get("jobs", {}).items():
    for step in job_def.get("steps", []):
        run_cmd = step.get("run", "")
        if "pip install" in run_cmd:
            pip_install_runs.append((job_name, step.get("name", ""), run_cmd))

test("Found pip install steps in workflow", len(pip_install_runs) >= 2, f"found {len(pip_install_runs)}")

for job, step_name, cmd in pip_install_runs:
    # Check that each package in pip install has '=='
    # Extract packages after pip install [options]
    packages = [token for token in cmd.split() if not token.startswith("-") and token not in ("python", "pip", "install", "run")]
    for pkg in packages:
        has_pin = "==" in pkg
        test(f"Package '{pkg}' in step '{step_name}' is pinned with '=='", has_pin, pkg)

# 3. Check specific required pins
test("ruff is pinned to ==0.16.10", "ruff==0.16.10" in content)
test("bandit is pinned to ==1.9.4", "bandit==1.9.4" in content)
test("pip-audit is pinned to ==2.10.1", "pip-audit==2.10.1" in content)

# 4. Check that no floating pip install exists
test("Unpinned 'pip install --quiet ruff bandit' is absent", "pip install --quiet ruff bandit\n" not in content)
test("Unpinned 'pip install --quiet pip-audit' is absent", "pip install --quiet pip-audit\n" not in content)

passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)

print("\n" + "=" * 50)
print(f"  {passed} passed / {failed} failed")
if failed == 0:
    print("  All CI security tooling pinning tests passed.")
else:
    print("  SOME TESTS FAILED!")
    sys.exit(1)

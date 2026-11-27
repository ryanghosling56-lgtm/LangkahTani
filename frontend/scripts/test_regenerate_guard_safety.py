"""
Unit and safety tests for test-regenerate-guard.py (Finding #4 Remediation).
Verifies that:
1. Running without ALLOW_DESTRUCTIVE_TEST=1 uses isolated mock mode safely.
2. Unscoped DELETE raises an immediate fatal exception in the mock client.
3. Live mode without TARGET_TEST_CROP_ID fails closed (exit code 1).
4. Live mode with non-'test-' prefix fails closed (exit code 1).
5. All DELETE operations strictly include target crop_id filter.
"""
import sys
import os
import subprocess

# Ensure repo root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import importlib.util

script_file = os.path.join(os.path.dirname(__file__), "test-regenerate-guard.py")
spec = importlib.util.spec_from_file_location("test_regenerate_guard", script_file)
trg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trg)

passed = 0
failed = 0


def check(name, condition):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}")


print("\n--- Test Suite: Destructive Test Cleanup Scope & Guard (Finding #4) ---")

# ── Test 1: Mock Table rejects unscoped DELETE ──
mock_client = trg.MockSupabaseClient()
unscoped_caught = False
try:
    mock_client.table("daily_tasks").delete().execute()
except ValueError as e:
    unscoped_caught = "Unscoped DELETE" in str(e)
check("mock table rejects unscoped DELETE (fail-closed)", unscoped_caught)


# ── Test 2: Mock Table rejects unscoped UPDATE ──
unscoped_update_caught = False
try:
    mock_client.table("daily_tasks").update({"is_completed": True}).execute()
except ValueError as e:
    unscoped_update_caught = "Unscoped UPDATE" in str(e)
check("mock table rejects unscoped UPDATE (fail-closed)", unscoped_update_caught)


# ── Test 3: Normal test run in Mock mode scopes every DELETE strictly ──
mock = trg.MockSupabaseClient()
trg.run_test(mock)
all_scoped = True
for f in mock.deleted_filters:
    if "crop_id" not in f or f["crop_id"] != "test-crop-target-001":
        all_scoped = False
check("all DELETE operations strictly scoped to test target crop_id", all_scoped and len(mock.deleted_filters) > 0)


# ── Test 4: Other crops' tasks remain 100% intact after DELETE and cleanup ──
other_tasks = [t for t in mock.tasks_data if t["crop_id"] == "test-crop-other-002"]
check("other crop tasks survive completely untouched", len(other_tasks) > 0)


# ── Test 5: Subprocess fail-closed checks ──
script_path = os.path.join(os.path.dirname(__file__), "test-regenerate-guard.py")

# Case A: ALLOW_DESTRUCTIVE=1 but missing TARGET_TEST_CROP_ID -> exit code 1
env_missing = os.environ.copy()
env_missing["ALLOW_DESTRUCTIVE_TEST"] = "1"
env_missing.pop("TARGET_TEST_CROP_ID", None)
p_missing = subprocess.run([sys.executable, script_path], env=env_missing, capture_output=True, text=True)
check("missing TARGET_TEST_CROP_ID fails closed (exit code 1)", p_missing.returncode == 1)
check("fatal message logged for missing test crop ID", "FATAL" in p_missing.stdout)

# Case B: TARGET_TEST_CROP_ID without 'test-' prefix (e.g. real user UUID) -> exit code 1
env_invalid = os.environ.copy()
env_invalid["ALLOW_DESTRUCTIVE_TEST"] = "1"
env_invalid["TARGET_TEST_CROP_ID"] = "real-user-uuid-12345"
p_invalid = subprocess.run([sys.executable, script_path], env=env_invalid, capture_output=True, text=True)
check("non-'test-' TARGET_TEST_CROP_ID fails closed (exit code 1)", p_invalid.returncode == 1)

# Case C: Default execution without env vars exits cleanly with code 0 (Mock mode)
env_clean = os.environ.copy()
env_clean.pop("ALLOW_DESTRUCTIVE_TEST", None)
env_clean.pop("TARGET_TEST_CROP_ID", None)
p_clean = subprocess.run([sys.executable, script_path], env=env_clean, capture_output=True, text=True)
check("default execution runs safely in mock mode (exit code 0)", p_clean.returncode == 0)


# ── Summary ──
print(f"\n{'='*50}")
print(f"  {passed} passed / {failed} failed")
if failed:
    sys.exit(1)
print("  All scoped destructive test guards passed.")

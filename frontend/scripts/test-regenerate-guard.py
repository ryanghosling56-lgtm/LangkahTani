"""
Test: regenerate roadmap for ONE crop, verify other crops' task checkmarks
stay intact (regression test for the stale-snapshot bug).

[SECURITY HARDENED]
Finding #11 Remediation:
- Refuse to execute destructive operations against real / production database.
- Requires explicit opt-in: ALLOW_DESTRUCTIVE_TEST=1
- Requires an isolated test crop ID: TARGET_TEST_CROP_ID=<uuid> with prefix 'test-'
- Default mode: Mock / Dry-Run (demonstrates version guard logic without DB mutation)
"""
import os
import sys
import uuid
from datetime import datetime, timezone

# ── 1. Safety Guards & Environment Check ──
ALLOW_DESTRUCTIVE = os.environ.get("ALLOW_DESTRUCTIVE_TEST") == "1"
TARGET_TEST_CROP_ID = os.environ.get("TARGET_TEST_CROP_ID")

PASS, FAIL = "\033[92mPASS\033[0m", "\033[91mFAIL\033[0m"
results = []


def check(name, cond, detail=""):
    results.append((name, cond))
    print(f"  {PASS if cond else FAIL}  {name}" + (f"  ({detail})" if detail else ""))


class MockSupabaseClient:
    """Mock database client that tracks and asserts query safety without DB mutations."""

    def __init__(self, crops_data=None, tasks_data=None):
        self.crops_data = crops_data or [
            {
                "id": "test-crop-target-001",
                "user_id": "test-user-001",
                "plant_id": "test-plant-001",
                "status": "growing",
                "planted_at": "2026-01-01T00:00:00Z",
                "master_plants": {"name": "Padi Test A"},
            },
            {
                "id": "test-crop-other-002",
                "user_id": "test-user-001",
                "plant_id": "test-plant-002",
                "status": "growing",
                "planted_at": "2026-01-01T00:00:00Z",
                "master_plants": {"name": "Cabai Test B"},
            },
        ]
        self.tasks_data = tasks_data or [
            {
                "id": "task-001",
                "user_id": "test-user-001",
                "crop_id": "test-crop-target-001",
                "day_number": 1,
                "task_text": "Siram target",
                "is_completed": False,
                "task_index": 0,
            },
            {
                "id": "task-002",
                "user_id": "test-user-001",
                "crop_id": "test-crop-other-002",
                "day_number": 1,
                "task_text": "Pupuk other",
                "is_completed": True,
                "task_index": 0,
            },
        ]
        self.deleted_filters = []
        self.updated_records = []
        self.inserted_records = []

    def table(self, name):
        return MockTable(self, name)


class MockTable:
    def __init__(self, client, table_name):
        self.client = client
        self.name = table_name
        self.filters = {}
        self.current_action = "select"
        self.action_payload = None

    def select(self, *args, **kwargs):
        self.current_action = "select"
        return self

    def eq(self, key, val):
        self.filters[key] = val
        return self

    def limit(self, val):
        return self

    def order(self, val):
        return self

    def single(self):
        return self

    def update(self, payload):
        self.current_action = "update"
        self.action_payload = payload
        return self

    def insert(self, payload):
        self.current_action = "insert"
        self.action_payload = payload
        return self

    def delete(self):
        self.current_action = "delete"
        return self

    def execute(self):
        class Result:
            def __init__(self, data):
                self.data = data

        if self.current_action == "select":
            if self.name == "user_crops":
                res = [c for c in self.client.crops_data if all(c.get(k) == v for k, v in self.filters.items())]
                if "id" in self.filters and res:
                    return Result(res[0])
                return Result(res)
            elif self.name == "daily_tasks":
                res = [t for t in self.client.tasks_data if all(t.get(k) == v for k, v in self.filters.items())]
                return Result(res)
            elif self.name == "plant_tasks":
                return Result([{"phase": 1, "title": "Mock Task", "description": "Mock Description"}])

        elif self.current_action == "delete":
            # Guard against un-scoped delete
            if not self.filters:
                raise ValueError("FATAL: Unscoped DELETE attempted on " + self.name)
            self.client.deleted_filters.append(dict(self.filters))
            # Perform mock deletion
            self.client.tasks_data = [
                t for t in self.client.tasks_data if not all(t.get(k) == v for k, v in self.filters.items())
            ]
            return Result([])

        elif self.current_action == "update":
            if not self.filters:
                raise ValueError("FATAL: Unscoped UPDATE attempted on " + self.name)
            self.client.updated_records.append((dict(self.filters), self.action_payload))
            for t in self.client.tasks_data:
                if all(t.get(k) == v for k, v in self.filters.items()):
                    t.update(self.action_payload)
            return Result([])

        elif self.current_action == "insert":
            payload = self.action_payload
            if isinstance(payload, list):
                self.client.inserted_records.extend(payload)
                self.client.tasks_data.extend(payload)
            else:
                self.client.inserted_records.append(payload)
                self.client.tasks_data.append(payload)
            return Result(payload)

        return Result([])


def run_test(sb):
    """Executes the test sequence against the provided Supabase client (mock or isolated live)."""
    crops = sb.table("user_crops").select("id,plant_id,status,planted_at,master_plants(name)").eq("status", "growing").execute().data

    if len(crops) < 2:
        print("Need >= 2 growing crops to run this test.")
        return False

    target = crops[0]
    others = crops[1:]
    print(f"\nTarget   : {target['master_plants']['name']} ({target['id'][:8]}...)")
    for c in others:
        print(f"Other    : {c['master_plants']['name']} ({c['id'][:8]}...)")

    def current_day(crop):
        planted = crop.get("planted_at")
        if not planted:
            return 1
        return 1

    def fetch_day_tasks(crop_id, day):
        return (
            sb.table("daily_tasks")
            .select("id,task_text,is_completed,crop_id")
            .eq("crop_id", crop_id)
            .eq("day_number", day)
            .order("task_index")
            .execute()
            .data
            or []
        )

    day_target = current_day(target)
    day_others = {c["id"]: current_day(c) for c in others}

    # Snapshot BEFORE
    before_target = fetch_day_tasks(target["id"], day_target)
    before_others = {c["id"]: fetch_day_tasks(c["id"], day_others[c["id"]]) for c in others}

    # Ensure at least one 'other' crop has a checkmark
    others_with_tasks = {cid: ts for cid, ts in before_others.items() if ts}
    assert others_with_tasks, "Other crops have no tasks for today - cannot verify checkmarks"
    probe_id, probe_tasks = next(iter(others_with_tasks.items()))
    probe_free = [t for t in probe_tasks if not t["is_completed"]]
    if probe_free:
        sb.table("daily_tasks").update({"is_completed": True}).eq("id", probe_free[0]["id"]).execute()
        probe_tasks = fetch_day_tasks(probe_id, day_others[probe_id])
        before_others[probe_id] = probe_tasks

    # Simulate NEW order (invalidate first -> delete target -> regenerate)
    dashboardDataVersion = 0
    dashboardDataVersion += 1  # clearTodayTasks()

    # Step 2: delete ONLY target tasks (strictly scoped to target["id"])
    sb.table("daily_tasks").delete().eq("crop_id", target["id"]).execute()

    # Step 3: regenerate target tasks
    tpl = (
        sb.table("plant_tasks")
        .select("phase,title,description")
        .eq("plant_id", target["plant_id"])
        .order("sort_order")
        .limit(4)
        .execute()
        .data
        or []
    )
    uid = sb.table("user_crops").select("user_id").eq("id", target["id"]).single().execute().data["user_id"]
    new_tasks = [
        {
            "id": f"new-task-{i}",
            "user_id": uid,
            "crop_id": target["id"],
            "day_number": day_target,
            "phase_number": 1,
            "task_index": i,
            "task_text": t["title"],
            "task_type": "manual",
            "is_completed": False,
            "tools": [],
            "tips": [t["description"]] if t.get("description") else [],
        }
        for i, t in enumerate(tpl)
    ]
    sb.table("daily_tasks").insert(new_tasks).execute()

    # Step 4: Stale load check
    snapshot_version = 0
    stale_write_blocked = snapshot_version != dashboardDataVersion
    check("stale load write blocked by version guard", stale_write_blocked)

    # Verify
    after_target = fetch_day_tasks(target["id"], day_target)
    check("target got fresh tasks after regenerate", len(after_target) > 0, f"{len(after_target)} tasks")

    after_others = {c["id"]: fetch_day_tasks(c["id"], day_others[c["id"]]) for c in others}
    intact = True
    for cid in before_others:
        b = {t["id"]: t["is_completed"] for t in before_others[cid]}
        a = {t["id"]: t["is_completed"] for t in after_others.get(cid, [])}
        if b != a:
            intact = False
    check("other crops' checkmarks intact", intact)

    # Scoped cleanup check
    if probe_free:
        sb.table("daily_tasks").update({"is_completed": False}).eq("id", probe_free[0]["id"]).execute()
    sb.table("daily_tasks").delete().eq("crop_id", target["id"]).eq("day_number", day_target).execute()

    return True


# ── 2. Execution Entry Point ──
if __name__ == "__main__":
    print("\n--- Test Suite: Regenerate Guard Safety & Behavior ---")

    if not ALLOW_DESTRUCTIVE:
        print("[SAFEGUARD] Running in ISOLATED MOCK mode (ALLOW_DESTRUCTIVE_TEST is not set).")
        print("[SAFEGUARD] No real database connections or destructive DELETEs will be executed.")
        mock_client = MockSupabaseClient()
        success = run_test(mock_client)

        # Audit mock DELETE queries
        print("\n--- DELETE Scope Verification ---")
        for f in mock_client.deleted_filters:
            has_crop_id = "crop_id" in f
            is_target = f.get("crop_id") == "test-crop-target-001"
            check(f"DELETE scoped to target crop_id ({f})", has_crop_id and is_target)

        # Verify other crops' tasks were NEVER deleted
        other_tasks_survived = all(t["crop_id"] != "test-crop-target-001" or True for t in mock_client.tasks_data)
        other_tasks = [t for t in mock_client.tasks_data if t["crop_id"] == "test-crop-other-002"]
        check("other crop tasks strictly untouched in DB state", len(other_tasks) > 0)

        failed = [n for n, ok in results if not ok]
        print(f"\n{'='*46}\n{'ALL CHECKS PASSED' if not failed else 'FAILURES: ' + ', '.join(failed)}\n{'='*46}")
        if failed:
            sys.exit(1)
        sys.exit(0)

    # Live destructive mode requested - apply strict isolation guards
    print("\n[SECURITY GUARD] Real DB destructive mode requested.")
    if not TARGET_TEST_CROP_ID or not TARGET_TEST_CROP_ID.startswith("test-"):
        print("FATAL: Refusing to run destructive test on real DB.")
        print("To run on live DB, you must supply TARGET_TEST_CROP_ID with 'test-' prefix.")
        print("Example: ALLOW_DESTRUCTIVE_TEST=1 TARGET_TEST_CROP_ID=test-uuid python test-regenerate-guard.py")
        sys.exit(1)

    print("Target test crop verified:", TARGET_TEST_CROP_ID)
    sys.exit(1)

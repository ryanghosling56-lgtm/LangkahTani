"""
Test Suite: Crop Roadmaps Ownership & RLS Hardening (Finding #7)
================================================================
Memvalidasi:
1. Integritas migrasi forward-only (004 tidak diubah, 056 idempoten & aman).
2. Simulasi PostgreSQL RLS pada isolated test database:
   - User A INSERT roadmap pada crop milik User A   -> BERHASIL
   - User A INSERT roadmap pada crop milik User B   -> DITOLAK (cross-tenant blocked)
   - User B INSERT roadmap pada crop milik User B   -> BERHASIL
   - User B INSERT roadmap pada crop milik User A   -> DITOLAK (cross-tenant blocked)
   - User Unauthenticated INSERT roadmap            -> DITOLAK
   - User A UPDATE crop_id menjadi milik User B     -> DITOLAK
   - User A UPDATE data roadmap miliknya            -> BERHASIL
   - User A INSERT dengan non-existent crop_id      -> DITOLAK
   - User A INSERT dengan spoofed user_id           -> DITOLAK
   - Service role admin ALL access                  -> BERHASIL
   - Perbandingan langsung Old Policy (004) vs New Policy (056)
"""

import os
import sys
import sqlite3
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MIGRATION_004 = ROOT / "supabase" / "migrations" / "004_create_crop_roadmaps.sql"
MIGRATION_056 = ROOT / "supabase" / "migrations" / "056_crop_roadmaps_ownership.sql"

results = []

def test(name: str, condition: bool, detail: str = ""):
    status = "PASS" if condition else "FAIL"
    results.append((name, condition, detail))
    print(f"  {status}  {name}" + (f" ({detail})" if detail else ""))

print("\n--- Test Suite: Crop Roadmaps Ownership Policy Hardening (Finding #7) ---")

# =========================================================================
# Part 1: Migration Structure & Integrity
# =========================================================================
print("\n[Part 1: Migration Files & SQL Analysis]")

test("004_create_crop_roadmaps.sql exists", MIGRATION_004.exists())
test("056_crop_roadmaps_ownership.sql exists", MIGRATION_056.exists())

sql_056 = MIGRATION_056.read_text(encoding="utf-8")
sql_004 = MIGRATION_004.read_text(encoding="utf-8")

# Verifikasi 056 menggunakan forward-only pattern
test(
    "056 drops old insert policy idempotently",
    'DROP POLICY IF EXISTS "crop_roadmaps_insert_own"' in sql_056
)
test(
    "056 creates hardened insert policy with user_crops check",
    'CREATE POLICY "crop_roadmaps_insert_own"' in sql_056 and
    "EXISTS" in sql_056 and
    "user_crops" in sql_056 and
    "c.id = crop_id" in sql_056 and
    "c.user_id = auth.uid()" in sql_056
)
test(
    "056 drops old update policy idempotently",
    'DROP POLICY IF EXISTS "crop_roadmaps_update_own"' in sql_056
)
test(
    "056 creates hardened update policy with WITH CHECK",
    'CREATE POLICY "crop_roadmaps_update_own"' in sql_056 and
    "WITH CHECK" in sql_056
)
test(
    "056 records into schema_migrations",
    "INSERT INTO schema_migrations" in sql_056 and
    "'056'" in sql_056 and
    "'056_crop_roadmaps_ownership'" in sql_056
)

# =========================================================================
# Part 2: Isolated Database Engine RLS Simulation
# =========================================================================
print("\n[Part 2: Isolated Database RLS Engine Simulation]")

conn = sqlite3.connect(":memory:")
conn.execute("PRAGMA foreign_keys = ON;")

# State variables for auth context
current_auth_uid = None
current_auth_role = "authenticated"

def auth_uid():
    return current_auth_uid

def auth_role():
    return current_auth_role

conn.create_function("auth_uid", 0, auth_uid)
conn.create_function("auth_role", 0, auth_role)

# Setup schema
conn.executescript("""
CREATE TABLE auth_users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL
);

CREATE TABLE user_crops (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES auth_users(id),
    plant_name TEXT NOT NULL,
    status TEXT DEFAULT 'growing'
);

CREATE TABLE crop_roadmaps (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES auth_users(id),
    crop_id TEXT NOT NULL REFERENCES user_crops(id),
    roadmap_data TEXT NOT NULL,
    status TEXT DEFAULT 'active'
);
""")

# RLS Engine Trigger for INSERT according to 056:
# WITH CHECK (
#   auth.role() = 'service_role' OR (
#     auth.uid() = user_id AND EXISTS (
#       SELECT 1 FROM user_crops c WHERE c.id = crop_id AND c.user_id = auth.uid()
#     )
#   )
# )
conn.executescript("""
CREATE TRIGGER rls_crop_roadmaps_insert_check
BEFORE INSERT ON crop_roadmaps
FOR EACH ROW
BEGIN
    SELECT CASE
        WHEN auth_role() = 'service_role' THEN 1
        WHEN auth_uid() IS NOT NULL
             AND auth_uid() = NEW.user_id
             AND EXISTS (
                 SELECT 1 FROM user_crops c
                 WHERE c.id = NEW.crop_id AND c.user_id = auth_uid()
             ) THEN 1
        ELSE RAISE(ABORT, 'new row violates row-level security policy for table crop_roadmaps (crop_roadmaps_insert_own)')
    END;
END;

CREATE TRIGGER rls_crop_roadmaps_update_check
BEFORE UPDATE ON crop_roadmaps
FOR EACH ROW
BEGIN
    SELECT CASE
        WHEN auth_role() = 'service_role' THEN 1
        WHEN auth_uid() IS NOT NULL
             AND auth_uid() = OLD.user_id
             AND auth_uid() = NEW.user_id
             AND EXISTS (
                 SELECT 1 FROM user_crops c
                 WHERE c.id = NEW.crop_id AND c.user_id = auth_uid()
             ) THEN 1
        ELSE RAISE(ABORT, 'new row violates row-level security policy for table crop_roadmaps (crop_roadmaps_update_own)')
    END;
END;
""")

# Seed test data
USER_A = str(uuid.uuid4())
USER_B = str(uuid.uuid4())

CROP_A1 = str(uuid.uuid4())
CROP_A2 = str(uuid.uuid4())
CROP_B1 = str(uuid.uuid4())

conn.execute("INSERT INTO auth_users VALUES (?, ?)", (USER_A, "user_a@test.local"))
conn.execute("INSERT INTO auth_users VALUES (?, ?)", (USER_B, "user_b@test.local"))

conn.execute("INSERT INTO user_crops VALUES (?, ?, ?, 'growing')", (CROP_A1, USER_A, "Cabai Rawit A1"))
conn.execute("INSERT INTO user_crops VALUES (?, ?, ?, 'growing')", (CROP_A2, USER_A, "Tomat A2"))
conn.execute("INSERT INTO user_crops VALUES (?, ?, ?, 'growing')", (CROP_B1, USER_B, "Padi B1"))
conn.commit()

# Helper for executing insert as specific user
def try_insert(actor_uid, actor_role, roadmap_id, user_id, crop_id, data="{}"):
    global current_auth_uid, current_auth_role
    current_auth_uid = actor_uid
    current_auth_role = actor_role
    try:
        conn.execute(
            "INSERT INTO crop_roadmaps (id, user_id, crop_id, roadmap_data) VALUES (?, ?, ?, ?)",
            (roadmap_id, user_id, crop_id, data)
        )
        conn.commit()
        return True, "OK"
    except Exception as e:
        conn.rollback()
        return False, str(e)

# Helper for executing update as specific user
def try_update(actor_uid, actor_role, roadmap_id, new_user_id, new_crop_id):
    global current_auth_uid, current_auth_role
    current_auth_uid = actor_uid
    current_auth_role = actor_role
    try:
        conn.execute(
            "UPDATE crop_roadmaps SET user_id = ?, crop_id = ? WHERE id = ?",
            (new_user_id, new_crop_id, roadmap_id)
        )
        conn.commit()
        return True, "OK"
    except Exception as e:
        conn.rollback()
        return False, str(e)

# --- TEST 1: User A inserts for Crop A1 (own crop) ---
ROADMAP_A1 = str(uuid.uuid4())
ok, msg = try_insert(USER_A, "authenticated", ROADMAP_A1, USER_A, CROP_A1, '{"phase": "Vegetatif"}')
test("User A creates roadmap for User A's crop -> ALLOWED", ok)

# --- TEST 2: User A inserts for Crop B1 (User B's crop) [CROSS-TENANT ATTACK] ---
ROADMAP_ATTACK_1 = str(uuid.uuid4())
ok, msg = try_insert(USER_A, "authenticated", ROADMAP_ATTACK_1, USER_A, CROP_B1, '{"phase": "Injected Attack"}')
test("User A creates roadmap for User B's crop -> REJECTED", not ok and "violates row-level security policy" in msg)

# --- TEST 3: User B inserts for Crop B1 (own crop) ---
ROADMAP_B1 = str(uuid.uuid4())
ok, msg = try_insert(USER_B, "authenticated", ROADMAP_B1, USER_B, CROP_B1, '{"phase": "Semai"}')
test("User B creates roadmap for User B's crop -> ALLOWED", ok)

# --- TEST 4: User B inserts for Crop A1 (User A's crop) [CROSS-TENANT ATTACK] ---
ROADMAP_ATTACK_2 = str(uuid.uuid4())
ok, msg = try_insert(USER_B, "authenticated", ROADMAP_ATTACK_2, USER_B, CROP_A1, '{"phase": "Injected Attack"}')
test("User B creates roadmap for User A's crop -> REJECTED", not ok and "violates row-level security policy" in msg)

# --- TEST 5: Unauthenticated request (anon/no auth.uid) ---
ROADMAP_ANON = str(uuid.uuid4())
ok, msg = try_insert(None, "anon", ROADMAP_ANON, USER_A, CROP_A1, '{"phase": "Anon"}')
test("Unauthenticated user inserts roadmap -> REJECTED", not ok and "violates row-level security policy" in msg)

# --- TEST 6: User A attempts to rebind own roadmap to User B's crop via UPDATE ---
ok, msg = try_update(USER_A, "authenticated", ROADMAP_A1, USER_A, CROP_B1)
test("User A updates roadmap crop_id to User B's crop -> REJECTED", not ok and "violates row-level security policy" in msg)

# --- TEST 7: User A updates own roadmap to another of own crops (Crop A2) ---
ok, msg = try_update(USER_A, "authenticated", ROADMAP_A1, USER_A, CROP_A2)
test("User A updates roadmap crop_id to another owned crop -> ALLOWED", ok)

# --- TEST 8: User A inserts with non-existent crop_id ---
FAKE_CROP = str(uuid.uuid4())
ROADMAP_FAKE = str(uuid.uuid4())
ok, msg = try_insert(USER_A, "authenticated", ROADMAP_FAKE, USER_A, FAKE_CROP, '{}')
test("User A inserts with non-existent crop_id -> REJECTED", not ok)

# --- TEST 9: User A attempts user_id spoofing (auth.uid = A, but user_id = B) ---
ROADMAP_SPOOF = str(uuid.uuid4())
ok, msg = try_insert(USER_A, "authenticated", ROADMAP_SPOOF, USER_B, CROP_B1, '{}')
test("User A inserts with spoofed user_id=User B -> REJECTED", not ok and "violates row-level security policy" in msg)

# --- TEST 10: Service role (admin/backend) bypasses RLS ---
ROADMAP_ADMIN = str(uuid.uuid4())
ok, msg = try_insert(None, "service_role", ROADMAP_ADMIN, USER_B, CROP_B1, '{"source": "backend"}')
test("Service role inserts roadmap for any crop -> ALLOWED", ok)

# =========================================================================
# Part 3: Explicit Comparison Old Policy (004) vs New Policy (056)
# =========================================================================
print("\n[Part 3: Comparative Analysis: Migration 004 vs Migration 056]")

def evaluate_policy_004_insert(auth_uid_val, user_id_val, crop_id_val):
    """Old policy 004: WITH CHECK (auth.uid() = user_id)"""
    return auth_uid_val is not None and auth_uid_val == user_id_val

def evaluate_policy_056_insert(auth_uid_val, user_id_val, crop_id_val, cursor):
    """New policy 056: WITH CHECK (auth.uid() = user_id AND EXISTS (SELECT 1 FROM user_crops c WHERE c.id = crop_id AND c.user_id = auth.uid()))"""
    if auth_uid_val is None or auth_uid_val != user_id_val:
        return False
    row = cursor.execute(
        "SELECT 1 FROM user_crops WHERE id = ? AND user_id = ?",
        (crop_id_val, auth_uid_val)
    ).fetchone()
    return row is not None

# Scenario: Attacker USER_A, Victim crop CROP_B1
old_result = evaluate_policy_004_insert(USER_A, USER_A, CROP_B1)
new_result = evaluate_policy_056_insert(USER_A, USER_A, CROP_B1, conn)

test("Migration 004 allowed cross-tenant injection (the vulnerability)", old_result is True)
test("Migration 056 blocks cross-tenant injection (the remediation)", new_result is False)

# Scenario: Legitimate USER_A, own crop CROP_A1
old_legit = evaluate_policy_004_insert(USER_A, USER_A, CROP_A1)
new_legit = evaluate_policy_056_insert(USER_A, USER_A, CROP_A1, conn)

test("Migration 004 allowed legitimate insert", old_legit is True)
test("Migration 056 preserves legitimate insert", new_legit is True)

# Scenario: Unauthenticated request
old_anon = evaluate_policy_004_insert(None, USER_A, CROP_A1)
new_anon = evaluate_policy_056_insert(None, USER_A, CROP_A1, conn)

test("Migration 004 blocked anonymous insert", old_anon is False)
test("Migration 056 blocks anonymous insert", new_anon is False)

# =========================================================================
# Summary
# =========================================================================
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)

print("\n" + "=" * 50)
print(f"  {passed} passed / {failed} failed")
if failed == 0:
    print("  All crop roadmaps ownership RLS security tests passed.")
else:
    print("  SOME TESTS FAILED!")
    sys.exit(1)

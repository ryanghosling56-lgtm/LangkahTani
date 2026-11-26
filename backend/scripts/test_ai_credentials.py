"""Unit test AI Credentials (Tahap 4 & 5) — OFFLINE: tanpa DB, tanpa jaringan.

Jalankan: cd backend && python -X utf8 scripts/test_ai_credentials.py

Semua sentuh DB di-patch ke store in-memory (primitif _fetch_rows/_insert_row/
_update_row/_delete_row), sehingga suite ini bebas Supabase & bebas kuota.

Kasus yang dijamin:
  1. Enkripsi : key dienkripsi Fernet — plaintext TIDAK PERNAH tersimpan;
                roundtrip identik; token rusak ditolak.
  2. Masking  : semua response/listing HANYA mask `AIzaS…abcd` — plaintext
                tidak pernah muncul di response, log, atau list admin.
  3. Resolusi : active_keys() = credential aktif urut priority; korup
                dilewati; tabel belum ada/DB error -> [] (adapter fallback
                env .env — Chat AI tak pernah rusak).
  4. CRUD     : validasi nama/key, provider harus ada, rotasi key, hapus;
                error typed -> 400/404/503 di endpoint admin.
  5. Laporan  : report() -> last_used_at (sukses) / last_error ≤200 (gagal).
  6. Endpoint : GET/POST/PATCH/DELETE /api/v1/admin/ai/credentials via
                TestClient — masked, tanpa token = 401, tabel hilang = 503.
"""
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ai import credentials as cred  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


PROV_ID = "00000000-0000-0000-0000-000000000001"
KEY = "AIzaSyDummyTestKeyabcd"


# ============================================================
# A. ENKRIPSI & MASKING (murni lokal)
# ============================================================
print("\nA. Enkripsi & masking")
enc = cred.encrypt_key(KEY)
check("enkripsi: ciphertext != plaintext & plain tak ada di ciphertext",
      enc != KEY and KEY not in enc)
check("enkripsi: roundtrip decrypt identik", cred.decrypt_key(enc) == KEY)
try:
    cred.decrypt_key("token-rusak-bukan-fernet!!")
    check("token rusak ditolak InvalidToken", False, "tidak dilempar")
except Exception:
    check("token rusak ditolak InvalidToken", True)

m = cred.mask_key(KEY)
check("masking: plaintext tidak pernah ada di mask",
      KEY not in m and m.startswith("AIzaS") and m.endswith("abcd"), m)
check("masking: key pendek -> penuh bintang", cred.mask_key("abc") == "***")
check("masking: string kosong -> kosong", cred.mask_key("") == "")


# ============================================================
# B. RESOLUSI active_keys (patch _load — tanpa DB)
# ============================================================
print("\nB. Resolusi credential aktif")


def with_load(data, fn, *args, **kwargs):
    orig = cred._load
    cred._load = lambda: data  # type: ignore[assignment]
    try:
        return fn(*args, **kwargs)
    finally:
        cred._load = orig  # type: ignore[assignment]


row_1 = {"id": "id-cred-1", "provider_id": PROV_ID, "name": "utama",
         "is_active": True, "priority": 10, "created_at": "2026-01-01",
         "api_key_encrypted": cred.encrypt_key(KEY)}
row_2 = {"id": "id-cred-2", "provider_id": PROV_ID, "name": "cadangan",
         "is_active": True, "priority": 50, "created_at": "2026-01-02",
         "api_key_encrypted": cred.encrypt_key(KEY + "2")}
row_off = {"id": "id-off", "provider_id": PROV_ID, "name": "nonaktif",
           "is_active": False, "priority": 1, "created_at": "2026-01-03",
           "api_key_encrypted": cred.encrypt_key("X" * 20)}
row_bad = {"id": "id-bad", "provider_id": PROV_ID, "name": "korup",
           "is_active": True, "priority": 5, "created_at": "2026-01-04",
           "api_key_encrypted": "bukan-fernet-token"}
DATA = {"providers": [{"id": PROV_ID, "slug": "gemini"}],
        "credentials": [row_bad, row_2, row_off, row_1]}

keys = with_load(DATA, cred.active_keys, "gemini")
check("active_keys: hanya aktif, urut priority, ter-decrypt",
      [k for _, k in keys] == [KEY, KEY + "2"]
      and [i for i, _ in keys] == ["id-cred-1", "id-cred-2"],
      str([(i) for i, _ in keys]))
check("active_keys: credential korup dilewati (tanpa exception)",
      all(i != "id-bad" for i, _ in keys))
check("active_keys: provider lain -> []", with_load(DATA, cred.active_keys, "groq") == [])
check("active_keys: _load None (tabel 040 belum ada) -> [] = fallback env",
      with_load(None, cred.active_keys, "gemini") == [])

_orig_load = cred._load


def _boom():  # DB benar-benar error
    raise RuntimeError("db mati")


cred._load = _boom  # type: ignore[assignment]
try:
    r = cred.active_keys("gemini")
    check("active_keys TIDAK PERNAH melempar (error DB -> [])", r == [])
finally:
    cred._load = _orig_load  # type: ignore[assignment]


# ============================================================
# C. CRUD SERVICE (patch primitif DB ke store in-memory)
# ============================================================
print("\nC. CRUD service (store in-memory)")
store: dict = {"rows": {}, "providers": [{"id": PROV_ID, "slug": "gemini"}]}


def fake_fetch():
    return store["providers"], list(store["rows"].values())


def fake_insert(row):
    rid = str(uuid.uuid4())
    stored = {"id": rid, "created_at": "2026-09-24T00:00:00+00:00",
              "last_used_at": None, "last_error": None, **row}
    store["rows"][rid] = stored
    return stored


def fake_update(rid, patch):
    if rid not in store["rows"]:
        return []
    store["rows"][rid].update(patch)
    return [store["rows"][rid]]


def fake_delete(rid):
    return [store["rows"].pop(rid)] if rid in store["rows"] else []


def _raise_fetch():
    raise RuntimeError("PGRST205 table ai_credentials missing")


def patch_prims(fn, *args, fetch=fake_fetch, **kwargs):
    orig = (cred._fetch_rows, cred._insert_row, cred._update_row, cred._delete_row)
    cred._fetch_rows, cred._insert_row = fetch, fake_insert  # type: ignore[assignment]
    cred._update_row, cred._delete_row = fake_update, fake_delete  # type: ignore[assignment]
    cred.invalidate_cache()
    try:
        return fn(*args, **kwargs)
    finally:
        (cred._fetch_rows, cred._insert_row,
         cred._update_row, cred._delete_row) = orig
        cred.invalidate_cache()


# --- list_masked saat tabel ada ---
rows, ok = patch_prims(cred.list_masked)
check("list_masked: table_ok True (belum ada isinya)", ok and rows == [])
dump = json.dumps(rows)
check("list_masked: bentuk result aman tanpa plaintext", KEY not in dump)

# --- create valid ---
created = patch_prims(
    cred.create_credential,
    provider_id=PROV_ID, name="Gemini utama", api_key=KEY,
    project_id="proj-1", priority=10, is_active=True,
)
check("create: response MASKED — plaintext tak pernah keluar",
      created["key_masked"].startswith("AIzaS") and KEY not in json.dumps(created),
      created["key_masked"])
stored = list(store["rows"].values())[0]
check("create: DB simpan CIPHERTEXT (bukan key mentah)",
      stored["api_key_encrypted"] != KEY
      and KEY not in stored["api_key_encrypted"]
      and cred.decrypt_key(stored["api_key_encrypted"]) == KEY)
check("create: metadata lengkap (name/project/priority/aktif)",
      stored["name"] == "Gemini utama" and stored["project_id"] == "proj-1"
      and stored["priority"] == 10 and stored["is_active"] is True)

rows, ok = patch_prims(cred.list_masked)
check("list_masked: 1 baris ter-mask, field lengkap untuk admin",
      ok and len(rows) == 1 and rows[0]["key_masked"].endswith("abcd")
      and rows[0]["provider_slug"] == "gemini"
      and "last_used_at" in rows[0] and "last_error" in rows[0],
      rows[0]["key_masked"] if rows else "kosong")
check("list_masked: plaintext TIDAK ada di seluruh result",
      KEY not in json.dumps(rows))

# --- create: error validasi ---
try:
    patch_prims(cred.create_credential,
                provider_id=str(uuid.uuid4()), name="x", api_key=KEY)
    check("create: provider tak dikenal -> LookupError (404)", False)
except LookupError:
    check("create: provider tak dikenal -> LookupError (404)", True)

try:
    patch_prims(cred.create_credential,
                provider_id=PROV_ID, name="x", api_key="abc")
    check("create: key pendek -> ValueError (400)", False)
except ValueError:
    check("create: key pendek -> ValueError (400)", True)

try:
    patch_prims(cred.create_credential,
                provider_id=PROV_ID, name="", api_key=KEY)
    check("create: nama kosong -> ValueError (400)", False)
except ValueError:
    check("create: nama kosong -> ValueError (400)", True)

# --- create saat tabel belum dimigrasi ---
try:
    patch_prims(cred.create_credential,
                provider_id=PROV_ID, name="x", api_key=KEY, fetch=_raise_fetch)
    check("tabel 040 hilang -> CredentialsUnavailable (503)", False)
except cred.CredentialsUnavailable as e:
    check("tabel 040 hilang -> CredentialsUnavailable (503)",
          "040" in str(e), str(e)[:60])

rows, ok = patch_prims(cred.list_masked, fetch=_raise_fetch)
check("tabel 040 hilang -> list_masked ([], table_ok=False)",
      ok is False and rows == [])

# --- update / rotasi key ---
cid = stored["id"]
patched = patch_prims(cred.update_credential, cid, name="Nama Baru")
check("update: nama berubah, key TIDAK dirotasi bila api_key None",
      patched["name"] == "Nama Baru"
      and cred.decrypt_key(store["rows"][cid]["api_key_encrypted"]) == KEY)

patched = patch_prims(cred.update_credential, cid, api_key=KEY + "XYZ")
check("update ROTASI: key baru ter-enkripsi di DB",
      cred.decrypt_key(store["rows"][cid]["api_key_encrypted"]) == KEY + "XYZ"
      and KEY + "XYZ" not in json.dumps(patched)
      and patched["key_masked"] == cred.mask_key(KEY + "XYZ")
      and patched["key_masked"].endswith("dXYZ"),
      patched["key_masked"])

try:
    patch_prims(cred.update_credential, cid)
    check("update tanpa field -> ValueError (400)", False)
except ValueError:
    check("update tanpa field -> ValueError (400)", True)

try:
    patch_prims(cred.update_credential, str(uuid.uuid4()), name="ghost")
    check("update id tak dikenal -> LookupError (404)", False)
except LookupError:
    check("update id tak dikenal -> LookupError (404)", True)

# --- delete ---
patch_prims(cred.delete_credential, cid)
check("delete: baris hilang dari store", cid not in store["rows"])
try:
    patch_prims(cred.delete_credential, cid)
    check("delete dua kali -> LookupError (404)", False)
except LookupError:
    check("delete dua kali -> LookupError (404)", True)


# ============================================================
# D. LAPORAN last_used / last_error
# ============================================================
print("\nD. Laporan pemakaian credential")
captured: list[dict] = []
_orig_um = cred._update_many
cred._update_many = lambda patches: captured.extend(patches)  # type: ignore[assignment]
try:
    cred.report(["id-A"], True, None, _sync=True)
    cred.report(["id-A", "id-B"], False, "e" * 300, _sync=True)
    cred.report([], False, "err", _sync=True)
finally:
    cred._update_many = _orig_um  # type: ignore[assignment]

check("sukses: patch berisi last_used_at, TANPA last_error",
      len(captured) >= 1 and captured[0].get("last_used_at")
      and "last_error" not in captured[0])
check("gagal: last_error dipotong maks 200 char",
      len(captured) == 3
      and captured[1].get("last_error") == "e" * 200
      and captured[2].get("last_error") == "e" * 200)
check("id kosong -> tanpa query (chat tak tertahan)", len(captured) == 3)


# ============================================================
# E. ENDPOINT ADMIN (TestClient — auth + masking + status code)
# ============================================================
print("\nE. Endpoint admin /api/v1/admin/ai/credentials")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.routers import admin_ai  # noqa: E402

# E1. Tanpa token -> 401 (tanpa menyentuh DB)
app_plain = FastAPI()
app_plain.include_router(admin_ai.router)
c_plain = TestClient(app_plain)
r = c_plain.get("/api/v1/admin/ai/credentials")
check("tanpa token -> 401", r.status_code == 401, str(r.status_code))

# E2. Dengan stub admin + primitif DB patched
app = FastAPI()
app.include_router(admin_ai.router)
app.dependency_overrides[admin_ai.get_admin_user] = lambda: {"role": "admin"}
client = TestClient(app)

orig = (cred._fetch_rows, cred._insert_row, cred._update_row, cred._delete_row)
cred._fetch_rows, cred._insert_row = fake_fetch, fake_insert  # type: ignore[assignment]
cred._update_row, cred._delete_row = fake_update, fake_delete  # type: ignore[assignment]
cred.invalidate_cache()
try:
    r = client.get("/api/v1/admin/ai/credentials")
    b = r.json()
    check("GET: 200, migrasi_pending False, data list",
          r.status_code == 200 and b["migrasi_pending"] is False
          and isinstance(b["data"], list),
          f"n={len(b['data'])}")

    r = client.post("/api/v1/admin/ai/credentials", json={
        "provider_id": PROV_ID, "name": "Kredensial Endpoint",
        "api_key": KEY, "project_id": "p", "priority": 10, "is_active": True,
    })
    check("POST: 200 & response MASKED (plaintext tak pernah di body)",
          r.status_code == 200 and KEY not in r.text
          and r.json()["data"]["key_masked"].startswith("AIzaS"),
          r.json()["data"]["key_masked"] if r.status_code == 200 else r.text[:120])
    cid = r.json()["data"]["id"]
    check("POST: DB menyimpan ciphertext", KEY not in store["rows"][cid]["api_key_encrypted"])

    r = client.post("/api/v1/admin/ai/credentials", json={
        "provider_id": str(uuid.uuid4()), "name": "x", "api_key": KEY,
    })
    check("POST provider tak dikenal -> 404", r.status_code == 404, str(r.status_code))

    r = client.post("/api/v1/admin/ai/credentials", json={
        "provider_id": PROV_ID, "name": "x", "api_key": "abc",
    })
    check("POST key pendek -> 422 (validasi Pydantic)", r.status_code == 422, str(r.status_code))

    r = client.patch(f"/api/v1/admin/ai/credentials/{cid}", json={"is_active": False})
    check("PATCH: nonaktifkan credential", r.status_code == 200
          and r.json()["data"]["is_active"] is False)

    r = client.get("/api/v1/admin/ai/credentials", params={"provider_id": PROV_ID})
    check("GET filter provider: 1 baris masked", r.status_code == 200
          and len(r.json()["data"]) == 1 and KEY not in r.text)

    r = client.delete(f"/api/v1/admin/ai/credentials/{cid}")
    check("DELETE: success True", r.status_code == 200 and r.json().get("success") is True)
    r = client.delete(f"/api/v1/admin/ai/credentials/{cid}")
    check("DELETE dua kali -> 404", r.status_code == 404, str(r.status_code))

    # E3. Tabel belum dimigrasi
    cred._fetch_rows = _raise_fetch  # type: ignore[assignment]
    cred.invalidate_cache()
    r = client.get("/api/v1/admin/ai/credentials")
    check("tabel hilang: GET -> 200 + migrasi_pending True",
          r.status_code == 200 and r.json()["migrasi_pending"] is True)
    r = client.post("/api/v1/admin/ai/credentials", json={
        "provider_id": PROV_ID, "name": "x", "api_key": KEY,
    })
    check("tabel hilang: POST -> 503 + pesan migrasi 040",
          r.status_code == 503 and "040" in r.json().get("detail", ""),
          f"{r.status_code} {r.json().get('detail', '')[:70]}")
finally:
    (cred._fetch_rows, cred._insert_row,
     cred._update_row, cred._delete_row) = orig
    cred.invalidate_cache()


# ============================================================
# Ringkasan
# ============================================================
total = len(results)
passed = sum(1 for _, ok, _ in results if ok)
failed = total - passed
print("\n" + "=" * 60)
print(f"HASIL: {passed}/{total} PASS" + (f", {failed} FAIL" if failed else ""))
print("=" * 60)
sys.exit(0 if failed == 0 else 1)

"""Unit test Credential Registry env-first (offline: tanpa DB, tanpa jaringan).

Jalankan: cd backend && python -X utf8 scripts/test_ai_credential_registry.py

Kasus yang dijamin:
  1. Bootstrap env credential  : idempotent (dedup fingerprint), TIDAK
     menyimpan nilai key di DB (hanya nama var), nama/priority bawaan.
  2. Seleksi terpadu           : environment + admin dalam SATU urutan
     priority; env dibaca dari .env saat request; env kosong -> admin
     tetap kandidat; cooldown melewati kedua source.
  3. Guard credential env      : rotasi key & hapus via Admin DITOLAK;
     atur status/priority BOLEH.
  4. Masking                   : env row tampil "env:VARNAME" (bukan nilai);
     plaintext tidak pernah ada di response; editable/deletable flag.
  5. Adapter                   : _resolve_keys_for pakai registry terpadu;
     registry kosong -> fallback env jalur lama (perilaku lama utuh).
  6. Keamanan                  : tidak ada plaintext key di bootstrap
     summary maupun payload insert.
"""
import json
import os
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ai import credentials as cred  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


KEY_ENV = "AIzaSyDummyEnvTestKey01"
KEY_ADM = "AIzaSyDummyAdmTestKey02"
PROV_G = "00000000-0000-0000-0000-00000000000a"
PROV_Q = "00000000-0000-0000-0000-00000000000b"
PROVIDERS = [{"id": PROV_G, "slug": "gemini"}, {"id": PROV_Q, "slug": "groq"}]

FP_G = cred._env_fingerprint("gemini", "GEMINI_API_KEY")
FP_Q = cred._env_fingerprint("groq", "GROQ_API_KEY")
check("fingerprint stabil & tanpa materi key",
      FP_G == cred._env_fingerprint("gemini", "GEMINI_API_KEY")
      and FP_G != FP_Q and "GEMINI" not in FP_G, FP_G[:10])


def make_store(extra_env: list[dict] | None = None):
    """Store in-memory + penghitung insert utk audit payload bootstrap."""
    rows: dict[str, dict] = {}
    inserted: list[dict] = []

    def fetch():
        return [dict(p) for p in PROVIDERS], list(rows.values())

    def insert(row: dict) -> dict:
        inserted.append(dict(row))
        rid = str(uuid.uuid4())
        stored = {"id": rid, "created_at": "2026-01-01", "last_used_at": None,
                  "last_error": None, "project_id": "", **row}
        rows[rid] = stored
        return stored

    def update(rid, patch):
        if rid not in rows:
            return []
        rows[rid].update(patch)
        # Identik produksi: mutasi lewat service selalu mem-basahi cache.
        cred.invalidate_cache()
        return [rows[rid]]

    def delete(rid):
        return [rows.pop(rid)] if rid in rows else []

    return rows, inserted, fetch, insert, update, delete


rows, inserted, fetch, insert, update, delete = make_store()
orig = (cred._load, cred._fetch_rows, cred._insert_row, cred._update_row, cred._delete_row)
cred._fetch_rows, cred._insert_row = fetch, insert  # type: ignore[assignment]
cred._update_row, cred._delete_row = update, delete  # type: ignore[assignment]
cred.invalidate_cache()

# ============================================================
# 1. BOOTSTRAP — env -> registry (tanpa nilai key)
# ============================================================
print("\n1. Bootstrap credential environment")
from app.services.ai import providers as prov_mod  # noqa: E402

# Patch resolver env DI SUMBERNYA (_ENV_REF — dipakai _env_keys_fn produksi;
# sekarang resolve key .env via ai/config, setara utk gemini/groq/openrouter)
orig_ref_gem = cred._ENV_REF["gemini"]
orig_ref_groq = cred._ENV_REF["groq"]
cred._ENV_REF["gemini"] = ("GEMINI_API_KEY", lambda: [KEY_ENV])
cred._ENV_REF["groq"] = ("GROQ_API_KEY", lambda: ["gsk_FakeGroqKey1234567890"])

s = cred.bootstrap_environment_credentials(_sync=True)
check("bootstrap: 2 credential env terdaftar (gemini+groq)",
      len(s["registered"]) == 2 and not s["errors"], str(s))
check("bootstrap: DB TIDAK menyimpan nilai key (hanya nama var)",
      inserted and all(r.get("api_key_encrypted") == "" for r in inserted)
      and {r.get("api_key_env") for r in inserted} == {"GEMINI_API_KEY", "GROQ_API_KEY"},
      str([r.get("api_key_env") for r in inserted]))
check("bootstrap: source=environment, aktif, priority 1, nama Utama",
      all(r.get("source") == "environment" and r.get("is_active")
          and r.get("priority") == 1 and r.get("name", "").endswith("Utama")
          for r in inserted))
check("bootstrap: payload insert bebas plaintext key",
      all(KEY_ENV not in json.dumps(r) and "gsk_" not in json.dumps(r) for r in inserted))

s2 = cred.bootstrap_environment_credentials(_sync=True)
check("bootstrap idempotent: run ke-2 -> semua 'sudah-terdaftar' (tanpa duplikat)",
      s2["skipped"][:2] == ["gemini:sudah-terdaftar", "groq:sudah-terdaftar"]
      and not s2["registered"] and len(inserted) == 2, str(s2))
# (openrouter:provider-tidak-ada di skipped = benar: store uji tak punya
#  provider openrouter — env ref openrouter kini terdaftar di _ENV_REF)

# ============================================================
# 2. SELEKSI TERPADU (env + admin, urut priority, cooldown, env kosong)
# ============================================================
print("\n2. Seleksi terpadu Credential Registry")
env_row = next(r for r in rows.values() if r["provider_id"] == PROV_G)
adm_row = insert({
    "provider_id": PROV_G, "name": "Gemini Backup 01", "source": "admin",
    "api_key_encrypted": cred.encrypt_key(KEY_ADM),
    "is_active": True, "priority": 2,
})
cred.invalidate_cache()  # insert langsung ke store -> basahi cache (spt produksi)
# (resolver env tetap ter-patch di _ENV_REF dari bagian 1)

got = cred.resolve_provider_credentials("gemini")
check("urutan priority: env(1) -> admin(2), nilai env dari .env saat ini",
      [i for i, _ in got] == [env_row["id"], adm_row["id"]]
      and got[0][1] == KEY_ENV and got[1][1] == KEY_ADM, str([i for i, _ in got]))

# Admin priority LEBIH KECIL dari env -> admin DIDAHULUKAN (urutan murni
# ikut priority — TIDAK ada aturan 'env selalu #1')
update(adm_row["id"], {"priority": 1})
update(env_row["id"], {"priority": 2})
got = cred.resolve_provider_credentials("gemini")
check("TIDAK hardcode env#1: admin priority lebih kecil didahulukan",
      [i for i, _ in got] == [adm_row["id"], env_row["id"]], str([i for i, _ in got]))
update(adm_row["id"], {"priority": 2})
update(env_row["id"], {"priority": 1})

# env dinonaktifkan via Admin -> admin jadi satu-satunya kandidat
update(env_row["id"], {"is_active": False})
got = cred.resolve_provider_credentials("gemini")
check("env nonaktif -> admin backup yang dipakai",
      [i for i, _ in got] == [adm_row["id"]], str([i for i, _ in got]))
update(env_row["id"], {"is_active": True})

# env kosong (var belum diset) -> env row dilewati, admin tetap jalan
# (patch resolver di _ENV_REF — di produksi inilah sumber nilai .env)
orig_ref = cred._ENV_REF["gemini"]
cred._ENV_REF["gemini"] = ("GEMINI_API_KEY", lambda: [])
got = cred.resolve_provider_credentials("gemini")
cred._ENV_REF["gemini"] = orig_ref
check("env kosong -> env row dilewati, admin tetap kandidat",
      [i for i, _ in got] == [adm_row["id"]], str([i for i, _ in got]))

# cooldown berlaku lintas source
cred._cooldown[env_row["id"]] = ("quota", time.monotonic() + 60)
got = cred.resolve_provider_credentials("gemini")
check("cooldown melewati credential env (fallback admin)",
      [i for i, _ in got] == [adm_row["id"]], str([i for i, _ in got]))
cred._cooldown.clear()

# ============================================================
# 3. GUARD credential environment via Admin
# ============================================================
print("\n3. Guard credential environment")
try:
    cred.update_credential(env_row["id"], api_key="AIzaSyBaruKey12345678")
    check("rotasi key env via Admin DITOLAK", False, "tidak melempar")
except ValueError:
    check("rotasi key env via Admin DITOLAK", True)
try:
    cred.delete_credential(env_row["id"])
    check("hapus credential env via Admin DITOLAK", False, "tidak melempar")
except ValueError:
    check("hapus credential env via Admin DITOLAK", True)
patched = cred.update_credential(env_row["id"], is_active=False)
check("atur STATUS env BOLEH (nonaktif)", patched["is_active"] is False)
patched = cred.update_credential(env_row["id"], priority=3)
check("atur PRIORITY env BOLEH", patched["priority"] == 3)
cred.update_credential(env_row["id"], is_active=True, priority=1)
# rotasi key credential admin TETAP boleh (perilaku lama utuh)
rotated = cred.update_credential(adm_row["id"], api_key=KEY_ADM + "XYZ")
check("rotasi key credential ADMIN tetap boleh",
      cred.decrypt_key(rows[adm_row["id"]]["api_key_encrypted"]) == KEY_ADM + "XYZ")

# ============================================================
# 4. MASKING & response aman
# ============================================================
print("\n4. Masking & response API")
list_rows, ok = cred.list_masked()
env_v = next(r for r in list_rows if r["source"] == "environment")
adm_v = next(r for r in list_rows if r["source"] == "admin")
check("env row tampil 'env:GEMINI_API_KEY' (bukan nilai key)",
      env_v["key_masked"] == "env:GEMINI_API_KEY" and KEY_ENV not in json.dumps(list_rows),
      env_v["key_masked"])
check("env row: editable=false & deletable=false; admin row: true",
      env_v["editable"] is False and env_v["deletable"] is False
      and adm_v["editable"] is True and adm_v["deletable"] is True)
check("response list bebas plaintext (env & admin)",
      KEY_ENV not in json.dumps(list_rows) and KEY_ADM not in json.dumps(list_rows)
      and KEY_ADM + "XYZ" not in json.dumps(list_rows))

# ============================================================
# 5. ADAPTER — registry terpadu + fallback jalur lama
# ============================================================
print("\n5. Adapter gateway")
from app.services.ai.gateway.adapters import _resolve_keys_for  # noqa: E402

keys, ids = _resolve_keys_for("gemini", cred._ENV_REF["gemini"][1])
check("_resolve_keys_for pakai registry terpadu (id credential tercatat)",
      keys[0] == KEY_ENV and ids and ids[0] == env_row["id"], f"ids={ids}")

cred._load = lambda: None  # registry tak tersedia -> jalur lama
cred.invalidate_cache()
try:
    keys2, ids2 = _resolve_keys_for("gemini", cred._ENV_REF["gemini"][1])
    check("registry kosong -> fallback env langsung (perilaku lama utuh)",
          keys2 == [KEY_ENV] and ids2 == [])
finally:
    cred._load, cred._fetch_rows, cred._insert_row = orig[0], orig[1], orig[2]  # type: ignore[assignment]
    cred._update_row, cred._delete_row = orig[3], orig[4]  # type: ignore[assignment]
    cred.invalidate_cache()
    cred._ENV_REF["gemini"] = orig_ref_gem
    cred._ENV_REF["groq"] = orig_ref_groq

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

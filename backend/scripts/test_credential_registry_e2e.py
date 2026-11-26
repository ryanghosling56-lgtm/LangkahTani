"""Testing §15 — Credential Registry env-first (22 item).

Jalankan: cd backend && python -X utf8 scripts/test_credential_registry_e2e.py

Cakupan (item §15):
  [1]  Backend startup dengan .env                      (import app + settings)
  [2]  Gemini Utama otomatis tersedia                   (registry live)
  [3]  Groq Utama otomatis tersedia                     (registry live)
  [4]  Tidak ada duplicate credential setiap startup    (bootstrap 2x -> dup=0)
  [5]  Admin dapat melihat credential environment       (GET /credentials)
  [6]  Admin tidak dapat melihat API key asli           (masked di response)
  [7]  Admin dapat menambah credential baru             (POST /credentials)
  [8]  Credential baru tersimpan source=admin           (masked row)
  [9]  Credential baru tidak mengubah .env              (hash .env stabil)
  [10] Router dapat memakai credential environment      (mock selection)
  [11] Router dapat memakai credential admin            (mock selection)
  [12] Backup dipakai ketika utama gagal                (cooldown utama)
  [13] Credential inactive tidak digunakan              (mock selection)
  [14] Capability tak sesuai tidak dipakai              (plan() image gate)
  [15] Priority bekerja sesuai konfigurasi              (mock selection)
  [16] API key tidak muncul di frontend                 (SSE chat user + response)
  [17] API key tidak muncul di log                      (scan uvicorn.log)
  [18] Existing Chat AI tetap berjalan                  (E2E live, best-effort)
  [19] Streaming/SSE tetap berjalan                     (event stream terbaca)
  [20] Image/camera analysis tetap berjalan             (plan has_image + Groq guard)
  [21] Knowledge First tetap berjalan                   (blok knowledge + sources)
  [22] Tidak ada regresi Chat AI lain                   (gateway/registry/breaker/browser)

Tanpa mengubah data credential ASLI: seleksi diuji via endpoint
test-selection (mock in-memory); hanya credential UJI (source=admin,
nama khusus) yang dibuat lalu DIHAPUS di finally.
"""
import hashlib
import inspect
import os
import sys
import time
import uuid
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BACKEND / ".env")

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
ANON_KEY = os.environ.get("SUPABASE_KEY", "") or os.environ.get("SUPABASE_ANON_KEY", "")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
BASE = "http://127.0.0.1:8000"

results: list[tuple[str, bool, str]] = []


def check(item: str, name: str, ok: bool, detail: str = "") -> bool:
    results.append((f"[{item}] {name}", bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  [{item}] {name}" + (f"  [{detail}]" if detail else ""))
    return bool(ok)


PROV_SLUG = "provtest15"
KEY_UJI = "AIzaSyDummyE2ETestKey001"


def env_file_hash() -> str:
    p = BACKEND / ".env"
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else "no-file"


def main() -> int:
    # ==============================================================
    print("\n[A] Offline — import & unit")
    # ==============================================================
    try:
        from app.config import get_settings

        s = get_settings()
        ok = bool(s.GEMINI_API_KEY) or bool(s.GROQ_API_KEY)
        check("1", "Backend startup dengan .env", ok, "settings termuat")
    except Exception as e:  # noqa: BLE001
        check("1", "Backend startup dengan .env", False, type(e).__name__)
        s = None  # type: ignore[assignment]

    from app.services.ai import credentials as cred  # noqa: E402

    FP_G = cred._env_fingerprint("gemini", "GEMINI_API_KEY")
    FP_Q = cred._env_fingerprint("groq", "GROQ_API_KEY")
    PG = "00000000-0000-0000-0000-00000000000a"
    PQ = "00000000-0000-0000-0000-00000000000b"
    PROVS = [{"id": PG, "slug": "gemini"}, {"id": PQ, "slug": "groq"}]

    def sim_selection(slug: str, rows: list[dict], cooling: list[str] | None = None) -> list[str]:
        orig = (cred._load, cred._cooling_ids)
        try:
            cred._load = lambda: {"providers": PROVS, "credentials": rows}  # type: ignore[assignment]
            cred._cooling_ids = lambda: set(cooling or [])  # type: ignore[assignment]
            return [cid for cid, _k in cred.resolve_provider_credentials(slug)]
        finally:
            cred._load, cred._cooling_ids = orig

    KEY_ENV = "AIzaSyDummyEnvTestKey01"
    KEY_ADM = "AIzaSyDummyAdmTestKey02"

    def env_row(cid: str = "env-g", prio: int = 1, active: bool = True) -> dict:
        return {
            "id": cid, "provider_id": PG, "name": "Gemini Utama",
            "source": "environment", "api_key_env": "GEMINI_API_KEY",
            "env_fingerprint": FP_G, "priority": prio, "is_active": active,
            "api_key_encrypted": "",
        }

    def adm_row(cid: str = "adm-1", prio: int = 2, active: bool = True) -> dict:
        return {
            "id": cid, "provider_id": PG, "name": f"Gemini Backup {cid[-1].upper()}",
            "source": "admin", "api_key_encrypted": cred.encrypt_key(KEY_ADM),
            "priority": prio, "is_active": active,
        }

    # [10] env dipakai
    try:
        orig_fn = cred._ENV_REF["gemini"][1]
        cred._ENV_REF["gemini"] = ("GEMINI_API_KEY", lambda: [KEY_ENV])
        sel = sim_selection("gemini", [env_row()])
        cred._ENV_REF["gemini"] = ("GEMINI_API_KEY", orig_fn)
        check("10", "Router memakai credential environment", sel == ["env-g"], str(sel))
    except Exception as e:  # noqa: BLE001
        check("10", "Router memakai credential environment", False, type(e).__name__)

    # [11] admin dipakai
    try:
        sel = sim_selection("gemini", [env_row(prio=9), adm_row("adm-1", 2)])
        check("11", "Router memakai credential admin", sel == ["adm-1", "env-g"], str(sel))
    except Exception as e:  # noqa: BLE001
        check("11", "Router memakai credential admin", False, type(e).__name__)

    # [12] backup saat utama gagal (cooldown)
    try:
        sel = sim_selection(
            "gemini", [env_row("env-g", 1), adm_row("adm-1", 2)], cooling=["env-g"]
        )
        check("12", "Backup dipakai ketika utama gagal", sel == ["adm-1"], str(sel))
    except Exception as e:  # noqa: BLE001
        check("12", "Backup dipakai ketika utama gagal", False, type(e).__name__)

    # [13] inactive tidak dipakai
    try:
        sel = sim_selection("gemini", [env_row("env-g", 1, False), adm_row("adm-1", 2)])
        check("13", "Credential inactive tidak digunakan", sel == ["adm-1"], str(sel))
    except Exception as e:  # noqa: BLE001
        check("13", "Credential inactive tidak digunakan", False, type(e).__name__)

    # [15] priority
    try:
        sel = sim_selection(
            "gemini",
            [env_row("env-g", 3), adm_row("adm-b", 2), adm_row("adm-a", 1)],
        )
        check("15", "Priority bekerja sesuai konfigurasi",
              sel == ["adm-a", "adm-b", "env-g"], str(sel))
    except Exception as e:  # noqa: BLE001
        check("15", "Priority bekerja sesuai konfigurasi", False, type(e).__name__)

    # [14] capability image (plan gate)
    try:
        from app.services.ai.gateway.gateway import AIGateway

        gw = AIGateway.__new__(AIGateway)

        class _Cap:
            def __init__(self, img, stream):
                self.image = img
                self.streaming = stream

        class _Prov:
            def __init__(self, slug, img, stream=True):
                self.slug = slug
                self.capabilities = _Cap(img, stream)

            def is_available(self):
                return True

        class _Reg:
            def __init__(self, provs):
                self._p = provs

            def list(self):
                return self._p

        class _Br:
            def is_open(self, slug):
                return False

        gw._registry = _Reg([_Prov("groq", False), _Prov("gemini", True)])
        gw.registry = gw._registry
        gw._breaker = _Br()
        gw.breaker = gw._breaker
        gw._vision_available = lambda: True  # vision gemini aktif di registry
        pi = gw.plan(has_image=True, mode="otomatis", question="foto tanaman")
        ok = pi.provider == "gemini" and "groq" not in pi.fallback_chain
        check("14", "Capability tidak sesuai tidak dipakai (image gate)", ok,
              f"img={pi.provider} chain={pi.fallback_chain}")
    except Exception as e:  # noqa: BLE001
        check("14", "Capability tidak sesuai tidak dipakai (image gate)", False, type(e).__name__)

    # [21] Knowledge First
    try:
        from app.services.ai.knowledge import build_knowledge_context

        src = inspect.getsource(build_knowledge_context)
        check("21", "Knowledge First tetap berjalan (context + sources)",
              "INFORMASI DARI PENGETAHUAN LANGKAHTANI" in src and "sources" in src)
    except Exception as e:  # noqa: BLE001
        check("21", "Knowledge First tetap berjalan (context + sources)", False, type(e).__name__)

    # [20] Groq vision guard + reuse analisis gemini
    try:
        from app.services.ai.gateway.adapters import GroqProvider

        src = inspect.getsource(GroqProvider.stream)
        check("20", "Image/camera analysis tetap berjalan (guard + reuse)",
              "tidak mendukung vision" in src)
    except Exception as e:  # noqa: BLE001
        check("20", "Image/camera analysis tetap berjalan (guard + reuse)", False, type(e).__name__)

    if not SUPABASE_URL or not SERVICE_KEY:
        print("\n(B)–(C) dilewati: env Supabase tidak lengkap.")
        return _finish()

    # ==============================================================
    print("\n[B] API live — registry, admin, bootstrap")
    # ==============================================================
    import requests

    from supabase import create_client

    admin_sb = create_client(SUPABASE_URL, SERVICE_KEY)
    env_hash_1 = env_file_hash()

    # login admin uji — email UNIK per run (pola test browser yang terbukti)
    email = f"regtest15-{uuid.uuid4().hex[:8]}@example.com"
    password = "RegTest15!x"
    uid = None
    token = None
    try:
        # Buat user via ADMIN API — deterministik, tanpa email konfirmasi.
        cu = admin_sb.auth.admin.create_user({
            "email": email, "password": password, "email_confirm": True,
        })
        # UserResponse(user=User(id=...)) — akses .user.id (bukan .id)
        uid = None
        for path in (
            lambda: cu.user.id,
            lambda: cu.id,
            lambda: cu["user"]["id"],
            lambda: cu["id"],
        ):
            try:
                uid = path()
                break
            except Exception:  # noqa: BLE001
                continue
        if uid:
            # Set role + VERIFY (profil dari trigger bisa telat) — retry ±6 dtk
            role_ok = False
            for _ in range(12):
                try:
                    admin_sb.table("user_profiles").update({"role": "admin"}).eq(
                        "user_id", uid
                    ).execute()
                    pr = admin_sb.table("user_profiles").select("role").eq(
                        "user_id", uid
                    ).maybe_single().execute()
                    if (pr.data or {}).get("role") in ("admin", "super_admin"):
                        role_ok = True
                        break
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(0.5)
            if not role_ok:
                print("  (peringatan: role admin belum terverifikasi di user_profiles)")
        sess = create_client(SUPABASE_URL, ANON_KEY).auth.sign_in_with_password(
            {"email": email, "password": password}
        )
        token = sess.session.access_token if sess.session else None
    except Exception as e:  # noqa: BLE001
        print(f"  (login admin uji gagal: {type(e).__name__}: {str(e)[:120]})")
    if not token:
        print("  (B)–(C) API dilewati: token admin uji tidak tersedia.")
        return _finish(env_hash_1, uid)

    H = {"Authorization": f"Bearer {token}"}

    # [2][3][5][6] registry live via API
    try:
        r = requests.get(f"{BASE}/api/v1/admin/ai/credentials", headers=H, timeout=15)
        rows = r.json().get("data") or []
        envs = [x for x in rows if x.get("source") == "environment"]
        gem = [x for x in envs if x.get("provider_slug") == "gemini"]
        gro = [x for x in envs if x.get("provider_slug") == "groq"]
        check("2", "Gemini Utama otomatis tersedia", bool(gem), gem[0].get("name") if gem else "")
        check("3", "Groq Utama otomatis tersedia", bool(gro), gro[0].get("name") if gro else "")
        check("5", "Admin dapat melihat credential environment", len(envs) >= 2, f"{len(envs)} env row")
        masked_all = all(
            (x.get("source") == "environment" and (x.get("key_masked") or "").startswith("env:"))
            or (x.get("key_masked") and "AIza" not in x.get("key_masked", "") or (x.get("key_masked") or "").count("…") == 1)
            for x in rows
        ) if rows else False
        no_plain = all(KEY_UJI not in str(x) for x in rows) and all(
            "AIzaSy" not in (x.get("key_masked") or "") for x in rows
        )
        check("6", "Admin tidak dapat melihat API key asli", no_plain,
              "key_masked hanya format samaran")
    except Exception as e:  # noqa: BLE001
        check("2", "Gemini Utama otomatis tersedia", False, type(e).__name__)
        check("3", "Groq Utama otomatis tersedia", False, "")
        check("5", "Admin dapat melihat credential environment", False, type(e).__name__)
        check("6", "Admin tidak dapat melihat API key asli", False, type(e).__name__)

    # [4] bootstrap idempotent (2x panggil)
    try:
        r1 = requests.post(f"{BASE}/api/v1/admin/ai/credentials/bootstrap-env", headers=H, timeout=20).json()
        r2 = requests.post(f"{BASE}/api/v1/admin/ai/credentials/bootstrap-env", headers=H, timeout=20).json()
        rows_now = requests.get(f"{BASE}/api/v1/admin/ai/credentials", headers=H, timeout=15).json().get("data") or []
        env_g = [x for x in rows_now if x.get("source") == "environment" and x.get("provider_slug") == "gemini"]
        env_q = [x for x in rows_now if x.get("source") == "environment" and x.get("provider_slug") == "groq"]
        no_dup = len(env_g) <= 1 and len(env_q) <= 1
        check("4", "Tidak ada duplicate credential setiap startup",
              no_dup and "sudah-terdaftar" in str(r2.get("summary", {}).get("skipped", [])),
              f"gemini={len(env_g)} groq={len(env_q)}")
    except Exception as e:  # noqa: BLE001
        check("4", "Tidak ada duplicate credential setiap startup", False, type(e).__name__)

    # provider uji + [7][8][9]
    prov_id = None
    new_cred_id = None
    try:
        pr = admin_sb.table("ai_providers").insert({
            "slug": PROV_SLUG, "name": "ProvTest15", "api_key_env": "",
            "priority": 999, "is_active": True,
        }).execute()
        prov_id = (pr.data or [{}])[0].get("id")
        r = requests.post(
            f"{BASE}/api/v1/admin/ai/credentials",
            headers=H,
            json={"provider_id": prov_id, "name": "ProvTest15 Backup 01",
                  "api_key": KEY_UJI, "priority": 5, "is_active": True},
            timeout=15,
        )
        data = r.json().get("data") or {}
        new_cred_id = data.get("id")
        check("7", "Admin dapat menambah credential baru", r.status_code == 200 and bool(new_cred_id),
              f"HTTP {r.status_code}")
        check("8", "Credential baru tersimpan source=admin", data.get("source") == "admin",
              str(data.get("source")))
        dbrow = admin_sb.table("ai_credentials").select("api_key_encrypted,api_key_env").eq(
            "id", new_cred_id).execute().data or [{}]
        stored_ok = bool(dbrow[0].get("api_key_encrypted")) and KEY_UJI not in str(dbrow[0])
        check("8", "  (enkripsi at-rest, tanpa plaintext)", stored_ok)
    except Exception as e:  # noqa: BLE001
        check("7", "Admin dapat menambah credential baru", False, type(e).__name__)
        check("8", "Credential baru tersimpan source=admin", False, type(e).__name__)

    # [10-live] router pakai registry live (debug endpoint, tanpa key di response)
    # FIX FLAKY: credential env Gemini bisa sedang cooldown kuota (TTL 120s)
    # karena suite AI berat sebelumnya kena 429 -> resolve_provider_credentials
    # MENYENGAJA melewatkannya (failover T6 yang benar). Assertion disempit
    # berdasarkan status LIVE yang dicek mandiri via list_masked:
    #   sehat    -> "Gemini Utama" WAJIB terpilih (ketat, seperti semula)
    #   cooldown -> "Gemini Utama" WAJIB TIDAK muncul (bukti filter bekerja)
    try:
        env_status, env_cd = "healthy", ""
        try:
            lst = requests.get(f"{BASE}/api/v1/admin/ai/credentials", headers=H, timeout=15).json().get("data") or []
            env_g = next((x for x in lst if x.get("source") == "environment"
                          and x.get("provider_slug") == "gemini"), None)
            if env_g:
                env_status = env_g.get("status") or "healthy"
                if env_status == "cooldown":
                    env_cd = f"{env_g.get('cooldown_kind')} sisa {env_g.get('cooldown_remaining_s')}s"
        except Exception:  # noqa: BLE001 — fallback: anggap sehat (assertion ketat)
            pass
        resp = requests.post(
            f"{BASE}/api/v1/admin/ai/credentials/test-selection",
            headers=H, json={"provider": "gemini"}, timeout=15,
        )
        rj = resp.json()
        names = [d.get("name") for d in rj.get("data", [])]
        no_leak = "AIza" not in resp.text and KEY_ENV not in resp.text
        if env_status == "cooldown":
            # Cooldown aktif: env credential dilewati = perilaku BENAR.
            # Namun bila tetap muncul -> filter cooldown rusak (regresi nyata).
            ok10 = resp.status_code == 200 and no_leak and "Gemini Utama" not in names
            check("10", "Router memakai credential environment (live)", ok10,
                  f"cooldown aktif ({env_cd}) -> env dilewati [failover benar]")
        else:
            check("10", "Router memakai credential environment (live)",
                  resp.status_code == 200 and "Gemini Utama" in names and no_leak,
                  f"sehat -> {names[:3]}")
    except Exception as e:  # noqa: BLE001
        check("10", "Router memakai credential environment (live)", False, type(e).__name__)

    # [9] .env tak berubah (banding hash akhir di _finish)
    try:
        check("9", "Credential baru tidak mengubah .env", env_file_hash() == env_hash_1)
    except Exception as e:  # noqa: BLE001
        check("9", "Credential baru tidak mengubah .env", False, type(e).__name__)

    # [16][17][18][19] chat SSE user
    try:
        anon = create_client(SUPABASE_URL, ANON_KEY)
        sess = anon.auth.sign_in_with_password({"email": email, "password": password})
        utok = sess.session.access_token
        msg = "Sebutkan satu manfaat mulsa dalam satu kalimat singkat."
        with requests.post(
            f"{BASE}/api/v1/ai/chat",
            headers={"Authorization": f"Bearer {utok}"},
            json={"message": msg, "mode": "super_cepat"},
            stream=True, timeout=90,
        ) as rr:
            ctype = rr.headers.get("content-type", "")
            body = b""
            for chunk in rr.iter_content(chunk_size=256):
                body += chunk
                if b"event: done" in body:
                    break
        text = body.decode("utf-8", "ignore")
        # Format kawat backend: 'data: {"type": "meta|delta|done"}' — dan
        # 'event: xxx' bila memakai prefix event SSE. Dukung keduanya.
        has_delta = '"type": "delta"' in text or "event: delta" in text
        has_done = '"type": "done"' in text or "event: done" in text
        sse_ok = ctype.startswith("text/event-stream") and has_delta and has_done
        if not sse_ok:
            print(f"    (diag SSE: ctype={ctype[:30]} "
                  f"delta={has_delta} done={has_done} body={text[:200]!r})")
        has_err = '"type": "error"' in text or "event: error" in text
        check("18", "Existing Chat AI tetap berjalan (E2E live)",
              rr.status_code == 200 and sse_ok and not has_err,
              f"HTTP {rr.status_code}" + (" (event error)" if has_err else ""))
        check("19", "Streaming/SSE tetap berjalan", sse_ok, ctype[:30])
        check("16", "API key tidak muncul di frontend (response)",
              "AIzaSy" not in text and "gsk_" not in text and KEY_UJI not in text)
    except Exception as e:  # noqa: BLE001
        check("18", "Existing Chat AI tetap berjalan (E2E live)", False, type(e).__name__)
        check("19", "Streaming/SSE tetap berjalan", False, type(e).__name__)
        check("16", "API key tidak muncul di frontend (response)", False, type(e).__name__)

    # [17] log
    try:
        logp = BACKEND / "uvicorn.log"
        hits = 0
        if logp.exists():
            import re

            t = logp.read_text(encoding="utf-8", errors="ignore")
            hits = len(re.findall(r"AIzaSy[A-Za-z0-9_-]{10,}|gsk_[A-Za-z0-9]{10,}", t))
        check("17", "API key tidak muncul di log", hits == 0, f"{hits} match")
    except Exception as e:  # noqa: BLE001
        check("17", "API key tidak muncul di log", False, type(e).__name__)

    # ==============================================================
    print("\n[C] Regresi (22)")
    # ==============================================================
    def run_py(script: str) -> tuple[bool, str]:
        import subprocess

        p = subprocess.run(
            [sys.executable, "-X", "utf8", f"scripts/{script}"],
            cwd=BACKEND, capture_output=True, text=True, timeout=300,
        )
        tail = (p.stdout or "").strip().splitlines()[-1:] or [""]
        return p.returncode == 0, tail[0][-70:]

    for script, label in [
        ("test_ai_gateway.py", "gateway 58"),
        ("test_ai_credential_registry.py", "registry 21"),
        ("test_circuit_breaker.py", "breaker 13"),
    ]:
        try:
            ok, tail = run_py(script)
            check("22", f"Regresi {label}", ok, tail)
        except Exception as e:  # noqa: BLE001
            check("22", f"Regresi {label}", False, type(e).__name__)

    return _finish()


def _finish(env_hash_final: str | None = None, uid: str | None = None) -> int:
    # cleanup: credential uji + provider uji
    try:
        from supabase import create_client

        admin_sb = create_client(SUPABASE_URL, SERVICE_KEY)
        admin_sb.table("ai_credentials").delete().eq("name", "ProvTest15 Backup 01").execute()
        admin_sb.table("ai_providers").delete().eq("slug", PROV_SLUG).execute()
        if uid:
            try:
                admin_sb.auth.admin.delete_user(uid)
            except Exception:  # noqa: BLE001
                pass
        print("\n  cleanup: credential/provider/admin uji dihapus")
    except Exception:  # noqa: BLE001
        pass
    if env_hash_final is not None:
        check("9", "Credential baru tidak mengubah .env (hash akhir)",
              env_file_hash() == env_hash_final)

    print("\n" + "=" * 60)
    total = len(results)
    passed = sum(1 for _, ok, _ in results if ok)
    for name, ok, detail in results:
        if not ok:
            print(f"  FAIL  {name}  [{detail}]")
    print(f"HASIL: {passed}/{total} PASS")
    print("=" * 60)
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())

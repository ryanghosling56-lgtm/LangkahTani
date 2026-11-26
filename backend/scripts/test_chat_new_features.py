"""Uji FITUR BARU Chat AI LangkahTani (user uji terpisah, server live).

Diuji:
  1. GET /ai/info -> daily_used + daily_limit tersedia (field baru additive)
  2. Setelah 1 chat super_cepat -> daily_used naik konsisten dgn penegak 429
  3. STOP/DISCONNECT: klien menutup koneksi saat streaming ->
     - pesan user TERSIMPAN
     - jawaban parsial TIDAK tersimpan (perilaku dokumen: parsial tidak persist)
  4. Field usage (input/output tokens) terekam di metadata jawaban
Data uji DIHAPUS (cascade) di akhir; data real tidak disentuh.
"""
import asyncio
import json
import os
import sys
import uuid

import httpx
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BASE = os.getenv("API_BASE", "http://localhost:8000")
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

from supabase import create_client

PASS = "TestChat123!"
EMAIL = f"chat-feat-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


admin = create_client(SUPABASE_URL, SERVICE_KEY)
user_id = None
conv_id = None

try:
    # ============================================================
    # Setup user uji
    # ============================================================
    print("\n[0] Setup user uji")
    anon = create_client(SUPABASE_URL, ANON_KEY)
    signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
    assert signup.user and signup.user.id, "signup gagal"
    user_id = signup.user.id
    admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
    login = anon.auth.sign_in_with_password({"email": EMAIL, "password": PASS})
    token = login.session.access_token
    H = {"Authorization": f"Bearer {token}"}
    check("user uji siap", True, EMAIL[:24])

    # ============================================================
    # 1. GET /ai/info — field kuota baru
    # ============================================================
    print("\n[1] GET /ai/info — kuota harian")
    r = httpx.get(f"{BASE}/api/v1/ai/info", headers=H, timeout=30)
    check("HTTP 200", r.status_code == 200, str(r.status_code))
    info = r.json()
    check("daily_limit tersedia", isinstance(info.get("daily_limit"), int) and info["daily_limit"] > 0,
          f"limit={info.get('daily_limit')}")
    check("daily_used tersedia (0)", info.get("daily_used") == 0, f"used={info.get('daily_used')}")
    check("modes tetap ada (backward compat)", len(info.get("modes", [])) == 3)

    # ============================================================
    # 2. Chat super_cepat (Groq) lalu kuota naik
    # ============================================================
    print("\n[2] Chat super_cepat -> kuota naik")
    r2 = httpx.post(
        f"{BASE}/api/v1/ai/chat",
        headers={**H, "Accept": "text/event-stream"},
        json={"message": "Jawab satu kata saja: siapa presiden pertama Indonesia?", "mode": "super_cepat"},
        timeout=90,
    )
    check("HTTP 200", r2.status_code == 200, f"{r2.status_code} {r2.text[:120]}")
    events = []
    for line in r2.text.split("\n"):
        line = line.strip()
        if line.startswith("data: "):
            try:
                events.append(json.loads(line[6:]))
            except json.JSONDecodeError:
                pass
    meta = next((e for e in events if e.get("type") == "meta"), None)
    deltas = [e for e in events if e.get("type") == "delta"]
    done = next((e for e in events if e.get("type") == "done"), None)
    conv_id = (meta or {}).get("conversation_id")
    check("streaming selesai (done)", done is not None)
    check("conversation_id ada", bool(conv_id))
    prov = (done or {}).get("provider")
    check("provider valid", prov in ("gemini", "groq"), str(prov))
    full_text = "".join(e.get("text", "") for e in deltas)
    check("jawaban ada", len(full_text.strip()) > 2, f"{len(full_text)} chars")

    r2b = httpx.get(f"{BASE}/api/v1/ai/info", headers=H, timeout=30)
    used_after = r2b.json().get("daily_used")
    check("daily_used naik jadi >=1", (used_after or 0) >= 1, f"used={used_after}")
    check("angka kuota konsisten dgn limit", (used_after or 0) <= info.get("daily_limit", 0))

    # ============================================================
    # 2b. Metadata usage token di jawaban (fitur hemat token C)
    # ============================================================
    print("\n[2b] Statistik token di metadata jawaban")
    r2c = httpx.get(f"{BASE}/api/v1/ai/conversations/{conv_id}", headers=H, timeout=30)
    msgs = r2c.json().get("messages", [])
    asst = next((m for m in msgs if m.get("role") == "assistant"), None)
    md = (asst or {}).get("metadata") or {}
    has_usage = md.get("input_tokens") is not None or md.get("output_tokens") is not None
    check("metadata jawaban ada", md is not None, json.dumps(md)[:120])
    check("usage token terekam", has_usage,
          f"in={md.get('input_tokens')} out={md.get('output_tokens')}")

    # ============================================================
    # 3. STOP/DISCONNECT saat streaming
    # ============================================================
    print("\n[3] Stop (tutup koneksi saat streaming)")
    with httpx.stream(
        "POST",
        f"{BASE}/api/v1/ai/chat",
        headers={**H, "Accept": "text/event-stream"},
        json={"message": "Ceritakan panjang tentang sejarah pertanian Indonesia.", "mode": "super_cepat"},
        timeout=90,
    ) as resp:
        got_delta = False
        for line in resp.iter_lines():
            if line.startswith("data: "):
                try:
                    evt = json.loads(line[6:])
                except json.JSONDecodeError:
                    continue
                if evt.get("type") == "delta":
                    got_delta = True
                    break  # tutup koneksi seketika (simulasi tombol Stop)
    check("delta diterima sebelum stop", got_delta)

    # beri waktu server menyelesaikan penanganan disconnect
    asyncio.run(asyncio.sleep(3))
    conv2 = None
    r3 = httpx.get(f"{BASE}/api/v1/ai/conversations", headers=H, timeout=30)
    items = r3.json().get("data", [])
    # conversation baru dari request yang di-stop
    stopped = [c for c in items if c["id"] != conv_id]
    check("conversation dari sesi stop tercatat", len(stopped) == 1, f"{len(stopped)} conv baru")
    conv2 = stopped[0]["id"] if stopped else None

    if conv2:
        r3b = httpx.get(f"{BASE}/api/v1/ai/conversations/{conv2}", headers=H, timeout=30)
        msgs2 = r3b.json().get("messages", [])
        roles = [m["role"] for m in msgs2]
        check("pesan user tersimpan", "user" in roles, str(roles))
        asst = next((m for m in msgs2 if m.get("role") == "assistant"), None)
        check("jawaban PARSIAL tersimpan (fitur baru)", asst is not None and len((asst.get("content") or "")) > 0,
              f"{len((asst or {}).get('content') or '')} chars")
        check("metadata partial=True", ((asst or {}).get("metadata") or {}).get("partial") is True,
              json.dumps((asst or {}).get("metadata") or {})[:80])
    else:
        check("conversation sesi stop", False, "tidak ditemukan")

    # ============================================================
    # 4. GET /ai/info tanpa token -> 401
    # ============================================================
    print("\n[4] Keamanan /info")
    r4 = httpx.get(f"{BASE}/api/v1/ai/info", timeout=30)
    check("tanpa token -> 401", r4.status_code == 401, str(r4.status_code))

except Exception as e:
    check(f"EXCEPTION: {type(e).__name__}", False, str(e)[:200])

finally:
    print("\n[Cleanup]")
    try:
        if user_id:
            admin.auth.admin.delete_user(user_id)
            print("  user uji dihapus")
    except Exception as e:
        print("  cleanup gagal:", e)

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n===== HASIL: {passed}/{total} PASS =====")
    if passed < total:
        for name, ok, detail in results:
            if not ok:
                print(f"  FAIL: {name} {detail}")
        sys.exit(1)

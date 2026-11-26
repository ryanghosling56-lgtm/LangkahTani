"""Uji E2E endpoint Chat AI LangkahTani (user uji terpisah, server live).

Diuji:
  1. Chat teks sederhana    -> streaming meta+delta+done (provider dipilih)
  2. Follow-up di conversation yang sama -> context tersimpan
  3. Riwayat: list + buka + filter type
  4. Ownership: conversation user lain -> 404
  5. Input ditolak: tanpa teks & tanpa gambar -> 400
  6. Rate limit: requests beruntun -> 429 dengan pesan ramah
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
EMAIL = f"chat-test-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


admin = create_client(SUPABASE_URL, SERVICE_KEY)

user_id = None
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
    # 1. Chat teks sederhana (SSE)
    # ============================================================
    print("\n[1] POST /ai/chat — teks sederhana (SSE)")
    r = httpx.post(
        f"{BASE}/api/v1/ai/chat",
        headers={**H, "Accept": "text/event-stream"},
        json={"message": "Halo, jawab singkat: apa itu pupuk NPK?", "mode": "super_cepat"},
        timeout=90,
    )
    check("HTTP 200", r.status_code == 200, f"{r.status_code} {r.text[:150]}")
    ctype = r.headers.get("content-type", "")
    check("content-type SSE", "text/event-stream" in ctype, ctype)

    events = []
    for line in r.text.split("\n"):
        line = line.strip()
        if line.startswith("data: "):
            try:
                events.append(json.loads(line[6:]))
            except json.JSONDecodeError:
                pass

    meta = next((e for e in events if e.get("type") == "meta"), None)
    deltas = [e for e in events if e.get("type") == "delta"]
    done = next((e for e in events if e.get("type") == "done"), None)

    check("event meta ada", meta is not None)
    check("delta streaming ada", len(deltas) > 0, f"{len(deltas)} delta")
    check("event done ada", done is not None)
    conv_id = (meta or {}).get("conversation_id")
    check("conversation_id diberikan", bool(conv_id))
    provider_used = (done or meta or {}).get("provider")
    check("provider valid", provider_used in ("gemini", "groq"), str(provider_used))
    full_text = "".join(e.get("text", "") for e in deltas)
    check("jawaban tidak kosong", len(full_text.strip()) > 10, f"{len(full_text)} chars")

    # ============================================================
    # 2. Follow-up: conversation sama, context tersimpan
    # ============================================================
    print("\n[2] Follow-up dalam conversation yang sama")
    r2 = httpx.post(
        f"{BASE}/api/v1/ai/chat",
        headers={**H, "Accept": "text/event-stream"},
        json={
            "message": "Sebutkan 3 unsurnya saja (jawab sangat singkat).",
            "conversation_id": conv_id,
            "mode": "super_cepat",
        },
        timeout=90,
    )
    check("HTTP 200", r2.status_code == 200, f"{r2.status_code} {r2.text[:150]}")
    ev2 = []
    for line in r2.text.split("\n"):
        line = line.strip()
        if line.startswith("data: "):
            try:
                ev2.append(json.loads(line[6:]))
            except json.JSONDecodeError:
                pass
    meta2 = next((e for e in ev2 if e.get("type") == "meta"), None)
    check("conversation_id sama (context lanjut)", (meta2 or {}).get("conversation_id") == conv_id)
    full2 = "".join(e.get("text", "") for e in ev2 if e.get("type") == "delta")
    check("jawaban follow-up ada", len(full2.strip()) > 5, f"{len(full2)} chars")

    # ============================================================
    # 3. Riwayat
    # ============================================================
    print("\n[3] GET /ai/conversations — riwayat")
    r3 = httpx.get(f"{BASE}/api/v1/ai/conversations", headers=H, timeout=30)
    check("HTTP 200", r3.status_code == 200)
    items = r3.json().get("data", [])
    check("conversation tersimpan", any(c["id"] == conv_id for c in items))
    r3b = httpx.get(
        f"{BASE}/api/v1/ai/conversations?type=chat",
        headers=H,
        timeout=30,
    )
    items_b = r3b.json().get("data", [])
    check("filter type=chat bekerja", all(c.get("type") == "chat" for c in items_b))

    r3c = httpx.get(f"{BASE}/api/v1/ai/conversations/{conv_id}", headers=H, timeout=30)
    check("buka conversation 200", r3c.status_code == 200)
    msgs = r3c.json().get("messages", [])
    check("pesan tersimpan (2 user + 2 assistant)", len(msgs) == 4, f"{len(msgs)} pesan")
    check("assistant punya provider", any(m.get("provider") for m in msgs))

    # ============================================================
    # 4. Ownership: user lain tidak bisa membuka
    # ============================================================
    print("\n[4] Ownership antar user")
    other_email = f"chat-other-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
    other = create_client(SUPABASE_URL, ANON_KEY)
    so = other.auth.sign_up({"email": other_email, "password": PASS})
    other_id = so.user.id
    admin.auth.admin.update_user_by_id(other_id, {"email_confirm": True})
    lo = other.auth.sign_in_with_password({"email": other_email, "password": PASS})
    Ho = {"Authorization": f"Bearer {lo.session.access_token}"}
    r4 = httpx.get(f"{BASE}/api/v1/ai/conversations/{conv_id}", headers=Ho, timeout=30)
    check("conversation user lain -> 404", r4.status_code == 404, str(r4.status_code))
    r4b = httpx.get(f"{BASE}/api/v1/ai/conversations", headers=Ho, timeout=30)
    check("list user lain kosong", len(r4b.json().get("data", [])) == 0)

    # ============================================================
    # 5. Validasi input
    # ============================================================
    print("\n[5] Validasi input")
    r5 = httpx.post(f"{BASE}/api/v1/ai/chat", headers=H, json={"message": ""}, timeout=30)
    check("tanpa teks & gambar -> 400", r5.status_code == 400, str(r5.status_code))
    r5b = httpx.post(
        f"{BASE}/api/v1/ai/chat",
        headers=H,
        json={"message": "test", "image_mime": "image/gif", "image_base64": "AAAA"},
        timeout=30,
    )
    check("mime tidak didukung -> 422/400", r5b.status_code in (400, 422), str(r5b.status_code))
    r5c = httpx.post(f"{BASE}/api/v1/ai/chat", json={"message": "test"}, timeout=30)
    check("tanpa token -> 401", r5c.status_code == 401, str(r5c.status_code))

    # ============================================================
    # 6. Rate limit (rpm 10/menit per user) — request CONCURRENT agar
    # semua masuk dalam window 60 detik (panggilan AI butuh ~10-20s)
    # ============================================================
    print("\n[6] Rate limit (10 req/menit, concurrent)")
    import concurrent.futures

    def ping(i: int) -> tuple[int, str | None, str]:
        rr = httpx.post(
            f"{BASE}/api/v1/ai/chat",
            headers=H,
            json={"message": f"ping {i}", "mode": "super_cepat"},
            timeout=120,
        )
        return rr.status_code, rr.headers.get("Retry-After"), rr.text[:120]

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        outs = list(ex.map(ping, range(12)))
    codes = [o[0] for o in outs]
    check("429 muncul setelah limit", 429 in codes, str(codes))
    retry_headers = [o[1] for o in outs if o[0] == 429]
    check("header Retry-After pada 429", bool(retry_headers) and any(retry_headers), str(retry_headers))
    check("pesan 429 ramah", all("coba" in (o[2] or "").lower() or "kuota" in (o[2] or "").lower() or "terlalu" in (o[2] or "").lower() for o in outs if o[0] == 429), str([o[2] for o in outs if o[0] == 429])[:100])

except Exception as e:
    check(f"EXCEPTION: {type(e).__name__}", False, str(e)[:200])

finally:
    print("\n[Cleanup]")
    try:
        if user_id:
            admin.auth.admin.delete_user(user_id)
            print("  user utama dihapus")
    except Exception as e:
        print("  cleanup user utama gagal:", e)
    try:
        if locals().get("other_id"):
            admin.auth.admin.delete_user(other_id)
            print("  user kedua dihapus")
    except Exception as e:
        print("  cleanup user kedua gagal:", e)

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n===== HASIL: {passed}/{total} PASS =====")
    if passed < total:
        for name, ok, detail in results:
            if not ok:
                print(f"  FAIL: {name} {detail}")
        sys.exit(1)

"""Checklist UI Chat AI — simulasi alur jaringan PERSIS seperti browser.

Item diuji (bagian yang bisa diverifikasi tanpa mata):
  1. KUOTA    : GET /ai/info -> data badge "0/100" (daily_used/limit)
  2. STOP     : stream -> tutup koneksi setelah delta pertama
                -> riwayat: pesan user + jawaban PARSIAL (partial=true)
  3. RIWAYAT  : conversation hasil Stop muncul di list (semua & filter chat),
                detail membuka pesan dgn kontrak field ChatMessage.vue
  4. COPY     : konten jawaban non-kosong (sumber navigator.clipboard)
  5. FOLLOW-UP: lanjut chat di conversation parsial -> context [user,
                assistant-parsial, user-baru] terkirim ke AI
Item visual murni (tombol muncul/hilang, warna) ada di output manual.
Data uji DIHAPUS (cascade) di akhir.

Catatan: skrip ini menembak endpoint langsung, jadi TIDAK bisa menangkap
regresi reaktifitas Vue (jawaban realtime tidak tampil di DOM). Untuk itu
pakai scripts/test_chat_ai_realtime_browser.py (browser asli + Playwright).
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
EMAIL = f"ui-check-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


admin = create_client(SUPABASE_URL, SERVICE_KEY)
user_id = None

try:
    print("\n[0] Setup user uji (browser simulasi)")
    anon = create_client(SUPABASE_URL, ANON_KEY)
    signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
    user_id = signup.user.id
    admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
    login = anon.auth.sign_in_with_password({"email": EMAIL, "password": PASS})
    H = {"Authorization": f"Bearer {login.session.access_token}"}
    check("login user uji", True, EMAIL[:24])

    # ============================================================
    # 1. KUOTA — sumber data badge di header ChatWindow
    # ============================================================
    print("\n[1] CHECK KUOTA — badge header (fetchAIInfo)")
    r = httpx.get(f"{BASE}/api/v1/ai/info", headers=H, timeout=30)
    info = r.json()
    check("daily_used & daily_limit ada", "daily_used" in info and "daily_limit" in info,
          f"{info.get('daily_used')}/{info.get('daily_limit')}")
    check("badge normal: used < 80% limit", info["daily_used"] < info["daily_limit"] * 0.8,
          "abru -> kuning >=80%, merah saat habis")

    # ============================================================
    # 2. STOP — kirim prompt panjang, tutup koneksi setelah delta pertama
    #    (persis: user klik tombol Stop -> reader.cancel())
    # ============================================================
    print("\n[2] CHECK STOP — tutup koneksi mid-stream")
    with httpx.stream(
        "POST",
        f"{BASE}/api/v1/ai/chat",
        headers={**H, "Accept": "text/event-stream"},
        json={"message": "Jelaskan secara panjang dan rinci semua tahap perawatan tanaman cabai dari semai sampai panen.", "mode": "super_cepat"},
        timeout=90,
    ) as resp:
        got_meta = got_delta = False
        partial_chars = 0
        for line in resp.iter_lines():
            if line.startswith("data: "):
                try:
                    evt = json.loads(line[6:])
                except json.JSONDecodeError:
                    continue
                if evt.get("type") == "meta":
                    got_meta = True
                    stop_conv = evt["conversation_id"]
                elif evt.get("type") == "delta":
                    got_delta = True
                    partial_chars += len(evt.get("text") or "")
                    if partial_chars >= 200:
                        break  # <- tombol Stop ditekan (setelah cukup teks terkumpul;
                               #    tahan terhadap server cepat/lambat)
    check("meta + delta diterima sebelum stop", got_meta and got_delta,
          f"{partial_chars} chars terkumpul")

    asyncio.run(asyncio.sleep(3))  # beri waktu task background parsial

    # ============================================================
    # 3. RIWAYAT — conversation hasil Stop di list + detail
    #    (persis: ChatHistorySidebar fetch + openConversation)
    # ============================================================
    print("\n[3] CHECK RIWAYAT — sidebar list + buka detail")
    r3 = httpx.get(f"{BASE}/api/v1/ai/conversations", headers=H, timeout=30)
    items = r3.json().get("data", [])
    listed = next((c for c in items if c["id"] == stop_conv), None)
    check("conversation hasil Stop muncul di list", listed is not None,
          f"{len(items)} percakapan")
    check("judul = awal pertanyaan (lokal instan)", bool((listed or {}).get("title")),
          (listed or {}).get("title", "")[:40])

    r3f = httpx.get(f"{BASE}/api/v1/ai/conversations?type=chat", headers=H, timeout=30)
    check("filter 'Chat' memuatnya", any(c["id"] == stop_conv for c in r3f.json().get("data", [])))

    r3d = httpx.get(f"{BASE}/api/v1/ai/conversations/{stop_conv}", headers=H, timeout=30)
    detail = r3d.json()
    msgs = detail.get("messages", [])
    roles = [m.get("role") for m in msgs]
    check("detail terbuka (klik item riwayat)", r3d.status_code == 200)
    check("pesan user + assistant-parsial ada", roles == ["user", "assistant"], str(roles))

    asst = next((m for m in msgs if m.get("role") == "assistant"), None)
    md = (asst or {}).get("metadata") or {}

    # Kontrak field ChatMessage.vue (yang dipetakan openConversation)
    contract_ok = all(k in (asst or {}) for k in ("role", "content", "message_type", "image_url", "provider", "metadata", "created_at"))
    check("kontrak field ChatMessage terpenuhi", contract_ok)
    check("metadata partial=true (badge parsial)", md.get("partial") is True)

    # ============================================================
    # 4. COPY — sumber clipboard: message.content
    # ============================================================
    print("\n[4] CHECK COPY — konten untuk navigator.clipboard")
    content = (asst or {}).get("content") or ""
    check("konten parsial tidak kosong (bisa disalin)", len(content.strip()) > 20, f"{len(content)} chars")

    # ============================================================
    # 5. FOLLOW-UP setelah Stop — context parsial ikut ke AI
    # ============================================================
    print("\n[5] CHECK FOLLOW-UP — lanjut di conversation parsial")
    r5 = httpx.post(
        f"{BASE}/api/v1/ai/chat",
        headers={**H, "Accept": "text/event-stream"},
        json={"message": "Lanjutkan dari penjelasan tadi: tahap pemupukannya kapan?", "conversation_id": stop_conv, "mode": "super_cepat"},
        timeout=120,
    )
    ev5 = [json.loads(l[6:]) for l in r5.text.split("\n") if l.strip().startswith("data: ")]
    check("follow-up mengalir", any(e.get("type") == "done" for e in ev5))
    fu_text = "".join(e.get("text", "") for e in ev5 if e.get("type") == "delta")
    check("jawaban lanjutan ada", len(fu_text.strip()) > 5, f"{len(fu_text)} chars")

    r5d = httpx.get(f"{BASE}/api/v1/ai/conversations/{stop_conv}", headers=H, timeout=30)
    roles5 = [m.get("role") for m in r5d.json().get("messages", [])]
    check("riwayat: [user, assistant-parsial, user, assistant]", roles5 == ["user", "assistant", "user", "assistant"], str(roles5))

    # Kuota naik: 1 chat penuh + 1 follow-up (stop tidak dihitung — jawabannya
    # bukan respons user baru; hitung = pesan ROLE USER)
    r6 = httpx.get(f"{BASE}/api/v1/ai/info", headers=H, timeout=30)
    used_now = r6.json().get("daily_used")
    check("badge kuota naik konsisten (2 pesan user)", used_now == 2, f"{used_now}/100")

except Exception as e:
    check(f"EXCEPTION: {type(e).__name__}", False, str(e)[:200])

finally:
    print("\n[Cleanup]")
    try:
        if user_id:
            admin.auth.admin.delete_user(user_id)
            print("  user uji dihapus (cascade conversation)")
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

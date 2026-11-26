"""Uji TAHAP 17 — Chat History & Persistence (server live, user uji terpisah).

Kenapa skrip ini ada
--------------------
Tahap 17 menambahkan PAGINASI riwayat pesan (§5) dan validasi image_path
(§12) tanpa merusak perilaku lama. Test e2e existing (test_chat_ai_e2e)
mencakup conversation/message/ownership, tetapi belum menguji:
  1. limit      -> hanya N pesan terakhir yang dikembalikan
  2. has_more   -> flag halaman berikutnya akurat
  3. before     -> kursor halaman sebelumnya, tanpa duplikat, urut kronologis
  4. before buruk-> 400 (bukan error 500 / query mentah)
  5. default    -> conversation kecil tetap utuh (backward-compatible)
  6. image_path -> URL di luar bucket plant-scans DITOLAK saat chat (422)

Pesan di-seed langsung via service role (deterministik, tanpa memanggil
provider AI). Data uji DIHAPUS (cascade) di akhir; data real tidak disentuh.

Cara jalan (prasyarat: backend :8000 hidup, env Supabase tersedia):
    cd backend
    python -X utf8 scripts/test_chat_persistence_t17.py
"""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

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
EMAIL = f"t17-test-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
N_MSGS = 5

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


admin = create_client(SUPABASE_URL, SERVICE_KEY)
user_id = None
try:
    # ============================================================
    # [0] Setup user uji + seed conversation 5 pesan
    # ============================================================
    print("\n[0] Setup user uji + seed 5 pesan")
    anon = create_client(SUPABASE_URL, ANON_KEY)
    signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
    assert signup.user and signup.user.id, "signup gagal"
    user_id = signup.user.id
    admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
    login = anon.auth.sign_in_with_password({"email": EMAIL, "password": PASS})
    token = login.session.access_token
    H = {"Authorization": f"Bearer {token}"}
    check("user uji siap", True, EMAIL[:24])

    t0 = datetime.now(timezone.utc) - timedelta(minutes=10)
    conv_resp = (
        admin.table("ai_conversations")
        .insert(
            {
                "user_id": user_id,
                "title": "T17 pagination",
                "type": "chat",
                "message_count": N_MSGS,
                "created_at": t0.isoformat(),
                "updated_at": (t0 + timedelta(seconds=N_MSGS)).isoformat(),
            }
        )
        .execute()
    )
    conv_id = conv_resp.data[0]["id"]
    seed = [
        {
            "conversation_id": conv_id,
            "user_id": user_id,
            "role": "user" if i % 2 == 0 else "assistant",
            "content": f"pesan-{i + 1}",
            "message_type": "text",
            "created_at": (t0 + timedelta(seconds=i)).isoformat(),
        }
        for i in range(N_MSGS)
    ]
    admin.table("ai_messages").insert(seed).execute()
    check("seed 5 pesan", True, conv_id[:8])

    # ============================================================
    # [1] Default (tanpa param) — backward-compatible: semua pesan utuh
    # ============================================================
    print("\n[1] GET detail conversation — default (backward-compat)")
    r = httpx.get(f"{BASE}/api/v1/ai/conversations/{conv_id}", headers=H, timeout=30)
    check("HTTP 200", r.status_code == 200, str(r.status_code))
    body = r.json()
    msgs = body.get("messages", [])
    check("semua pesan tampil (5)", len(msgs) == N_MSGS, f"{len(msgs)} pesan")
    check(
        "urut kronologis",
        [m["content"] for m in msgs] == [f"pesan-{i}" for i in range(1, N_MSGS + 1)],
        ",".join(m["content"] for m in msgs),
    )
    check("has_more=false", body.get("has_more") is False, str(body.get("has_more")))

    # ============================================================
    # [2] limit=2 — hanya 2 pesan TERAKHIR + has_more=true
    # ============================================================
    print("\n[2] limit=2 — halaman terakhir")
    r2 = httpx.get(
        f"{BASE}/api/v1/ai/conversations/{conv_id}?limit=2", headers=H, timeout=30
    )
    body2 = r2.json()
    msgs2 = body2.get("messages", [])
    check("HTTP 200", r2.status_code == 200, str(r2.status_code))
    check("hanya 2 pesan", len(msgs2) == 2, f"{len(msgs2)} pesan")
    check(
        "2 pesan TERAKHIR",
        [m["content"] for m in msgs2] == ["pesan-4", "pesan-5"],
        ",".join(m["content"] for m in msgs2),
    )
    check("has_more=true", body2.get("has_more") is True, str(body2.get("has_more")))

    # ============================================================
    # [3] before=kursor — halaman sebelumnya, tanpa duplikat
    # ============================================================
    print("\n[3] before=kursor — halaman sebelumnya")
    cursor = msgs2[0]["created_at"]
    r3 = httpx.get(
        f"{BASE}/api/v1/ai/conversations/{conv_id}",
        params={"limit": 2, "before": cursor},
        headers=H,
        timeout=30,
    )
    body3 = r3.json()
    msgs3 = body3.get("messages", [])
    check("HTTP 200", r3.status_code == 200, str(r3.status_code))
    check("2 pesan sebelum kursor", len(msgs3) == 2, f"{len(msgs3)} pesan")
    check(
        "pesan-2 & pesan-3 (tanpa duplikat)",
        [m["content"] for m in msgs3] == ["pesan-2", "pesan-3"],
        ",".join(m["content"] for m in msgs3),
    )
    check("has_more=true (masih ada pesan-1)", body3.get("has_more") is True)

    r3b = httpx.get(
        f"{BASE}/api/v1/ai/conversations/{conv_id}",
        params={"limit": 2, "before": msgs3[0]["created_at"]},
        headers=H,
        timeout=30,
    )
    body3b = r3b.json()
    check(
        "halaman terakhir = pesan-1, has_more=false",
        [m["content"] for m in body3b.get("messages", [])] == ["pesan-1"]
        and body3b.get("has_more") is False,
        str([m["content"] for m in body3b.get("messages", [])]),
    )

    # ============================================================
    # [4] Kursor rusak -> 400 ramah (bukan 500/error query mentah)
    # ============================================================
    print("\n[4] Validasi parameter")
    r4 = httpx.get(
        f"{BASE}/api/v1/ai/conversations/{conv_id}",
        params={"before": "bukan-tanggal"},
        headers=H,
        timeout=30,
    )
    check("before rusak -> 400", r4.status_code == 400, str(r4.status_code))
    r4b = httpx.get(
        f"{BASE}/api/v1/ai/conversations/{conv_id}",
        params={"limit": 99999},
        headers=H,
        timeout=30,
    )
    check(
        "limit ekstrem di-clamp (200)",
        r4b.status_code == 200 and len(r4b.json().get("messages", [])) == N_MSGS,
        f"{r4b.status_code}",
    )

    # ============================================================
    # [5] image_path: URL di luar bucket plant-scans ditolak (§12)
    # ============================================================
    print("\n[5] Validasi image_path di POST /ai/chat")
    # (validasi Pydantic jalan SEBELUM auth query/provider -> cepat & aman)
    r5 = httpx.post(
        f"{BASE}/api/v1/ai/chat",
        headers={**H, "Accept": "text/event-stream"},
        json={
            "message": "tes",
            "image_mime": "image/jpeg",
            "image_path": "https://evil.example.com/steal.jpg",
        },
        timeout=30,
    )
    check("image_path liar -> 422", r5.status_code == 422, str(r5.status_code))

    # Unit: validator menerima URL plant-scans & menolak URL liar
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from pydantic import ValidationError

    from app.schemas.chat import ChatRequest

    good = "https://proj.supabase.co/storage/v1/object/public/plant-scans/u1/1.jpg"
    try:
        ChatRequest(message="tes", image_path=good)
        check("image_path plant-scans diterima", True)
    except ValidationError as e:
        check("image_path plant-scans diterima", False, str(e.errors()[0].get("msg")))
    try:
        ChatRequest(message="tes", image_path="https://evil.example.com/x.jpg")
        check("image_path liar ditolak (unit)", False, "tidak ada error")
    except ValidationError:
        check("image_path liar ditolak (unit)", True)
    try:
        ChatRequest(message="tes", image_path=None)
        check("image_path kosong tetap valid", True)
    except ValidationError:
        check("image_path kosong tetap valid", False, "ValidationError")

except Exception as e:  # noqa: BLE001 — test runner: gagal = FAIL, tetap cleanup
    check("skrip berjalan tanpa exception", False, repr(e)[:200])
finally:
    # ============================================================
    # [Cleanup] hapus user uji -> conversation + messages ikut CASCADE
    # ============================================================
    print("\n[Cleanup]")
    if user_id:
        try:
            admin.auth.admin.delete_user(user_id)
            print("  user uji dihapus (cascade conversation+messages)")
        except Exception as e:  # noqa: BLE001
            print(f"  cleanup user gagal: {e}")

# ============================================================
# Ringkasan
# ============================================================
passed = sum(1 for _, ok, _ in results if ok)
total = len(results)
print(f"\n===== HASIL: {passed}/{total} PASS =====")
sys.exit(0 if passed == total else 1)

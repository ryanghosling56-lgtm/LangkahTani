"""Uji TAHAP 29 - Filter & Klasifikasi Model AI + Sinkronisasi Katalog
=======================================================================
Mengunci hasil T29:
  A. UNIT (offline, httpx TIRUAN — tanpa jaringan)
    A1 categorize(): capability -> 3 kategori (+ None bila bukan chat)
    A2 filter_groq_models(): buang non-chat, vision hint, active=false
    A3 filter_gemini_models(): generateContent saja, buang tts/embedding
    A4 filter_openrouter_models(): capability dari input_modalities
    A5 filter_for_provider(): slug tak dikenal -> kosong (tak menebak)
  B. INTEGRASI (backend :8000 hidup + admin token)
    B1 GET /models  -> tiap model punya 'category' valid
    B2 GET available-models -> model terklasifikasi, tanpa non-chat
    B3 POST sync-models tanpa token -> 401
    B4 POST sync-models user biasa -> 403 (bukan admin)
    B5 sync-models provider tak ada -> 404
    B6 sync-models provider DIDUKUNG (openrouter, publik) -> 200 +
       ringkasan angka; model baru masuk DB (is_active=false); model
       lama TIDAK dihapus & is_active/priority tak berubah
    B7 klik berulang (2 request serentak) -> minimal satu 429/409
    B8 respons sync TIDAK memuat nilai API key (pola gsk_/sk-or-/AIza)

Cara jalan:
  Unit   : cd backend && python -X utf8 scripts/test_model_catalog_t29.py --unit
  Live   : cd backend && API_BASE=http://127.0.0.1:8000 python -X utf8 scripts/test_model_catalog_t29.py
  Semua  : ... scripts/test_model_catalog_t29.py --all
"""
import asyncio
import json
import os
import sys
import uuid

from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.getenv("API_BASE", "http://localhost:8000")
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

PASS = "T29CatalogPass123!"
EMAIL_ADMIN = f"t29-{uuid.uuid4().hex[:8]}@example.com"
EMAIL_USER = f"t29u-{uuid.uuid4().hex[:8]}@example.com"

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail else ""))


def section(title):
    print("\n%s" % title)


# ============================================================
# A. UNIT — model_catalog (murni, tanpa jaringan)
# ============================================================
def unit_tests():
    section("A. UNIT — model_catalog (offline)")
    from app.services.ai import model_catalog as mc

    # A1 categorize
    check("A1a teks saja -> chat_teks", mc.categorize(True, False) == "chat_teks")
    check("A1b gambar saja -> analisis_foto", mc.categorize(False, True) == "analisis_foto")
    check("A1c teks+gambar -> keduanya", mc.categorize(True, True) == "keduanya")
    check("A1d tanpa capability -> None (dibuang)", mc.categorize(False, False) is None)

    # A2 Groq
    groq_raw = [
        {"id": "llama-3.3-70b-versatile", "active": True},
        {"id": "llama-3.2-11b-vision-preview", "active": True},
        {"id": "qwen2.5-32b", "active": True},          # teks saja (tanpa vl/vision)
        {"id": "meta-llama/llama-guard-4-13b", "active": True},
        {"id": "whisper-large-v3", "active": True},
        {"id": "playai-tts", "active": True},
        {"id": "distil-whisper-large-v3-en", "active": True},
        {"id": "llama-3.1-8b-instant", "active": False},  # nonaktif
    ]
    g = mc.filter_groq_models(groq_raw)
    names = [m["name"] for m in g]
    check("A2a Groq: chat model lolos", "llama-3.3-70b-versatile" in names and "qwen2.5-32b" in names)
    check("A2b Groq: vision terdeteksi dari ID", any(
        m["name"] == "llama-3.2-11b-vision-preview" and m["supports_image"] and m["category"] == "keduanya"
        for m in g))
    check("A2c Groq: non-chat dibuang (guard/tts/whisper/distil)", not any(
        any(t in n for t in ("guard", "whisper", "tts", "distil")) for n in names))
    check("A2d Groq: active=false dibuang", "llama-3.1-8b-instant" not in names)
    check("A2e Groq: teks saja -> chat_teks", any(
        m["name"] == "qwen2.5-32b" and m["category"] == "chat_teks" for m in g))

    # A3 Gemini
    gem_raw = [
        {"name": "models/gemini-2.5-flash", "display_name": "Gemini 2.5 Flash",
         "supported_generation_methods": ["generateContent", "countTokens"]},
        {"name": "models/gemini-2.5-pro", "display_name": "Gemini 2.5 Pro",
         "supported_generation_methods": ["generateContent"]},
        {"name": "models/gemini-2.5-flash-preview-tts", "display_name": "TTS",
         "supported_generation_methods": ["generateContent"]},
        {"name": "models/gemini-embedding-001", "display_name": "Embedding",
         "supported_generation_methods": ["embedContent"]},
        {"name": "models/aqa", "display_name": "AQA",
         "supported_generation_methods": ["generateAnswer"]},
    ]
    gm = mc.filter_gemini_models(gem_raw)
    gnames = [m["name"] for m in gm]
    check("A3a Gemini: generateContent lolos", "gemini-2.5-flash" in gnames and "gemini-2.5-pro" in gnames)
    check("A3b Gemini: tts dibuang", not any("tts" in n for n in gnames))
    check("A3c Gemini: embedding/aqa dibuang", "gemini-embedding-001" not in gnames and "aqa" not in gnames)
    check("A3d Gemini: flash -> keduanya (multimodal)", any(
        m["name"] == "gemini-2.5-flash" and m["category"] == "keduanya" for m in gm))

    # A4 OpenRouter
    or_raw = [
        {"id": "openai/gpt-4o-mini", "active": True, "name": "GPT-4o mini",
         "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
        {"id": "openai/gpt-4o", "active": True,
         "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]}},
        {"id": "some/audio-only", "active": True,
         "architecture": {"input_modalities": ["audio"], "output_modalities": ["audio"]}},
        {"id": "openai/evil-embedding", "active": True,
         "architecture": {"input_modalities": ["text"], "output_modalities": ["embedding"]}},
        {"id": "deprecated/model-x", "active": False,
         "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
    ]
    o = mc.filter_openrouter_models(or_raw)
    onames = [m["name"] for m in o]
    check("A4a OpenRouter: teks -> chat_teks", any(
        m["name"] == "openai/gpt-4o-mini" and m["category"] == "chat_teks" for m in o))
    check("A4b OpenRouter: teks+gambar -> keduanya", any(
        m["name"] == "openai/gpt-4o" and m["category"] == "keduanya" for m in o))
    check("A4c OpenRouter: audio-only & embedding dibuang",
          "some/audio-only" not in onames and "openai/evil-embedding" not in onames)
    check("A4d OpenRouter: active=false dibuang", "deprecated/model-x" not in onames)

    # A5 registry filter
    check("A5a slug dikenal terfilter", len(mc.filter_for_provider("groq", groq_raw)) > 0)
    check("A5b slug asing -> kosong (tak menebak)", mc.filter_for_provider("acme-ai", groq_raw) == [])

    # A6 count_by_category
    cnt = mc.count_by_category(g)
    check("A6 hitung per kategori konsisten", sum(cnt.values()) == len(g), json.dumps(cnt))


# ============================================================
# B. INTEGRASI — endpoint sinkronisasi (live)
# ============================================================
def _user_id(created):
    for getter in (
        lambda: created.user.id,
        lambda: created.id,
        lambda: created["user"]["id"],
    ):
        try:
            return getter()
        except Exception:
            continue
    raise RuntimeError("tak bisa baca id user baru")


def integration_tests():
    section("B. INTEGRASI — backend hidup + admin")
    import httpx
    from supabase import create_client

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    client = create_client(SUPABASE_URL, ANON_KEY)

    # Buat user admin + user biasa
    created = admin.auth.admin.create_user(
        {"email": EMAIL_ADMIN, "password": PASS, "email_confirm": True}
    )
    uid_admin = _user_id(created)
    admin.table("user_profiles").update({"role": "admin"}).eq("user_id", uid_admin).execute()
    sess = client.auth.sign_in_with_password({"email": EMAIL_ADMIN, "password": PASS})
    tok_admin = sess.session.access_token

    created_u = admin.auth.admin.create_user(
        {"email": EMAIL_USER, "password": PASS, "email_confirm": True}
    )
    uid_user = _user_id(created_u)
    sess_u = client.auth.sign_in_with_password({"email": EMAIL_USER, "password": PASS})
    tok_user = sess_u.session.access_token

    H = {"Authorization": "Bearer %s" % tok_admin}

    def get(path, token=tok_admin, **kw):
        return httpx.get(BASE + path, headers={"Authorization": "Bearer %s" % token},
                         timeout=60, **kw)

    # Snapshot DB sebelum sync (openrouter)
    def _prov_rows():
        return admin.table("ai_providers").select("id,slug").execute().data or []

    provs = _prov_rows()
    by_slug = {p["slug"]: p["id"] for p in provs}
    or_id = by_slug.get("openrouter")

    def _or_models():
        rows = admin.table("ai_models").select("id,name,is_active,priority").eq(
            "provider_id", or_id).execute().data or []
        return {m["name"]: m for m in rows}

    before = _or_models()

    # B1 GET /models -> category valid
    r = get("/api/v1/admin/ai/models")
    ok = r.status_code == 200
    cats = set()
    if ok:
        for p in r.json().get("data", []):
            for m in p.get("models", []):
                cats.add(m.get("category"))
    valid = cats <= {"chat_teks", "analisis_foto", "keduanya"}
    check("B1 GET /models: model punya category valid", ok and valid,
          "status=%s kategori=%s" % (r.status_code, sorted(str(c) for c in cats)))

    # B2 available-models terklasifikasi (pakai provider openrouter — API publik)
    if or_id:
        r = get("/api/v1/admin/ai/providers/%s/available-models" % or_id)
        ok = r.status_code == 200
        models = r.json().get("models", []) if ok else []
        check("B2a available-models openrouter: 200 + ada model",
              ok and len(models) > 0, "status=%s n=%s" % (r.status_code, len(models)))
        check("B2b available-models: semua terklasifikasi & capability konsisten",
              ok and all(
                  m.get("category") in ("chat_teks", "analisis_foto", "keduanya")
                  and bool(m.get("supports_text")) + bool(m.get("supports_image")) >= 1
                  for m in models))
    else:
        check("B2a available-models openrouter: 200 + ada model", False, "provider openrouter tak ada")
        check("B2b available-models: semua terklasifikasi", False, "skip")

    # B3 tanpa token -> 401
    r = httpx.post(BASE + "/api/v1/admin/ai/providers/%s/sync-models" % (or_id or "x"),
                   timeout=30)
    check("B3 sync tanpa token -> 401", r.status_code == 401, "status=%s" % r.status_code)

    # B4 user biasa -> 403
    r = httpx.post(BASE + "/api/v1/admin/ai/providers/%s/sync-models" % (or_id or "x"),
                   headers={"Authorization": "Bearer %s" % tok_user}, timeout=30)
    check("B4 sync user biasa -> 403", r.status_code == 403, "status=%s" % r.status_code)

    # B5 provider tak ada -> 404
    r = httpx.post(BASE + "/api/v1/admin/ai/providers/%s/sync-models" % uuid.uuid4(),
                   headers=H, timeout=30)
    check("B5 sync provider tak dikenal -> 404", r.status_code == 404, "status=%s" % r.status_code)

    # B6 sync sukses openrouter (butuh >10s; timeout klien 60s)
    if or_id:
        r = httpx.post(BASE + "/api/v1/admin/ai/providers/%s/sync-models" % or_id,
                       headers=H, timeout=90)
        ok = r.status_code == 200
        summary = r.json() if ok else {}
        check("B6a sync openrouter admin -> 200 + ringkasan angka",
              ok and all(k in summary for k in ("added", "updated", "unchanged", "missing",
                                                "total_catalog", "categories")),
              "status=%s %s" % (r.status_code, json.dumps(summary)[:160]))

        after = _or_models()
        new_rows = [n for n in after if n not in before]
        check("B6b model baru masuk DB dalam keadaan NONAKTIF",
              all(after[n]["is_active"] is False for n in new_rows),
              "baru=%s" % len(new_rows))
        check("B6c model lama tidak dihapus", all(n in after for n in before))
        check("B6d is_active/priority model lama tak berubah",
              all(after[n]["is_active"] == before[n]["is_active"]
                  and after[n]["priority"] == before[n]["priority"] for n in before))
        # idempoten: sync kedua tidak menambah apa pun
        r2 = httpx.post(BASE + "/api/v1/admin/ai/providers/%s/sync-models" % or_id,
                        headers=H, timeout=90)
        if r2.status_code == 200:
            check("B6e sync ulang idempoten (added=0)", r2.json().get("added") == 0,
                  "added=%s" % r2.json().get("added"))
        else:
            check("B6e sync ulang idempoten (added=0)", False, "status=%s" % r2.status_code)
    else:
        for n in ("B6a", "B6b", "B6c", "B6d", "B6e"):
            check("B6 sync openrouter (%s)" % n, False, "provider tak ada")

    # B7 klik berulang: dua request SERENTAK (barrier) -> single-flight 409
    # atau rate limit 429. Barrier memastikan tumpang tindih — tanpa ini,
    # thread kedua bisa telat melepas request setelah yang pertama selesai
    # (katalog live ~1-2.5s) dan test jadi untung-untungan.
    if or_id:
        import threading
        import httpx as _hx

        barrier = threading.Barrier(2)
        codes: list[int] = []

        def _hit():
            barrier.wait()
            codes.append(_hx.post(
                BASE + "/api/v1/admin/ai/providers/%s/sync-models" % or_id,
                headers=H, timeout=90).status_code)

        ts = [threading.Thread(target=_hit) for _ in range(2)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        # Kunci keras: single-flight (409) atau rate limit (429) harus menolak
        # salah satu — katalog live butuh >1s, barrier = tumpang tindih pasti.
        check("B7 klik berulang serentak -> minimal satu ditolak (409/429)",
              any(c in (409, 429) for c in codes),
              "codes=%s" % codes)
    else:
        check("B7 klik berulang serentak", False, "provider tak ada")

    # B8 kebocoran kredensial: nilai key tak boleh muncul di respons mana pun
    leaked = []
    for token_env in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY"):
        v = (os.getenv(token_env) or "").strip()
        if len(v) >= 12:
            for resp in (r,):
                if v in (resp.text or ""):
                    leaked.append(token_env)
    check("B8 respons sync tidak memuat nilai API key apa pun", not leaked, str(leaked))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "--all"
    if mode in ("--unit", "--all"):
        unit_tests()
    if mode in ("--live", "--all"):
        if not (SUPABASE_URL and (SERVICE_KEY)):
            print("ENV Supabase belum lengkap — lewati integrasi live.")
        else:
            try:
                integration_tests()
            except Exception as e:
                check("Integrasi live berjalan utuh", False, "%s: %s" % (type(e).__name__, e))

    failed = [r for r in results if not r[1]]
    print("\nTOTAL: %d | PASS: %d | FAIL: %d" % (
        len(results), len(results) - len(failed), len(failed)))
    for name, _, detail in failed:
        print("  GAGAL: %s  [%s]" % (name, detail))
    sys.exit(1 if failed else 0)

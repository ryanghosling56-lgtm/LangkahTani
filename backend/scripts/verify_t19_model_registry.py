"""
LangkahTani Backend - Verifikasi Model Registry (Tahap 19).

Memeriksa apakah perbaikan data T19 sudah TERAPKAN di database live:
  1. gemini-3.6-flash -> supports_text = true
     (kalau belum, model efektif Gemini diam-diam turun ke flash-lite)
  2. meta-llama/llama-prompt-guard-2-22m -> is_active = false
     (safety classifier, bukan model chat)
  3. migration 045 tercatat di schema_migrations

Juga mencetak RINGKASAN registry + model efektif per provider, capability
image, urutan prioritas, dan vision provider — supaya efek perubahan
terlihat langsung (sebelum vs sesudah migration 045).

Pakai:
    cd backend && python -X utf8 scripts/verify_t19_model_registry.py

Exit code 0 = semua sesuai (siap), 1 = masih ada yang perlu migration 045.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / "backend" / ".env")

from app.services.ai import model_registry as mr  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def section(title: str) -> None:
    print(f"\n{title}")


# ============================================================
# 1. Isi registry apa adanya
# ============================================================
section("[1] Isi Model Registry (database live)")
data = mr._load_registry()
if not data:
    print("  (registry kosong / belum termigrasi -> backend pakai fallback env)")
else:
    slug_by_id = {p["id"]: p["slug"] for p in data["providers"]}
    print("  PROVIDERS:")
    for p in sorted(data["providers"], key=lambda x: x.get("priority", 100)):
        print(
            f"    - {p.get('slug'):11} active={str(p.get('is_active')):5} "
            f"priority={p.get('priority')}"
        )
    print("  MODELS:")
    for m in sorted(
        data["models"], key=lambda x: (slug_by_id.get(x["provider_id"], ""), x.get("priority", 100))
    ):
        flags = []
        if m.get("supports_text"):
            flags.append("text")
        if m.get("supports_image"):
            flags.append("image")
        if m.get("supports_streaming"):
            flags.append("stream")
        print(
            f"    - [{slug_by_id.get(m['provider_id'], '?'):10}] {m.get('name'):42} "
            f"active={str(m.get('is_active')):5} prio={str(m.get('priority')):4} "
            f"({','.join(flags) or '-'})"
        )

# ============================================================
# 2. Model efektif + capability (yang dipakai router sungguhan)
# ============================================================
section("[2] Efektif dipakai AI Gateway (router)")
effective = {
    "gemini": mr.get_gemini_model_effective(),
    "groq": mr.get_groq_model_effective(),
    "openrouter": mr.get_openrouter_model_effective(),
}
for slug, name in effective.items():
    print(f"    {slug:11} -> {name}")
print(f"    urutan prioritas : {mr.provider_slugs_by_priority()}")
print(f"    vision provider  : {mr.vision_provider_slug()}")
for slug in ("gemini", "groq", "openrouter"):
    print(f"    {slug:11} supports_image = {mr.model_supports_image(slug)}")

# ============================================================
# 3. Assert perbaikan data T19
# ============================================================
section("[3] Assert perbaikan data T19")

# (1) Gemini: model flash aktif harus supports_text = true
gemini_models = [
    m for p in (data or {}).get("providers", []) if p.get("slug") == "gemini"
    for m in p.get("models", [])
]
flash = next((m for m in gemini_models if m.get("name") == "gemini-3.6-flash"), None)
if flash is None:
    check("gemini-3.6-flash ada di registry", False, "baris model tidak ditemukan")
else:
    check(
        "gemini-3.6-flash supports_text = true",
        bool(flash.get("supports_text")),
        f"supports_text={flash.get('supports_text')}",
    )
check(
    "model efektif Gemini = gemini-3.6-flash (bukan flash-lite)",
    effective["gemini"] == "gemini-3.6-flash",
    str(effective["gemini"]),
)

# (2) Groq: safety classifier tidak boleh jadi kandidat chat
groq_models = [
    m for p in (data or {}).get("providers", []) if p.get("slug") == "groq"
    for m in p.get("models", [])
]
guard = next(
    (m for m in groq_models if m.get("name") == "meta-llama/llama-prompt-guard-2-22m"),
    None,
)
if guard is None:
    check("prompt-guard ada di registry (untuk diperiksa)", False, "baris model tidak ditemukan")
else:
    check(
        "prompt-guard tidak aktif sebagai model chat",
        not guard.get("is_active"),
        f"is_active={guard.get('is_active')}",
    )
check(
    "model efektif Groq = qwen (bukan prompt-guard)",
    "prompt-guard" not in str(effective["groq"]),
    str(effective["groq"]),
)

# (3) Capability image provider vision
check(
    "Gemini tetap dikenali vision-capable",
    mr.model_supports_image("gemini") is True,
    str(mr.model_supports_image("gemini")),
)

# (4) Migration 045 tercatat
section("[4] Status migrasi")
try:
    from supabase import create_client

    client = create_client(
        os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    )
    row = (
        client.table("schema_migrations")
        .select("version,name,executed_at")
        .eq("version", "045")
        .limit(1)
        .execute()
        .data
        or []
    )
    check("migration 045 tercatat di schema_migrations", bool(row), row[0]["name"] if row else "belum")
except Exception as e:  # noqa: BLE001 — laporan saja, tidak boleh menggagalkan cek data
    check("baca schema_migrations", False, f"{type(e).__name__}: {e}")

# ============================================================
# Ringkasan
# ============================================================
print("\n" + "=" * 66)
total = len(results)
passed = sum(1 for _, ok, _ in results if ok)
for name, ok, detail in results:
    if not ok:
        print(f"  GAGAL  {name}  [{detail}]")
print(f"HASIL: {passed}/{total} sesuai")
if passed == total:
    print("=> Registry T19 OK. Gemini memakai flash (bukan flash-lite),")
    print("   prompt-guard tidak jadi kandidat chat.")
else:
    print("=> Jalankan migrasi 045 di Supabase SQL Editor:")
    print("   python scripts/apply_migration.py 045")
print("=" * 66)
sys.exit(0 if passed == total else 1)

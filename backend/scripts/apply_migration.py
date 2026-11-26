"""
LangkahTani - Migration Applier (helper)
=====================================
Pola project: tidak ada CLI migration runner otomatis. Migrasi DDL dieksekusi
manual via Supabase SQL Editor. Skrip ini hanya helper agar tidak perlu
membuka file migrasi mentah — cukup:

    python backend/scripts/apply_migration.py 044

Output:
  - Jika SUPABASE_ACCESS_TOKEN + SUPABASE_PROJECT_REF ada di env -> eksekusi
    langsung via Supabase Management API (/v1/projects/:id/sql).
  - Jika tidak -> cetak SQL siap-paste + tautan SQL Editor.

Catatan:
  - Supabase REST (PostgREST) / supabase client tidak dapat mengeksekusi DDL
    (CREATE INDEX), hanya DML pada tabel.
  - Service Role Key hanya untuk auth PostgREST, bukan Management API.
  - File migrasi dirancang idempotent (CREATE INDEX IF NOT EXISTS +
    INSERT INTO schema_migrations ON CONFLICT DO NOTHING).
"""

import os
import re
import sys
from pathlib import Path

# Force UTF-8 stdout (Windows cmd default = cp1252, errors on emoji)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = ROOT / "supabase" / "migrations"

# .env ada di backend/.env
load_dotenv(ROOT / "backend" / ".env")


def resolve_sql_file(version: str) -> Path:
    """Cari file migrasi berdasarkan versi (mis. '044')."""
    prefix = f"{version}_"
    matches = sorted(MIGRATIONS_DIR.glob(f"{prefix}*.sql"))
    if not matches:
        print(f"ERROR: tidak ada file migrasi untuk versi '{version}' "
              f"di {MIGRATIONS_DIR}")
        sys.exit(1)
    return matches[0]


def try_execute_management_api(sql: str) -> bool:
    """Coba eksekusi SQL via Supabase Management API.
    Butuh SUPABASE_ACCESS_TOKEN (user PAT) + SUPABASE_PROJECT_REF.
    """
    access_token = os.environ.get("SUPABASE_ACCESS_TOKEN")
    project_ref = os.environ.get("SUPABASE_PROJECT_REF")
    if not access_token or not project_ref:
        return False

    import requests

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    payload = {"query": sql}

    url = f"https://api.supabase.com/v1/projects/{project_ref}/sql"
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=60)
        if resp.status_code == 200:
            print("✅ Eksekusi via Management API berhasil (HTTP 200).")
            return True
        print(f"⚠️  Management API gagal: HTTP {resp.status_code}\n"
              f"   Response: {resp.text[:300]}")
        return False
    except Exception as e:
        print(f"⚠️  Management API error: {type(e).__name__}: {e}")
        return False


def main():
    if len(sys.argv) < 2:
        print("Pakai: python backend/scripts/apply_migration.py <version>")
        print("Contoh: python backend/scripts/apply_migration.py 044")
        sys.exit(1)

    version = sys.argv[1]
    sql_path = resolve_sql_file(version)
    sql = sql_path.read_text(encoding="utf-8")

    print(f"📄 Migrasi: {sql_path.name}")
    print(f"   Ukuran: {len(sql)} bytes\n")

    # Coba Management API dulu
    if try_execute_management_api(sql):
        print("\n✅ Migration applied. Re-run check_migrations.py untuk verifikasi.\n")
        sys.exit(0)

    # Fallback: cetak SQL siap-paste + tautan
    supabase_url = os.environ.get("SUPABASE_URL", "https://<project-ref>.supabase.co")
    project_ref = (
        supabase_url.replace("https://", "").split(".")[0]
        if supabase_url else "<project-ref>"
    )
    sql_editor_url = f"https://supabase.com/dashboard/project/{project_ref}/sql/new"

    print("=" * 70)
    print("🔧 SQL EDITOR — SALIN & JALANKAN BLOK DI BAWAH DI Supabase SQL Editor")
    print(f"   Buka: {sql_editor_url}")
    print("=" * 70)
    print()
    print(sql)
    print()
    print("=" * 70)
    print("📌 Setelah dijalankan, verifikasi dengan:")
    print("   python backend/scripts/check_migrations.py")
    print("=" * 70)


if __name__ == "__main__":
    main()

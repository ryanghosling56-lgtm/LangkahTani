"""
LangkahTani - Cek Migrasi Pending
================================
Membandingkan file di supabase/migrations/ dengan catatan di tabel
schema_migrations (tracker, migrasi 026).

Pakai:
    python backend/scripts/check_migrations.py

Output:
    - Migrasi yang SUDAH tercatat (aman, jangan dijalankan ulang)
    - Migrasi PENDING (ada filenya, belum dicatat = perlu dijalankan)
"""

import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]           # root proyek
MIGRATIONS_DIR = ROOT / "supabase" / "migrations"

# .env ada di backend/.env
load_dotenv(ROOT / "backend" / ".env")


def get_db_versions():
    from supabase import create_client

    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        print("ERROR: SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY tidak ada di backend/.env")
        sys.exit(1)

    client = create_client(url, key)
    try:
        rows = client.table("schema_migrations").select("version, name, executed_at, notes").order("version").execute().data or []
    except Exception as e:
        msg = str(e)
        if "PGRST205" in msg or "Could not find the table" in msg:
            print("Tabel schema_migrations BELUM ADA di database.")
            print("=> Jalankan dulu: supabase/migrations/026_schema_migrations_tracker.sql di SQL Editor")
            sys.exit(1)
        print("ERROR membaca schema_migrations:", msg[:200])
        sys.exit(1)
    return {r["version"]: r for r in rows}


def get_local_migrations():
    """Ambil (version, filename) dari nama file di folder migrasi."""
    result = []
    for f in sorted(MIGRATIONS_DIR.glob("*.sql")):
        m = re.match(r"^(\d+)_", f.name)
        if m:
            result.append((m.group(1), f.name))
    return result


def main():
    local = get_local_migrations()
    db = get_db_versions()

    recorded = [v for v, _ in local if v in db]
    pending = [(v, f) for v, f in local if v not in db]
    orphan = [v for v in db if v not in {lv for lv, _ in local}]

    print(f"File migrasi lokal : {len(local)}")
    print(f"Tercatat di DB     : {len(recorded)}")
    print(f"PENDING (belum jalan) : {len(pending)}")
    print()

    if pending:
        print("=== PERLU DIJALANKAN di SQL Editor, lalu catat ===")
        for v, f in pending:
            print(f"  [{v}] {f}")
        print()
        print("Setelah menjalankan satu migrasi, catat dengan:")
        print("  INSERT INTO schema_migrations (version, name) VALUES")
        print(f"  ('{pending[0][0]}', '{pending[0][1][:-4]}');")
        print()
        print("  CATATAN (T19): pakai ON CONFLICT (version) DO NOTHING,")
        print("  atau lewati bila versinya sudah tercatat. Tanpa itu, SQL Editor")
        print("  gagal 'duplicate key value violates unique constraint' dan")
        print("  seluruh batch di-roll back.")
    else:
        print("Semua migrasi lokal sudah tercatat. Tidak ada yang pending.")

    if orphan:
        print()
        print(f"CATATAN: {len(orphan)} versi tercatat di DB tapi filenya tidak ada di folder:")
        for v in sorted(orphan):
            print(f"  [{v}] {db[v]['name']}")

    print()
    print("Riwayat (5 terakhir):")
    for v in sorted(db, reverse=True)[:5]:
        r = db[v]
        print(f"  [{v}] {r['name']}  ({(r.get('executed_at') or '')[:10]})")


if __name__ == "__main__":
    main()

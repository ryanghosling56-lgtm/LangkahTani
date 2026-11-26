"""Pemeriksa: apakah uvicorn versi terbaru SUDAH memperbaiki bug reload Windows?

Jalankan: cd backend && python -X utf8 scripts/check_uvicorn_reload_fix.py

Latar (uvicorn #2943 — ditutup "not planned"):
  BaseReload.restart() mematikan child dengan os.kill(pid, CTRL_C_EVENT)
  lalu self.process.join() TANPA timeout. Di Windows, sinyal tak sampai ke
  child multiprocessing.spawn -> join() menunggu selamanya -> --reload
  macet setelah reload pertama (workaround project: watchfiles CLI).

Skrip ini membantu memutuskan kapan PIN uvicorn==0.30.0 di requirements.txt
boleh diangkat (upgrade ke versi terbaru):
  1. Cek PyPI             : versi terbaru yang tersedia.
  2. Cek source terpasang : apakah pola bug masih ada (CTRL_C_EVENT +
     join() tanpa timeout di basereload.py).
  3. (Opsional --e2e)     : uji E2E nyata — start `uvicorn --reload`,
     sentuh file, ukur apakah "Started server process" baru muncul.

Hasil:
  exit 0  -> fix terindikasi ada  -> BOLEH upgrade (jalankan regresi dulu)
  exit 1  -> bug masih ada        -> TETAP pin + launcher uvicorn_dev.py
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))


def installed_version() -> str:
    from importlib.metadata import version

    return version("uvicorn")


def latest_pypi() -> str | None:
    try:
        with urllib.request.urlopen(
            "https://pypi.org/pypi/uvicorn/json", timeout=15
        ) as r:
            return json.load(r)["info"]["version"]
    except Exception as e:  # noqa: BLE001 — offline -> lewati pengecekan PyPI
        print(f"  (PyPI tak terjangkau: {type(e).__name__})")
        return None


def bug_pattern_in_installed_source() -> tuple[bool, str]:
    """True bila pola bug MASIH ada di source uvicorn yang terpasang.

    Pola bug: restart() memakai CTRL_C_EVENT lalu join() TANPA argumen
    timeout. Fix yang benar minimal memakai join(timeout=...) + kill paksa.
    """
    import uvicorn

    p = Path(uvicorn.__file__).parent / "supervisors" / "basereload.py"
    src = p.read_text(encoding="utf-8", errors="ignore")
    has_ctrl_c = "CTRL_C_EVENT" in src
    # blok restart(): join() polos di dalam restart (bukan join(timeout=...))
    m = re.search(r"def restart\(self\).*?(?=\n    def |\Z)", src, re.S)
    restart = m.group(0) if m else ""
    plain_join = bool(re.search(r"\.join\(\)\n", restart)) and "join(timeout=" not in restart
    return (has_ctrl_c and plain_join), f"{p.name} (ctrl_c={has_ctrl_c}, plain_join={plain_join})"


def e2e_reload_works(port: int = 8010) -> tuple[bool, str]:
    """Uji nyata: start uvicorn --reload, sentuh file, tunggu server baru.

    Log dikumpulkan via FILE (polling non-blocking — readline() pada pipe
    di Windows bisa memblokir tanpa batas waktu). Server BARU = baris
    'Started server process' kedua muncul <=25 dtk setelah file disentuh.
    """
    import threading

    tmp = BACKEND / "app" / "_reload_fix_probe.py"
    logfile = BACKEND / "_reload_fix_probe.log"
    logfile.unlink(missing_ok=True)
    logf = logfile.open("w", encoding="utf-8")
    proc = subprocess.Popen(  # noqa: S603 — argumen tetap, tanpa input user
        [
            sys.executable, "-m", "uvicorn", "app.main:app",
            "--reload", "--port", str(port), "--log-level", "info",
        ],
        cwd=BACKEND,
        stdout=logf,
        stderr=subprocess.STDOUT,
    )

    def _read_log() -> list[str]:
        logf.flush()
        try:
            return logfile.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:  # noqa: BLE001
            return []

    try:
        # 1) tunggu server awal start (maks 40 dtk)
        batas = time.monotonic() + 40
        while time.monotonic() < batas:
            if sum("Started server process" in x for x in _read_log()) >= 1:
                break
            if proc.poll() is not None:
                return False, "proses uvicorn mati saat start: " + " | ".join(_read_log()[-3:])
            time.sleep(0.5)
        else:
            return False, "server awal tidak selesai start (40s): " + " | ".join(_read_log()[-3:])

        # 2) sentuh file terpantau -> picu reload
        time.sleep(2)
        tmp.write_text('"""probe"""\n', encoding="utf-8")
        first = time.monotonic()
        while time.monotonic() - first < 25:
            if sum("Started server process" in x for x in _read_log()) >= 2:
                return True, f"reload selesai {time.monotonic() - first:.1f}s (server baru muncul)"
            time.sleep(0.5)
        tail = [x for x in _read_log() if x.strip()][-3:]
        return False, "TIDAK ada server baru setelah 25s (bug masih ada): " + " | ".join(tail)
    finally:
        tmp.unlink(missing_ok=True)
        try:
            # Matikan SELURUH pohon proses (induk + anak spawn) di Windows.
            subprocess.run(  # noqa: S603
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True, timeout=10,
            )
        except Exception:  # noqa: BLE001
            proc.kill()
        logf.close()
        logfile.unlink(missing_ok=True)


def main() -> int:
    print("== Pemeriksa fix reload Windows uvicorn (#2943) ==")
    inst = installed_version()
    print(f"  terpasang        : {inst}")
    bug, detail = bug_pattern_in_installed_source()
    print(f"  pola bug source  : {'MASIH ADA' if bug else 'TIDAK ADA'}  [{detail}]")
    latest = latest_pypi()
    if latest:
        print(f"  terbaru di PyPI  : {latest}")

    if "--e2e" in sys.argv:
        print("  uji E2E --reload :")
        ok, d = e2e_reload_works()
        print(f"    {'BERFUNGSI' if ok else 'GAGAL'} — {d}")
        if not ok:
            bug = True

    if bug:
        print("\nHASIL: bug reload Windows MASIH ADA -> TETAP pin uvicorn==0.30.0")
        print("       dan gunakan launcher scripts/uvicorn_dev.py (npm run dev:backend),")
        print("       yang mem-patch restart/shutdown agar --reload berfungsi normal.")
        return 1
    print("\nHASIL: fix terindikasi -> boleh upgrade uvicorn di requirements.txt,")
    print("       lalu WAJIB jalankan regresi browser admin (38 asersi).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

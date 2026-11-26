"""Launcher dev uvicorn dengan patch reload Windows (uvicorn #2943).

Masalah upstream (uvicorn 0.30, masih ada di 0.54; issue #2943 ditutup "not planned"):
    BaseReload.restart() mematikan child dengan os.kill(pid, CTRL_C_EVENT)
    lalu self.process.join() TANPA timeout. Di Windows, sinyal CTRL_C_EVENT
    tidak pernah sampai ke child multiprocessing.spawn (tanpa process group)
    sehingga join() menunggu selamanya -> `--reload` macet setelah reload
    pertama ("Reloading..." tanpa "Started server process" baru).

Patch lokal (file ini):
    - restart(): kirim SIGINT ke child (di Windows = TerminateProcess, terbukti
      efektif), join() DENGAN timeout, kill paksa bila masih hidup, lalu spawn
      child baru seperti aslinya.
    - shutdown(): sama (timeout + kill paksa) supaya Ctrl+C tidak menggantung
      bila ada koneksi SSE/WebSocket yang menahan child.

Pemakaian (persis seperti uvicorn, argumen sama):
    cd backend
    python -X utf8 scripts/uvicorn_dev.py app.main:app --reload --port 8000

Jika suatu saat upstream memperbaiki bug ini, cek dengan:
    python -X utf8 scripts/check_uvicorn_reload_fix.py
lalu hapus patch ini dan kembali ke `uvicorn` langsung.
"""

from __future__ import annotations

import os
import signal
import sys

# Pastikan cwd = folder backend agar "app.main:app" selalu ter-resolve,
# apa pun cwd ketika launcher dipanggil (root repo, backend, dsb).
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BACKEND_DIR)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

WIN32 = sys.platform == "win32"

if WIN32:
    import uvicorn.supervisors.basereload as _br

    _JOIN_TIMEOUT = 10.0  # detik — dulu: tanpa timeout (sumber hang)

    def _stop_child(process) -> None:
        """Hentikan child secara andal di Windows + join berbatas waktu."""
        try:
            # Di Windows Python, os.kill(pid, SIGINT) -> TerminateProcess:
            # andal untuk child multiprocessing.spawn (terbukti empiris),
            # berbeda dengan CTRL_C_EVENT yang tidak pernah sampai.
            os.kill(process.pid, signal.SIGINT)
        except OSError:
            pass
        process.join(timeout=_JOIN_TIMEOUT)
        if process.is_alive():
            process.kill()  # paksa
            process.join(timeout=5.0)

    def _restart_patched(self) -> None:
        self.is_restarting = True
        if self.process.pid is not None:
            _stop_child(self.process)
        else:
            self.process.join(timeout=_JOIN_TIMEOUT)
        self.process = _br.get_subprocess(
            config=self.config, target=self.target, sockets=self.sockets
        )
        self.process.start()

    def _shutdown_patched(self) -> None:
        if self.process.pid is not None:
            _stop_child(self.process)
        else:
            self.process.join(timeout=_JOIN_TIMEOUT)
        for sock in self.sockets:
            sock.close()
        _br.logger.info(f"Stopping reloader process [{str(self.pid)}]")

    _br.BaseReload.restart = _restart_patched
    _br.BaseReload.shutdown = _shutdown_patched


def _parse_port(argv: list[str]) -> int | None:
    """Ambil --port/-p dari argumen CLI uvicorn."""
    for i, arg in enumerate(argv):
        value: str | None = None
        if arg in ("--port", "-p") and i + 1 < len(argv):
            value = argv[i + 1]
        elif arg.startswith("--port="):
            value = arg.split("=", 1)[1]
        if value is not None:
            try:
                return int(value)
            except ValueError:
                return None
    return None


def _port_already_serving(port: int) -> bool:
    """True bila sudah ada yang menerima koneksi di port tersebut."""
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(1.0)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def main() -> None:
    """Jalankan uvicorn, tapi tolak start kedua di port yang sama.

    Di Windows SO_REUSEADDR membuat bind ke port yang SUDAH dipakai tetap
    "berhasil" tanpa error. Akibatnya beberapa server dev bisa menumpuk di
    satu port: koneksi baru diterima oleh proses yang macet, sementara proses
    lain yang sehat tidak pernah kebagian -> semua request dari browser
    menggantung (pending) tanpa pesan error, termasuk /openapi.json.
    Karena itu cek dulu, lalu berhenti dengan pesan yang jelas.
    """
    port = _parse_port(sys.argv[1:])
    if port is not None and _port_already_serving(port):
        print(
            f"[uvicorn_dev] Port {port} sudah dipakai proses lain "
            "(server dev lama yang belum mati?).\n"
            f"[uvicorn_dev] Hentikan dulu:  netstat -ano | grep :{port}"
            f"  lalu  taskkill /F /T /PID <pid>\n"
            f"[uvicorn_dev] Atau jalankan di port lain: --port {port + 1}",
            file=sys.stderr,
        )
        raise SystemExit(1)

    from uvicorn.main import main as uvicorn_main

    uvicorn_main()


if __name__ == "__main__":
    main()

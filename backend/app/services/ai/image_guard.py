"""T20 — Guard validasi gambar Chat AI (signature sniff + kepemilikan path).

Kenapa modul ini ada
--------------------
Audit Tahap 20 menemukan dua celah:
  §2  MIME dari klien dipercaya apa adanya — file executable/HTML/SVG yang
      diganti nama jadi "foto.jpg" lolos validasi.
  §8  image_path hanya dicek bentuk URL-nya, bukan MILIK SIAPA — User A
      bisa menyimpan referensi foto User B ke riwayatnya.

Audit run-1 (confirmed: plant_scans_rel_path_unanchored_marker_find)
--------------------------------------------------------------------
Pencarian penanda bucket memakai str.find() di SELURUH string, sehingga
URL host ASING yang hanya "memuat" penanda di query/fragment lolos:

  https://attacker.example/p.png?u=/storage/v1/object/public/plant-scans/<uid>/a.jpg

Karena itu URL tersebut diparse, relative path-nya diturunkan dari bagian
sesudah penanda (dimulai <uid>/...), sehingga lolos gate kepemilikan dan
hilang di riwayat, lalu dirender sebagai <img> di browser ADMIN (blind
request ke origin penyerang).

Perbaikan: validasi di-ANCHOR ke origin resmi project (scheme + host + port
harus PERSIS sama dengan SUPABASE_URL) dan prefix path bucket harus cocok
pada posisi 0. Tidak ada lagi pencarian penanda di tengah string, query/
fragment tidak pernah memengaruhi path, dan bila SUPABASE_URL belum
ter-setting modul gagal tertutup (fail-closed) alih-alih menerima apa pun.

Sengaja TANPA dependensi eksternal (tanpa Pillow): cukup magic bytes
(file signature) untuk menolak non-image, dan parsing path storage untuk
memastikan object berada di folder milik user. Dipakai oleh router chat
(validasi saat kirim) dan conversations (cleanup saat hapus — §11).

Referensi: supabase/migrations/046_plant_scans_ownership.sql
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

# Public URL object storage bucket 'plant-scans'
PLANT_SCANS_PUBLIC_MARKER = "/storage/v1/object/public/plant-scans/"

# Batas panjang URL (cocok dengan validator schema ChatRequest).
MAX_IMAGE_URL_LENGTH = 2048

# Hanya http/https; url lain (file:, javascript:, data:) langsung ditolak.
_ALLOWED_SCHEMES = {"http", "https"}

# Karakter yang TIDAK boleh muncul di relative path object:
#  '\\' -> path traversal gaya Windows  ('..\\x.jpg')
#  '%'  -> double-encoding traversal   ('%2e%2e%2f')
#  NUL  -> terminator pathname
_FORBIDDEN_PATH_CHARS = ("\\", "%", "\x00")

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")

# Brand container HEIC/HEIF (offset 8..12 setelah 'ftyp' di offset 4..8).
# 'avif' TIDAK disertakan — AVIF di luar allowlist aplikasi.
_HEIC_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1"}

# Family HEIC/HEIF dianggap setara (browser bisa melaporkan heic atau heif).
_HEIC_FAMILY = {"image/heic", "image/heif"}


def sniff_image_mime(data: bytes) -> str | None:
    """Deteksi tipe asli gambar dari file signature (magic bytes).

    Mengembalikan MIME hasil sniff, atau None bila bukan gambar yang
    didukung (termasuk executable/HTML/SVG yang menyamar sebagai foto).
    """
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":  # JPEG
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":  # PNG
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":  # WebP
        return "image/webp"
    if data[4:8] == b"ftyp" and data[8:12] in _HEIC_BRANDS:  # HEIC/HEIF
        return "image/heic"
    return None


def mime_matches(declared: str | None, sniffed: str) -> bool:
    """True bila MIME yang diklien kompatibel dengan hasil sniff.

    declared=None dianggap cocok (klien boleh tidak mengirim — hasil
    sniff yang menjadi otoritas). Mismatch (mis. klaim image/jpeg tapi
    isinya PNG/teks) = tidak cocok.
    """
    if not declared:
        return True
    if declared == sniffed:
        return True
    return declared in _HEIC_FAMILY and sniffed in _HEIC_FAMILY


def _project_base_url(explicit: str | None = None) -> str:
    """Origin resmi project Supabase tanpa trailing slash.

    Sumber: argumen eksplisit (dipakai test/alat) atau settings backend.
    String kosong berarti 'tidak terkonfigurasi' — pemanggil harus
    fail-closed, bukan menerima URL sembarang.
    """
    base = (explicit or "").strip()
    if not base:
        try:
            # import lokal: menghindari siklus import dan tidak memaksa
            # settings terbaca hanya karena modul ini diimpor.
            from ...config import get_settings

            base = (get_settings().SUPABASE_URL or "").strip()
        except Exception:
            return ""
    return base.rstrip("/")


def _origin(url: str) -> tuple[str, str, int | None] | None:
    """(scheme, host, port) lowercase dari URL, atau None bila tidak valid.

    Menolak: scheme di luar http/https, kredensial di dalam netloc
    ('https://project.supabase.co@evil.example/...'), dan host kosong.
    """
    try:
        parts = urlsplit(url)
        port = parts.port  # ValueError bila port tidak valid
    except ValueError:
        return None
    scheme = (parts.scheme or "").lower()
    if scheme not in _ALLOWED_SCHEMES:
        return None
    if "@" in (parts.netloc or ""):
        return None
    host = (parts.hostname or "").lower()
    if not host:
        return None
    return scheme, host, port


def _clean_rel_path(rel: str) -> str | None:
    """Relatif path object yang aman, atau None bila mencurigakan."""
    if not rel:
        return None
    if any(ch in rel for ch in _FORBIDDEN_PATH_CHARS):
        return None
    segments = rel.split("/")
    if any(seg in ("", ".", "..") for seg in segments):
        return None
    return rel


def plant_scans_rel_path(url: str | None, project_url: str | None = None) -> str | None:
    """Relatif path object HANYA dari URL publik bucket plant-scans PROJECT INI.

    Contoh sah:
      "https://<project>.supabase.co/storage/v1/object/public/plant-scans/u1/1.jpg"
      -> "u1/1.jpg"

    ANCHORED — semua ini harus benar:
      * scheme + host + port PERSIS sama dengan SUPABASE_URL project,
      * path diawali persis PLANT_SCANS_PUBLIC_MARKER pada posisi 0.

    Query string dan fragment TIDAK pernah diparse menjadi path, sehingga
    URL host asing yang menyisipkan penanda bucket di query/fragment
    (mis. "https://evil.example/p.png?u=/storage/v1/object/public/plant-scans/
    <uid>/a.jpg") ditolak. Path traversal, double-encoding, dan URL bertanda
    tangan (object/sign) juga ditolak.
    Bila SUPABASE_URL belum terkonfigurasi -> None (fail-closed).
    """
    if not url or not isinstance(url, str):
        return None
    raw = url.strip()
    if not raw or len(raw) > MAX_IMAGE_URL_LENGTH:
        return None
    if _CONTROL_CHARS_RE.search(raw):
        return None

    origin = _origin(raw)
    if origin is None:
        return None

    base = _project_base_url(project_url)
    if not base:
        return None  # fail-closed: tanpa origin resmi tak ada yang boleh masuk
    base_origin = _origin(base)
    if base_origin is None or origin != base_origin:
        return None  # allowlist: tepat satu origin resmi project

    try:
        path = urlsplit(raw).path
    except ValueError:
        return None
    if not path.startswith(PLANT_SCANS_PUBLIC_MARKER):
        return None
    return _clean_rel_path(path[len(PLANT_SCANS_PUBLIC_MARKER):])


def owned_rel_path(url: str | None, user_id: str, project_url: str | None = None) -> str | None:
    """Relatif path HANYA bila object milik user_id (§8) — selain itu None.

    Dua lapis: URL harus benar-benar object bucket publik plant-scans milik
    project ini (plant_scans_rel_path), DAN segmen pertama path harus user_id.
    Aman dari path traversal: segmen '..', '.', kosong, backslash, dan '%'
    (double-encoding) ditolak walau prefix user cocok.
    """
    rel = plant_scans_rel_path(url, project_url)
    if not rel or not user_id:
        return None
    segments = rel.split("/")
    if len(segments) < 2:
        return None  # wajib {user_id}/{nama_file}
    if segments[0] != user_id:
        return None
    return rel


def is_project_plant_scans_url(url: str | None, project_url: str | None = None) -> bool:
    """True bila URL adalah object publik plant-scans milik project ini.

    Dipakai validator schema ChatRequest sebagai lapis kedua (defence in
    depth) agar host asing ditolak lebih awal dengan pesan yang jelas.
    """
    return plant_scans_rel_path(url, project_url) is not None

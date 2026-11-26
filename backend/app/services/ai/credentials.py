"""LangkahTani Backend - AI Credentials (Tahap 4: Model & Provider Registry).

Credential terpusat di DB (tabel `ai_credentials`, migrasi 040) untuk AI
Gateway / Model Router. Aturan KEAMANAN yang dijamin modul ini:
  * API key DIENKRIPSI (Fernet) sebelum masuk database.
  * Nilai key TIDAK PERNAH dikirim ke frontend, TIDAK PERNAH muncul di
    response API (hanya masking `AIzaS…abcd`), TIDAK PERNAH masuk log —
    objek result selalu melewati mask_key() lebih dulu.
  * Kunci enkripsi = AI_CREDENTIAL_SECRET (fallback derive dari
    SUPABASE_SERVICE_ROLE_KEY) — rahasia backend saja.

NON-BREAKING (prinsip sama dengan model_registry):
  * Tabel belum ada / error DB / belum ada credential aktif untuk provider
    -> active_keys() kosong -> adapter FALLBACK ke API key env (.env),
    persis perilaku sebelum fitur ini ada.
  * Cache in-process TTL 30s — perubahan admin aktif maksimal 30s kemudian.

Observabilitas (Tahap 5 — Admin: Providers & API Keys):
  gateway memanggil report() secara fire-and-forget saat stream selesai/
gagal -> last_used_at & last_error terisi tanpa memengaruhi chat user.
"""
import base64
import hashlib
import threading
import time
from datetime import datetime, timezone
from typing import Any

from ..supabase import get_supabase
from .knowledge import _exec_with_retry

_CACHE_TTL = 30  # detik
_cache: dict[str, Any] = {"data": None, "at": 0.0}

# ============================================================
# Cooldown in-process per credential (T6/T12 — TANPA tabel baru)
# ============================================================
# Saat credential kena rate-limit/kuota ATAU error autentikasi (key invalid),
# credential ditandai "sedang cooling down" sehingga request BERIKUTNYA
# melewatkannya dan memilih credential/provider lain yang sehat.
# Ini menggantikan blind API-key rotation (loop coba semua key saat kuota —
# dilarang spesifikasi T6). State murni in-process: hilang saat restart,
# pulih otomatis saat TTL habis — backward compatible, nol migrasi.
_COOLDOWN_TTL = {"quota": 120.0, "auth": 600.0}  # detik
_cooldown: dict[str, tuple[str, float]] = {}  # credential_id -> (kind, expires_at)


def classify_failure(error: str | None) -> str | None:
    """Klasifikasi error provider -> "quota" | "auth" | None (tanpa jaringan).

    String-matching pada pesan error ternormalisasi (str() identik aslinya):
      quota -> rate limit / 429 / kuota habis  -> cooldown singkat
      auth  -> 401/403 / API key invalid        -> cooldown panjang
    Error lain (timeout, 5xx, dsb.) TIDAK meng-cooldown credential —
    cukup dicatat sebagai last_error oleh report().
    """
    e = (error or "").lower()
    if not e:
        return None
    if any(k in e for k in (
        "429", "rate limit", "rate_limit", "quota", "resource_exhausted",
        "resource exhausted", "too many requests",
    )):
        return "quota"
    if any(k in e for k in (
        "401", "403", "api key not valid", "invalid api key", "invalid_api_key",
        "unauthenticated", "permission_denied", "permission denied",
        "api key tidak valid", "api_key_invalid", "incorrect api key",
    )):
        return "auth"
    return None


def _cooling_ids() -> set[str]:
    """Credential yang sedang cooldown (expired otomatis dibersihkan)."""
    if not _cooldown:
        return set()
    now = time.monotonic()
    expired = [cid for cid, (_, exp) in _cooldown.items() if now >= exp]
    for cid in expired:
        _cooldown.pop(cid, None)
    return set(_cooldown)


def cooldown_info() -> dict[str, dict]:
    """Info cooldown LIVE per credential (untuk tampilan admin).

    Returns: {credential_id: {kind: 'quota'|'auth', remaining_s: int}}
    Entry expired ikut dibersihkan (efek samping sama dengan _cooling_ids).
    """
    now = time.monotonic()
    expired = [cid for cid, (_, exp) in _cooldown.items() if now >= exp]
    for cid in expired:
        _cooldown.pop(cid, None)
    return {
        cid: {"kind": kind, "remaining_s": max(0, int(exp - now))}
        for cid, (kind, exp) in _cooldown.items()
    }


def clear_cooldown(credential_ids: list[str]) -> None:
    """Cabut tanda cooldown (dipanggil saat credential berhasil dipakai)."""
    for cid in credential_ids:
        _cooldown.pop(cid, None)


class CredentialsUnavailable(Exception):
    """Tabel credential belum tersedia (migrasi 040 belum dijalankan) / DB error."""


# ============================================================
# Enkripsi & masking (murni lokal — tanpa jaringan)
# ============================================================
_fern: Any = None
_fern_lock = threading.Lock()


def _fernet():
    """Fernet dgn kunci derive dari rahasia backend (sekali bootstrap)."""
    global _fern
    if _fern is None:
        with _fern_lock:
            if _fern is None:
                from cryptography.fernet import Fernet

                from ...config import get_settings

                s = get_settings()
                secret = (s.AI_CREDENTIAL_SECRET or "").strip() or (
                    s.SUPABASE_SERVICE_ROLE_KEY or s.SUPABASE_KEY or "langkahtani-dev"
                )
                key = base64.urlsafe_b64encode(
                    hashlib.sha256(secret.encode("utf-8")).digest()
                )
                _fern = Fernet(key)
    return _fern


def encrypt_key(plain: str) -> str:
    """Enkripsi API key untuk disimpan ke kolom api_key_encrypted."""
    return _fernet().encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_key(token: str) -> str:
    """Balikkan API key dari ciphertext (HANYA di dalam backend)."""
    return _fernet().decrypt(token.encode("ascii")).decode("utf-8")


def mask_key(key: str) -> str:
    """Masking untuk ditampilkan admin: `AIzaS…abcd`.

    Nilai asli TIDAK PERNAH keluar dari fungsi ini — response API, log, dan
    UI hanya menerima hasil mask_key().
    """
    k = (key or "").strip()
    if not k:
        return ""
    if len(k) <= 10:
        return "*" * len(k)
    return f"{k[:5]}…{k[-4:]}"


# ============================================================
# Primitive DB (satu-satunya titik sentuh jaringan — patchable di test)
# ============================================================
def _fetch_rows() -> tuple[list[dict], list[dict]]:
    """Ambil (providers, credentials). Melempar bila tabel belum ada."""
    sb = get_supabase()

    def _qp():
        return sb.table("ai_providers").select("id,slug").order("priority")

    def _qc():
        return (
            sb.table("ai_credentials")
            .select("*")
            .order("priority")
            .order("created_at")
        )

    return (_exec_with_retry(_qp).data or [], _exec_with_retry(_qc).data or [])


def _insert_row(row: dict) -> dict:
    res = get_supabase().table("ai_credentials").insert(row).execute()
    return (res.data or [None])[0] or row


def _update_row(row_id: str, patch: dict) -> list[dict]:
    res = (
        get_supabase()
        .table("ai_credentials")
        .update(patch)
        .eq("id", row_id)
        .execute()
    )
    return res.data or []


def _delete_row(row_id: str) -> list[dict]:
    res = (
        get_supabase().table("ai_credentials").delete().eq("id", row_id).execute()
    )
    return res.data or []


def _update_many(patches: list[dict]) -> None:
    for p in patches:
        rid = p["id"]
        body = {k: v for k, v in p.items() if k != "id"}
        _update_row(rid, body)


# ============================================================
# Cache load
# ============================================================
def _load() -> dict | None:
    """Muat (providers + credentials) dengan cache. None = tabel tak ada / DB error."""
    now = time.monotonic()
    if _cache["data"] is not None and now - _cache["at"] < _CACHE_TTL:
        return _cache["data"]
    try:
        provs, creds = _fetch_rows()
        _cache["data"] = {"providers": provs, "credentials": creds}
        _cache["at"] = now
        return _cache["data"]
    except Exception as e:  # noqa: BLE001 — tabel belum dimigrasi / DB error
        print(f"[AICred] fallback ke env key: {type(e).__name__}: {str(e)[:80]}")
        _cache["data"] = None
        _cache["at"] = now
        return None


def invalidate_cache() -> None:
    """Paksa muat ulang (dipanggil admin mengubah credential)."""
    _cache["data"] = None
    _cache["at"] = 0.0


# ============================================================
# Resolusi key untuk gateway/adapter
# ============================================================
def active_keys(slug: str) -> list[tuple[str, str]]:
    """(LEGACY) Credential ADMIN aktif provider ini -> [(credential_id, api_key_plain)].

    Urut priority; korup/cooldown dilewati; tanpa exception. TIDAK memuat
    jalur environment (lihat resolve_provider_credentials untuk terpadu).
    """
    try:
        data = _load()
        if not data:
            return []
        slug_by_id = {p["id"]: p.get("slug") for p in data["providers"]}
        cooling = _cooling_ids()
        rows = [
            r
            for r in data["credentials"]
            if r.get("is_active")
            and r.get("source", "admin") == "admin"
            and slug_by_id.get(r.get("provider_id")) == slug
            and r.get("id") not in cooling
        ]
        rows.sort(key=lambda r: (r.get("priority") or 100, r.get("created_at") or ""))
        out: list[tuple[str, str]] = []
        for r in rows:
            try:
                out.append((r["id"], decrypt_key(r["api_key_encrypted"])))
            except Exception:  # noqa: BLE001 — token korup / secret berubah
                continue
        return out
    except Exception:  # noqa: BLE001 — defensif: chat tidak boleh rusak
        return []


# ============================================================
# Bootstrap credential environment (.env -> registry, TANPA secret di DB)
# ============================================================
# Env rows menyimpan NAMA var saja (api_key_env, mis. GEMINI_API_KEY) —
# nilai key TIDAK pernah disalin ke database; adapter membaca .env saat
# stream berjalan (rotasi .env langsung efektif).
_ENV_REF: dict[str, tuple[str, Any]] = {
    "gemini": ("GEMINI_API_KEY", None),
    "groq": ("GROQ_API_KEY", None),
    "openrouter": ("OPENROUTER_API_KEY", None),
}


def _env_keys_fn(slug: str):
    """Resolver NILAI key env provider (lazy import — tanpa siklus modul)."""
    ref = _ENV_REF.get(slug)
    if not ref:
        return None
    if ref[1] is None:
        from .config import get_gemini_keys, get_groq_keys, get_openrouter_keys  # noqa: E402

        if slug == "gemini":
            fn = get_gemini_keys
        elif slug == "openrouter":
            fn = get_openrouter_keys
        else:
            fn = get_groq_keys
        _ENV_REF[slug] = (ref[0], fn)
    return _ENV_REF[slug][1]


def _env_fingerprint(slug: str, varname: str) -> str:
    """Identifier stabil untuk dedup bootstrap (slug:varname — tanpa key)."""
    return hashlib.sha256(f"{slug}:{varname}".encode("utf-8")).hexdigest()[:32]


def bootstrap_environment_credentials(_sync: bool = False) -> dict:
    """Daftarkan credential .env ke registry sebagai baris 'environment'.

    Idempotent: dedup via env_fingerprint (slug:varname) + unique index DB;
    startup berikutnya TIDAK membuat duplikat. Nama bawaan 'Gemini Utama' /
    'Groq Utama', priority 1, aktif. Gagal (tabel belum dimigrasi 042,
    DB down, env kosong) = no-op aman — gateway tetap jalan via fallback
    env jalur lama. TANPA menyimpan nilai key apa pun ke DB.
    """
    summary = {"registered": [], "skipped": [], "errors": []}
    try:
        data = _load()
        if not data:
            summary["errors"].append("registry-unavailable")
            return summary
        slug_by_id = {p.get("slug"): p["id"] for p in data["providers"]}
        existing = {
            r.get("env_fingerprint")
            for r in data["credentials"]
            if r.get("source") == "environment" and r.get("env_fingerprint")
        }
        for slug, (varname, _fn) in _ENV_REF.items():
            provider_id = slug_by_id.get(slug)
            if not provider_id:
                summary["skipped"].append(f"{slug}:provider-tidak-ada")
                continue
            fp = _env_fingerprint(slug, varname)
            if fp in existing:
                summary["skipped"].append(f"{slug}:sudah-terdaftar")
                continue
            keys_fn = _env_keys_fn(slug)
            if not (keys_fn() or []) if keys_fn else True:
                summary["skipped"].append(f"{slug}:env-kosong")
            else:
                try:
                    row = _insert_row({
                        "provider_id": provider_id,
                        "name": "Gemini Utama" if slug == "gemini" else f"{slug.title()} Utama",
                        "api_key_encrypted": "",  # TIDAK menyimpan nilai key
                        "api_key_env": varname,
                        "env_fingerprint": fp,
                        "source": "environment",
                        "is_active": True,
                        "priority": 1,
                    })
                    summary["registered"].append(row.get("id") or slug)
                except Exception as e:  # noqa: BLE001 — 042 belum jalan dsb.
                    summary["errors"].append(f"{slug}:{type(e).__name__}")
        if summary["registered"]:
            invalidate_cache()
    except Exception as e:  # noqa: BLE001 — bootstrap tak boleh bikin start gagal
        summary["errors"].append(type(e).__name__)
    return summary


def resolve_provider_credentials(slug: str) -> list[tuple[str, str]]:
    """SELEKSI TERPADU credential provider -> [(credential_id, api_key_plain)].

    Sumber terpadu Credential Registry (urut priority, kecil = dulu):
      * source='environment' -> nilai key DIBACA DARI .env saat ini
        (DB hanya menyimpan NAMA var — rotasi .env langsung efektif);
      * source='admin'       -> nilai key terenkripsi di DB (backup).
    Filter sama untuk semua: is_active + cooldown error/rate-limit (T6).
    TIDAK PERNAH melempar; bila registry kosong/tak ada -> [] (adapter
    fallback env jalur lama — perilaku lama utuh).
    """
    try:
        data = _load()
        if not data:
            return []
        slug_by_id = {p["id"]: p.get("slug") for p in data["providers"]}
        cooling = _cooling_ids()
        rows = [
            r
            for r in data["credentials"]
            if r.get("is_active")
            and slug_by_id.get(r.get("provider_id")) == slug
            and r.get("id") not in cooling
        ]
        rows.sort(key=lambda r: (r.get("priority") or 100, r.get("created_at") or ""))
        out: list[tuple[str, str]] = []
        for r in rows:
            try:
                if r.get("source") == "environment" and r.get("api_key_env"):
                    keys_fn = _env_keys_fn(slug)
                    keys = (keys_fn() or []) if keys_fn else []  # .env SAAT INI
                    if keys:
                        out.append((r["id"], keys[0]))
                else:
                    out.append((r["id"], decrypt_key(r["api_key_encrypted"])))
            except Exception:  # noqa: BLE001 — korup/secret berubah -> lewati
                continue
        return out
    except Exception:  # noqa: BLE001 — defensif: chat tidak boleh rusak
        return []


# ============================================================
# Tampilan admin (SELALU masked — tidak ada plaintext)
# ============================================================
def _mask_row(r: dict, slug_by_id: dict) -> dict:
    cooling = cooldown_info()
    cd = cooling.get(r.get("id") or "")
    source = r.get("source") or "admin"
    if source == "environment":
        # Baris env: nilai key TIDAK ada di DB — tampilkan nama var saja.
        masked = f"env:{r.get('api_key_env') or '?'}"
    else:
        try:
            masked = mask_key(decrypt_key(r["api_key_encrypted"]))
        except Exception:  # noqa: BLE001
            masked = "(tidak terbaca — masukkan ulang key)"
    return {
        "id": r.get("id"),
        "provider_id": r.get("provider_id"),
        "provider_slug": slug_by_id.get(r.get("provider_id")),
        "name": r.get("name") or "",
        "key_masked": masked,
        "source": source,
        "api_key_env": r.get("api_key_env") or "",
        # Guard UI: baris env tidak boleh dihapus / rotasi key via Admin
        # (boleh atur status & priority).
        "editable": source == "admin",
        "deletable": source == "admin",
        "project_id": r.get("project_id") or "",
        "is_active": bool(r.get("is_active", True)),
        "priority": r.get("priority", 100),
        "last_used_at": r.get("last_used_at"),
        "last_error": r.get("last_error"),
        # Status LIVE: sehat (tanpa cooldown) / cooldown quota/auth + sisa detik
        "status": "cooldown" if cd else "healthy",
        "cooldown_kind": cd["kind"] if cd else None,
        "cooldown_remaining_s": cd["remaining_s"] if cd else 0,
        "created_at": r.get("created_at"),
    }


def list_masked(provider_id: str | None = None) -> tuple[list[dict], bool]:
    """Daftar credential (MASKED) untuk Admin. Returns (rows, table_ok).

    table_ok=False = migrasi 040 belum dijalankan / DB error.
    """
    data = _load()
    if data is None:
        return [], False
    slug_by_id = {p["id"]: p.get("slug") for p in data["providers"]}
    rows = data["credentials"]
    if provider_id:
        rows = [r for r in rows if r.get("provider_id") == provider_id]
    return [_mask_row(r, slug_by_id) for r in rows], True


# ============================================================
# CRUD admin
# ============================================================
def create_credential(
    provider_id: str,
    name: str,
    api_key: str,
    project_id: str = "",
    priority: int = 100,
    is_active: bool = True,
) -> dict:
    """Simpan credential BARU — api_key dienkripsi dulu, response masked."""
    name = (name or "").strip()
    key = (api_key or "").strip()
    if not name:
        raise ValueError("Nama credential wajib diisi")
    if len(key) < 8:
        raise ValueError("API key terlalu pendek")

    data = _load()
    if data is None:
        raise CredentialsUnavailable(
            "Tabel ai_credentials belum tersedia — jalankan migrasi "
            "040_ai_credentials.sql di SQL Editor dulu"
        )
    prov_ids = {p["id"] for p in data["providers"]}
    if provider_id not in prov_ids:
        # Cache 30s bisa ketinggalan provider yang baru dibuat di LUAR modul
        # ini (endpoint provider / service client) -> refresh SEKALI dulu
        # sebelum menolak, agar "Provider tidak ditemukan" (404) tidak
        # pernah palsu. Provider yang memang tak ada -> 404 seperti biasa.
        invalidate_cache()
        data = _load()
        if data is None:
            raise CredentialsUnavailable(
                "Tabel ai_credentials belum tersedia — jalankan migrasi "
                "040_ai_credentials.sql di SQL Editor dulu"
            )
        prov_ids = {p["id"] for p in data["providers"]}
    if provider_id not in prov_ids:
        raise LookupError("Provider tidak ditemukan")

    row = _insert_row(
        {
            "provider_id": provider_id,
            "name": name,
            "api_key_encrypted": encrypt_key(key),
            "project_id": (project_id or "").strip(),
            "priority": int(priority),
            "is_active": bool(is_active),
        }
    )
    invalidate_cache()
    slug_by_id = {p["id"]: p.get("slug") for p in data["providers"]}
    return _mask_row(row, slug_by_id)


def get_credential_secret(credential_id: str) -> tuple[str, str] | None:
    """Ambil (slug_provider, api_key_plain) SATU credential untuk tes admin.

    KHUSUS endpoint 'Tes Provider' (admin terautentikasi). Plaintext TIDAK
    pernah dikirim ke browser — hanya dipakai server-side untuk panggilan
    test ke provider. Baris env -> nilai dibaca dari .env saat ini.
    Returns None bila credential tidak ada / tidak aktif / tidak bisa dibaca.
    """
    try:
        data = _load()
        if not data:
            return None
        slug_by_id = {p["id"]: p.get("slug") for p in data["providers"]}
        for r in data["credentials"]:
            if r.get("id") != credential_id:
                continue
            if not r.get("is_active", True):
                return None
            slug = slug_by_id.get(r.get("provider_id")) or ""
            try:
                if r.get("source") == "environment" and r.get("api_key_env"):
                    keys_fn = _env_keys_fn(slug)
                    keys = (keys_fn() or []) if keys_fn else []
                    return (slug, keys[0]) if keys else None
                enc = r.get("api_key_encrypted")
                if not enc:
                    return None
                return (slug, decrypt_key(enc))
            except Exception:
                return None
        return None
    except Exception:
        return None


def update_credential(credential_id: str, **fields) -> dict:
    """Ubah credential; api_key kosong/None = TIDAK dirotasi.

    Guard credential ENVIRONMENT: nilai key milik .env — rotasi api_key
    via Admin ditolak (ubah di .env); nama/priority/status boleh diatur.
    """
    data = _load()
    src_by_id = {
        r.get("id"): (r.get("source") or "admin")
        for r in (data or {}).get("credentials", [])
    }
    if src_by_id.get(credential_id) == "environment" and fields.get("api_key") is not None:
        raise ValueError(
            "Credential environment dibaca dari .env — rotasi key via Admin "
            "ditolak. Perbarui nilai di .env lalu restart backend."
        )

    patch: dict = {}
    if fields.get("name") is not None:
        name = fields["name"].strip()
        if not name:
            raise ValueError("Nama credential wajib diisi")
        patch["name"] = name
    if fields.get("api_key") is not None:
        key = fields["api_key"].strip()
        if len(key) < 8:
            raise ValueError("API key terlalu pendek")
        patch["api_key_encrypted"] = encrypt_key(key)  # rotasi -> enkripsi ulang
    if fields.get("project_id") is not None:
        patch["project_id"] = fields["project_id"].strip()
    if fields.get("priority") is not None:
        patch["priority"] = int(fields["priority"])
    if fields.get("is_active") is not None:
        patch["is_active"] = bool(fields["is_active"])
    if not patch:
        raise ValueError("Tidak ada perubahan")

    try:
        rows = _update_row(credential_id, patch)
    except Exception as e:  # noqa: BLE001
        raise CredentialsUnavailable("Gagal mengubah credential (cek migrasi 040)") from e
    if not rows:
        raise LookupError("Credential tidak ditemukan")
    invalidate_cache()

    data = _load() or {"providers": []}
    slug_by_id = {p["id"]: p.get("slug") for p in data["providers"]}
    return _mask_row(rows[0], slug_by_id)


def delete_credential(credential_id: str) -> None:
    """Hapus credential Admin. Credential ENVIRONMENT tidak boleh dihapus
    via Admin (milik .env — matikan lewat status/toggle bila perlu)."""
    data = _load()
    src_by_id = {
        r.get("id"): (r.get("source") or "admin")
        for r in (data or {}).get("credentials", [])
    }
    if src_by_id.get(credential_id) == "environment":
        raise ValueError(
            "Credential environment tidak dapat dihapus via Admin — "
            "kelola lewat status aktif/nonaktif atau hapus variabel di .env"
        )
    try:
        rows = _delete_row(credential_id)
    except Exception as e:  # noqa: BLE001
        raise CredentialsUnavailable("Gagal menghapus credential (cek migrasi 040)") from e
    if not rows:
        raise LookupError("Credential tidak ditemukan")
    invalidate_cache()


# ============================================================
# Laporan pemakaian (fire-and-forget dari gateway)
# ============================================================
def _apply_report(patches: list[dict]) -> None:
    try:
        _update_many(patches)
    except Exception as e:  # noqa: BLE001 — logging TIDAK boleh memengaruhi chat
        print(f"[AICred] report gagal (abaikan): {type(e).__name__}")


def report(
    credential_ids: list[str],
    ok: bool,
    error: str | None = None,
    *,
    _sync: bool = False,
) -> None:
    """Catat last_used_at (sukses) / last_error (gagal) — tanpa menghambat stream.

    T12: bila error terklasifikasi rate-limit/kuota -> credential di-cooldown
    singkat; bila key invalid (auth) -> cooldown panjang. Request berikutnya
    melewati credential ini (state in-process, otomatis pulih). Sukses ->
    cooldown dicabut. Thread background; kegagalan diabaikan.
    """
    if not credential_ids:
        return
    now = datetime.now(timezone.utc).isoformat()
    patches = []
    kind = None if ok else classify_failure(error)
    for cid in credential_ids:
        p: dict = {"id": cid, "last_used_at": now}
        if not ok and error:
            p["last_error"] = str(error)[:200]
        patches.append(p)
    # State rate-limit/error (in-process) — dilakukan SEBELUM thread agar
    # request berikutnya langsung melewati credential bermasalah.
    try:
        if ok:
            clear_cooldown(list(credential_ids))
        elif kind:
            exp = time.monotonic() + _COOLDOWN_TTL[kind]
            for cid in credential_ids:
                _cooldown[cid] = (kind, exp)
    except Exception:  # noqa: BLE001 — state tak boleh memengaruhi chat
        pass
    if _sync:
        _apply_report(patches)
        return
    try:
        threading.Thread(target=_apply_report, args=(patches,), daemon=True).start()
    except Exception:  # noqa: BLE001
        pass

"""
LangkahTani - Shared Bearer token verification (Supabase access token)
======================================================================

Satu tempat verifikasi token untuk SEMUA router (chat, harvest, admin):

  1. FAST PATH (utama): verifikasi kriptografis LOkal via JWKS cache —
     tanda tangan ES256/HS256 + exp + audience "authenticated" dicek tanpa
     panggilan jaringan per request (~1ms). JWKS di-fetch sekali lalu
     di-cache (refresh otomatis saat kid tak dikenal).
  2. FALLBACK: verifikasi ke GoTrue /auth/v1/user (pola lama) bila JWKS
     gagal (mis. offline / klien JWKS belum siap).

Kenapa dipindah ke sini:
  - Sebelumnya chat.py punya implementasi JWKS sendiri, sementara harvest &
    admin masih memanggil GoTrue per request (~250-400ms RTT tiap request).
    Dengan helper bersama, harvest/admin ikut cepat DAN perilaku keamanan
    identik: token palsu/expired tetap 401.

KEAMANAN: modul ini TIDAK mengubah logika verifikasi — hanya memusatkan.
Tidak pernah mencatat token/secret ke log.
"""
from __future__ import annotations

import asyncio

from ..config import get_settings

# Cache JWKS in-process (per event loop tidak diperlukan — PyJWKClient
# sendiri thread-safe untuk pembacaan setelah warm-up).
_jwks_client = None


async def verify_token_to_user_id(token: str) -> str | None:
    """
    Verifikasi Bearer token Supabase -> user_id (sub), atau None bila
    invalid/expired/tidak dapat diverifikasi.

    [T24 §11] Membungkus _verify_token_inner: token yang DITOLAK dicatat
    sebagai event keamanan `auth_failure` (alasan saja — TIDAK PERNAH isi
    token/JWT-nya) + counter metrik, agar upaya token palsu/kedaluwarsa
    terpantau tanpa membuka celah informasi.
    """
    if not token:
        return None
    user_id = await _verify_token_inner(token)
    if not user_id:
        try:
            from . import observability as obs
            import logging

            obs.log_event(
                logging.WARNING, "auth_failure",
                reason="invalid_or_expired_token", logger="auth",
            )
            obs.metrics.inc("security.token_rejected")
        except Exception:  # noqa: BLE001 — logging tak boleh merusak auth
            pass
    return user_id


async def _verify_token_inner(token: str) -> str | None:
    """Verifikasi token (impl asli — dulu bernama verify_token_to_user_id)."""
    if not token:
        return None
    settings = get_settings()
    if not settings.SUPABASE_URL:
        return None

    # ---------- Fast path: JWKS lokal ----------
    try:
        global _jwks_client
        import jwt  # PyJWT

        if _jwks_client is None:
            _jwks_client = jwt.PyJWKClient(
                f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json",
                cache_keys=True,
            )
        signing_key = await asyncio.to_thread(
            _jwks_client.get_signing_key_from_jwt, token
        )
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "HS256"],
            audience="authenticated",
            # clock skew client/server: 'iat' bisa beberapa detik di masa depan
            leeway=30,
        )
        user_id = payload.get("sub")
        if user_id:
            return str(user_id)
    except Exception:
        pass  # JWKS gagal (mis. offline) -> fallback GoTrue di bawah

    # ---------- Fallback: GoTrue (keep-alive, tanpa TLS handshake ulang) ----------
    if not settings.SUPABASE_KEY:
        return None
    try:
        from .gotrue import get_gotrue_client

        client = get_gotrue_client()
        resp = await client.get(
            f"{settings.SUPABASE_URL}/auth/v1/user",
            headers={
                "apikey": settings.SUPABASE_KEY,
                "Authorization": f"Bearer {token}",
            },
        )
        if resp.status_code == 200:
            user_id = resp.json().get("id")
            return str(user_id) if user_id else None
    except Exception:
        return None
    return None

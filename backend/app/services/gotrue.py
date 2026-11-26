"""
LangkahTani Backend - Shared GoTrue (Supabase Auth) client
==========================================================

Masalah yang diperbaiki:
  Router (admin.py, harvest.py, auth.py, chat.py) sebelumnya membuat
  `httpx.AsyncClient` BARU untuk setiap request verifikasi token ->
  TCP + TLS handshake ulang ke Supabase GoTrue tiap request (ratusan ms),
  dan klien lama tidak pernah di-close (resource leak perlahan).

Solusi:
  Satu AsyncClient keep-alive bersama per event loop (mirip pola
  _provider_clients di providers.py): dibuat sekali, dipakai ulang semua
  verifikasi token. Kecepatan verifikasi naik drastis setelah koneksi
  pertama (handshake hanya sekali).

Catatan keamanan:
  Modul ini TIDAK mengubah logika verifikasi — tetap server-side check ke
  GoTrue /auth/v1/user; token invalid tetap ditolak 401.
"""

from __future__ import annotations

import asyncio
from typing import Optional

import httpx

from ..config import get_settings

_clients: "dict[asyncio.AbstractEventLoop, httpx.AsyncClient]" = {}


def get_gotrue_client() -> httpx.AsyncClient:
    """
    Klien httpx keep-alive bersama per event loop.

    Panggilan berikutnya memakai ulang koneksi (tanpa TCP+TLS handshake).
    Cleanup best-effort saat loop diganti (dev reload): klien lama dijadwalkan
    close di loop lamanya bila memungkinkan.
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None  # dipanggil di luar async context (jarang) -> tanpa cache

    if loop is not None and loop in _clients:
        return _clients[loop]

    client = httpx.AsyncClient(
        timeout=httpx.Timeout(10.0),
        limits=httpx.Limits(max_keepalive_connections=10, keepalive_expiry=300.0),
    )

    if loop is not None:
        # Tutup klien lama (best-effort) saat loop berubah (hot reload dev).
        old = _clients.get(loop)
        if old is not None:
            async def _aclose(c: httpx.AsyncClient = old) -> None:
                try:
                    await c.aclose()
                except Exception:
                    pass
            try:
                loop.create_task(_aclose())
            except Exception:
                pass
        _clients[loop] = client
    return client


async def gotrue_verify_token(token: str) -> Optional[dict]:
    """
    Verifikasi Bearer token ke GoTrue /auth/v1/user (server-side).

    Returns dict user GoTrue bila valid, None bila token invalid/expired/
    GoTrue tidak dapat dihubungi. Panggilan memakai klien keep-alive bersama
    sehingga verifikasi berulang murah (tanpa handshake ulang).
    """
    settings = get_settings()
    if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
        return None
    try:
        client = get_gotrue_client()
        resp = await client.get(
            f"{settings.SUPABASE_URL}/auth/v1/user",
            headers={
                "apikey": settings.SUPABASE_KEY,
                "Authorization": f"Bearer {token}",
            },
        )
        if resp.status_code == 200:
            return resp.json()
        return None
    except Exception:
        return None

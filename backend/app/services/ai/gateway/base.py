"""LangkahTani Backend - AI Gateway: abstraksi provider (TAHAP 2).

Endpoint Chat AI TIDAK boleh memanggil SDK/layanan provider secara langsung.
Seluruh interaksi melewati rantai:

    Chat API -> AIGateway (routing, fallback, breaker) -> AIProvider -> providers.py (SDK)

Menambah provider baru TANPA menyentuh Chat AI:
  1. tulis adapter (subclass AIProvider) — SDK/REST HANYA di adapter itu
  2. daftarkan di gateway/registry.py (build_default_registry)
  3. (opsional) tambah heuristik mode di services/ai/router.py
  chat.py, UI Chat AI, dan komponen lain TIDAK perlu diubah.

KEAMANAN: API key tidak pernah disimpan di objek adapter, tidak pernah
dikirim ke frontend, dan tidak pernah masuk ke str(error)/log — nilai key
hanya dibaca dari backend env lewat services/ai/config.py saat stream
dipanggil.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator


@dataclass(frozen=True)
class ProviderCapabilities:
    """Kemampuan teknis provider — dasar Smart Router memilih kandidat."""

    streaming: bool = True
    image: bool = False  # bisa menerima gambar (vision)


class ProviderError(Exception):
    """Error provider.

    PENTING: str() SELALU identik dengan pesan error aslinya, sehingga
    klasifikasi kuota (circuit breaker), log backend, dan pesan yang
    dicatat admin tetap sama persis dengan perilaku sebelum migrasi.
    """


class ProviderQuotaError(ProviderError):
    """429 / rate limit / kuota habis.

    Diperlakukan khusus oleh gateway: TIDAK di-retry (kuota tidak pulih
    dalam hitungan detik) dan berhak melumpuhkan provider via circuit
    breaker dengan (provider, error)-nya sendiri.
    """


class VisionUnavailable(ProviderError):
    """Permintaan berfoto tapi tidak ada provider vision yang aktif.

    Ditangkap endpoint Chat AI -> HTTP 503 ramah (bukan error teknis).
    """


class AIProvider(ABC):
    """Interface tunggal provider AI (adapter Gemini/Groq/masa depan).

    Interface ini adalah satu-satunya bentuk provider yang dikenal gateway.
    Subclass menghidupkan SDK provider masing-masing di belakang interface.
    """

    # Identitas — slug dipakai di meta event, riwayat, usage log, breaker.
    slug: str = ""
    label: str = ""
    capabilities: ProviderCapabilities = ProviderCapabilities()

    @abstractmethod
    def is_available(self) -> bool:
        """True bila credential provider terpasang di backend (env).

        Jangan pernah menaruh nilai key di atribut/return — cukup bool.
        """

    @abstractmethod
    def resolve_model(self) -> str | None:
        """Model efektif provider ini (admin registry -> fallback env)."""

    @abstractmethod
    def stream(
        self,
        messages: list[dict],
        *,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> AsyncIterator[str]:
        """Streaming token sebagai potongan teks (delta).

        Error yang keluar WAJIB sudah dinormalisasi ke ProviderError
        (lihat adapters.normalize_error) dengan str() identik aslinya.
        """

    async def chat(
        self,
        messages: list[dict],
        *,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> str:
        """Versi non-streaming: gabungkan semua delta (default interface)."""
        parts: list[str] = []
        async for chunk in self.stream(messages, image_bytes=image_bytes, mime_type=mime_type):
            parts.append(chunk)
        return "".join(parts)

    async def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str = "image/jpeg",
        context: str | None = None,
    ) -> dict:
        """Analisis gambar terstruktur (JSON) — bila capability.image."""
        raise ProviderError(f"Provider '{self.slug}' belum mendukung analyze_image()")

    def last_usage(self) -> dict:
        """Statistik token stream terakhir ({"input": .., "output": ..})."""
        return {}

    def report_status(self, ok: bool, error: str | None = None) -> None:
        """Laporan pemakaian credential (Tahap 4) — default no-op.

        Gateway memanggil setiap stream selesai (ok=True) atau gagal
        (ok=False + pesan error); adapter yang punya credential mengisi
        last_used_at / last_error di Admin > Providers & API Keys.
        WAJIB tidak pernah melempar — logging tak boleh memengaruhi chat.
        """

    def __repr__(self) -> str:
        # Sengaja minimal: hanya identitas — TIDAK PERNAH memuat API key.
        return f"<{type(self).__name__} slug={self.slug!r}>"

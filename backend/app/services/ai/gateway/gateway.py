"""LangkahTani Backend - AI Gateway (TAHAP 2-3): orkestrasi provider.

ALUR SATU REQUEST CHAT AI (Tahap 3 — service utama tunggal):

    User -> POST /api/v1/ai/chat -> AI Gateway
        -> Request Classification   (classify: mode + capability wajib)
        -> Provider/Model Selection (plan: Smart Router + registry + breaker)
        -> Provider Adapter         (stream: credential + SDK provider)
        -> AI Response              (delta ternormalisasi)
        -> SSE Stream               (chat.py) -> Frontend Chat

Peran gateway (satu-satunya otak provider di Chat AI):
  classify(): klasifikasi request — mode efektif + capability yang
             WAJIB tersedia (streaming/image) — Tahap 3.
  plan()   : Smart Router (mode + kompleksitas) + capability + circuit
             breaker -> provider utama, alasan, dan rantai fallback.
  stream() : eksekusi stream dengan retry-primary, fallback antar provider,
             normalisasi error, trip breaker untuk error kuota, dan laporan
             status credential (last_used/last_error) — respons konsisten
             (delta str) + used_provider/tripped/last_usage().

Gateway HANYA mengenal AIProvider (adapter) — tidak pernah SDK provider.
Circuit breaker & Smart Router dipakai langsung (layanan Chat AI internal),
sehingga perilaku identik dengan implementasi lama di chat.py:

  - primary gagal non-kuota sebelum token pertama -> retry sekali (+1,5 dtk)
  - primary kena kuota -> TIDAK retry, langsung fallback, breaker primary
    SELALU dilumpuhkan (pesan error-nya sendiri -> klasifikasi cooldown)
  - fallback kena kuota -> dilumpuhkan hanya bila jawaban belum ada teks
  - gambar TIDAK PERNAH jatuh ke provider text-only (capability filter)
  - provider tanpa API key -> dilewati (degraded dispatch, warisan perilaku
    stream_from lama: "groq" tanpa key diam-diam memakai provider sehat)
"""
import asyncio
import time
from dataclasses import dataclass, field
from typing import AsyncIterator

from ....config import get_settings
from .. import circuit_breaker as cb
from .. import model_registry
from ..router import route_provider
from .base import AIProvider, ProviderError, ProviderQuotaError, VisionUnavailable
from .registry import ProviderRegistry, build_default_registry

# Jeda retry primary (identik dengan stream_resilient lama).
RETRY_DELAY_SECONDS = 1.5

# T19 §14 — error yang PASTI tidak membaik dengan mencoba ulang. Retry di sini
# hanya membuang token + 1,5 detik sebelum pindah ke provider lain yang JAUH
# lebih murah. Kuota TIDAK termasuk daftar ini (sudah ditangani terpisah:
# tidak di-retry, langsung fallback + trip breaker).
#   - credential/API key tidak valid atau belum dikonfigurasi (401/403)
#   - model/provider tidak tersedia atau tidak didukung (404/unsupported)
#   - request tidak valid (400) — salah format pesan/gambar
_NON_RETRYABLE_MARKERS = (
    "api_key_invalid",
    "invalid api key",
    "api key",
    "tidak valid",
    "belum dikonfigurasi",
    "unauthenticated",
    "401",
    "403",
    "404",
    "not found",
    "no longer available",
    "unsupported",
    "tidak mendukung",
    "invalid request",
    "400",
)


def _is_non_retryable(err: Exception) -> bool:
    """True bila retry primary HIAYA-JAYA (permanen) untuk error ini."""
    s = str(err).lower()
    return any(m in s for m in _NON_RETRYABLE_MARKERS)


def _model_registry_vision_available() -> bool:
    """Vision gate identik dengan pemeriksaan lama di chat.py.

    Sumber keputusan tetap admin registry (Model & Provider) + ketersediaan
    API key — bukan kemampuan adapter, agar perilaku 503 tidak berubah.
    """
    return model_registry.provider_is_active(model_registry.vision_provider_slug())


@dataclass(frozen=True)
class RequestClass:
    """TAHAP 3 — hasil Request Classification untuk satu chat request."""

    mode: str  # mode efektif: otomatis | super_cepat | analisis
    has_image: bool
    requires: tuple[str, ...]  # capability wajib: ("streaming",) / (+"image")


@dataclass(frozen=True)
class GatewayPlan:
    """Hasil perencanaan satu request chat."""

    provider: str  # provider utama (untuk meta event) — bisa hasil alih breaker
    reason: str  # alasan routing (untuk meta/riwayat; format suffix persis lama)
    fallback_chain: list[str] = field(default_factory=list)  # urutan fallback sehat
    has_image: bool = False
    mode: str = "otomatis"  # hasil klasifikasi (Tahap 3)
    requires: tuple[str, ...] = ("streaming",)  # capability wajib (Tahap 3)


class GatewayStream:
    """Satu percobaan stream chat (per request) — async iterator delta.

    State penting dibaca endpoint setelah/mid-iteration:
      used_provider : provider yang benar-benar memproduksi jawaban
      tripped       : provider yang di-trip breaker selama request ini
      last_usage()  : statistik token stream terakhir
    """

    def __init__(
        self,
        gateway: "AIGateway",
        plan: GatewayPlan,
        messages: list[dict],
        *,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> None:
        self._gateway = gateway
        self._plan = plan
        self._messages = messages
        self._image_bytes = image_bytes
        self._mime_type = mime_type
        # Inisial = provider rencana (persis `used_provider = provider` lama);
        # diperbarui saat dispatch benar-benar memanggil adapter.
        self.used_provider: str | None = plan.provider
        self.tripped: list[str] = []
        self._tripped_set: set[str] = set()
        self._has_text = False
        self._last_error: Exception | None = None
        self._last_adapter: AIProvider | None = None

    def __aiter__(self) -> AsyncIterator["GatewayStream"]:
        return self._run()

    def last_usage(self) -> dict:
        if self._last_adapter is None:
            return {}
        return self._last_adapter.last_usage()

    # ------------------------------------------------------------------
    def _trip(self, slug: str, err: Exception) -> None:
        """Lumpuhkan provider kena kuota (sekali per request per provider).

        Format pesan & argumen breaker IDENTIK dengan _trip_quota lama di
        chat.py: str(err)[:120] -> klasifikasi cooldown, print log operasional.
        """
        if slug in self._tripped_set:
            return
        self._tripped_set.add(slug)
        self.tripped.append(slug)
        self._gateway.breaker.record_quota_failure(slug, str(err)[:120])
        print(f"[ChatAI][breaker] {slug} dilumpuhkan: {str(err)[:80]}")

    async def _run(self) -> AsyncIterator["GatewayStream"]:
        plan = self._plan
        chain = [plan.provider, *plan.fallback_chain]
        attempted: set[str] = set()
        # T19 §15 — budget waktu TOTAL request (default 150s, configurable).
        # Diperiksa SEBELUM mencoba kandidat BERIKUTNYA (bukan memutus
        # stream yang sedang mengalir, dan TIDAK pernah memblokir kandidat
        # pertama) sehingga:
        #   * request normal (p95 produksi 6,7s) tidak pernah tersentuh;
        #   * jawaban panjang tetap utuh walau melebihi budget;
        #   * hanya rantai patologis (retry x2 + rotasi model Gemini +
        #     fallback) yang dihentikan, dengan error yang jelas.
        try:
            budget = float(get_settings().AI_GATEWAY_MAX_SECONDS)
        except Exception:  # noqa: BLE001 — config tak boleh merusak chat
            budget = 150.0
        started = time.monotonic()

        for idx, slug in enumerate(chain):
            # CATATAN: budget TIDAK pernah memblokir kandidat PERTAMA — satu
            # percobaan selalu dijamin (budget=SUPITECIL salah set tidak boleh
            # membuat chat gagal tanpa mencoba provider sama sekali). Budget
            # hanya membatasi rantai kandidat BERIKUTNYA.
            if idx > 0 and time.monotonic() - started > budget:
                # Budget habis sebelum kandidat ini -> stop BERUTAMA.
                if self._last_error is not None:
                    raise self._last_error
                raise ProviderError(
                    "Waktu proses AI habis — silakan coba lagi sebentar"
                )
            if slug in attempted:
                # Sudah dipakai lewat degraded dispatch (primary tanpa key
                # yang diam-diam memakai kandidat ini) — jangan diulang,
                # warisan perilaku stream_from lama.
                continue
            # Retry HANYA untuk kandidat utama (fallback = satu percobaan).
            max_attempts = 2 if idx == 0 else 1

            for attempt in range(max_attempts):
                adapter, dispatch_slug = self._gateway.dispatch(slug, plan)
                if adapter is None:
                    raise ProviderError(
                        f"Provider '{slug}' tidak terdaftar di gateway"
                    )
                self.used_provider = dispatch_slug
                attempted.add(dispatch_slug)
                emitted = False
                try:
                    async for chunk in adapter.stream(
                        self._messages,
                        image_bytes=self._image_bytes,
                        mime_type=self._mime_type,
                    ):
                        emitted = True
                        if isinstance(chunk, str) and chunk.strip():
                            self._has_text = True
                        yield chunk
                    self._last_adapter = adapter
                    try:
                        adapter.report_status(True)  # last_used_at credential
                    except Exception:  # noqa: BLE001
                        pass
                    return  # stream primary/fallback selesai sukses
                except Exception as e:  # noqa: BLE001 — adapter sudah normalisasi
                    err = e if isinstance(e, ProviderError) else ProviderError(str(e))
                    self._last_error = err
                    try:
                        adapter.report_status(False, str(err))  # last_error admin
                    except Exception:  # noqa: BLE001
                        pass
                    if isinstance(err, ProviderQuotaError):
                        # Primary: SELALU trip (persis stream_resilient lama).
                        # Fallback: trip hanya bila jawaban belum ada teks
                        # (persis cabang fallback lama). Kuota tanpa retry.
                        if idx == 0 or not self._has_text:
                            self._trip(dispatch_slug, err)
                        break  # lanjut kandidat berikutnya
                    # Non-kuota: retry primary bila belum ada token sama
                    # sekali — KECUALI error permanen (invalid key/model/
                    # request): retry hanya membuang token + 1,5 detik.
                    if (
                        attempt + 1 < max_attempts
                        and not emitted
                        and not _is_non_retryable(err)
                    ):
                        await asyncio.sleep(self._gateway.retry_delay)
                        continue
                    break  # kandidat ini habis -> lanjut kandidat berikutnya

        if self._last_error is not None:
            raise self._last_error
        raise ProviderError("Tidak ada provider AI yang tersedia")


class AIGateway:
    """AI Gateway: rencana routing + eksekusi stream lintas provider."""

    def __init__(
        self,
        registry: ProviderRegistry | None = None,
        *,
        breaker=None,
        vision_available=None,
        retry_delay: float = RETRY_DELAY_SECONDS,
    ) -> None:
        # Parameter opsional tersedia untuk unit test (fake registry/breaker)
        # tanpa menyentuh DB atau provider sungguhan.
        self.registry = registry or build_default_registry()
        self.breaker = breaker if breaker is not None else cb
        self._vision_available = vision_available or _model_registry_vision_available
        self.retry_delay = retry_delay

    # ------------------------------------------------------------------
    # Tahap 3: KLASIFIKASI REQUEST (tanpa jaringan)
    # ------------------------------------------------------------------
    def classify(self, *, has_image: bool, mode: str) -> RequestClass:
        """Request Classification — mode efektif + capability wajib.

        Tahap 3: langkah pertama gateway SEBELUM memilih provider/model,
        sehingga keputusan capability transparan untuk meta event & admin.
        """
        m = (mode or "otomatis").strip().lower() or "otomatis"
        requires = ("streaming", "image") if has_image else ("streaming",)
        return RequestClass(mode=m, has_image=bool(has_image), requires=requires)

    # ------------------------------------------------------------------
    # Tahap 2: RENCANA (tanpa jaringan) — pengganti blok routing lama
    # ------------------------------------------------------------------
    def plan(
        self,
        *,
        has_image: bool,
        mode: str,
        question: str,
        context_chars: int = 0,
        needs_plant: bool = False,
        needs_weather: bool = False,
    ) -> GatewayPlan:
        cls = self.classify(has_image=has_image, mode=mode)
        primary, reason = route_provider(
            has_image=has_image,
            mode=cls.mode,
            question=question,
            context_chars=context_chars,
            needs_plant=needs_plant,
            needs_weather=needs_weather,
        )

        # Gate vision (foto): keputusan tetap di admin registry — identik
        # dengan pemeriksaan lama; tidak ada provider vision -> 503 ramah.
        if has_image and not self._vision_available():
            raise VisionUnavailable(
                "Tidak ada provider vision yang aktif (cek Model & Provider di Admin)"
            )

        def capable_and_available(p: AIProvider) -> bool:
            if has_image and not p.capabilities.image:
                return False  # gambar tidak boleh jatuh ke provider teks
            # T6: kandidat WAJIB menopang semua capability wajib request
            # (streaming selalu; + image bila berfoto) — teks-only/non-stream
            # tidak pernah masuk rantai fallback.
            if any(
                (req == "image" and not p.capabilities.image)
                or (req == "streaming" and not p.capabilities.streaming)
                for req in cls.requires
            ):
                return False
            return p.is_available()

        # Kandidat sehat selain provider rencana (urutan pendaftaran registry)
        # — KONTRAK LAMA DIPERTAHANKAN; urutan prioritas provider diwujudkan
        # lewat primary pengganti di router (provider_slugs_by_priority).
        candidates = [
            p.slug
            for p in self.registry.list()
            if p.slug != primary and capable_and_available(p)
        ]

        # Alih breaker (identik format alasan lama):
        # primary dilumpuhkan -> pindah ke alternatif sehat; tak ada -> probe.
        if self.breaker.is_open(primary):
            alt = next(
                (s for s in candidates if not self.breaker.is_open(s)), None
            )
            if alt:
                reason += f" ({primary} dilumpuhkan breaker kuota -> {alt})"
                primary = alt
                candidates = [s for s in candidates if s != alt]
            else:
                # Tak ada alternatif (semua open/tak available/tak capable,
                # atau request foto tanpa vision pengganti) -> probe primary.
                reason += " (probe)"

        # Rantai fallback: kandidat tersisa yang breaker-nya CLOSED.
        # (Persis `_fallback_skipped` lama: snapshot kondisi di awal request.)
        fallback_chain = [s for s in candidates if not self.breaker.is_open(s)]

        return GatewayPlan(
            provider=primary,
            reason=reason,
            fallback_chain=fallback_chain,
            has_image=has_image,
            mode=cls.mode,
            requires=cls.requires,
        )

    # ------------------------------------------------------------------
    # Tahap 2: EKSEKUSI
    # ------------------------------------------------------------------
    def dispatch(self, slug: str, plan: GatewayPlan) -> tuple[AIProvider | None, str]:
        """Adapter yang benar-benar dipakai untuk slug ini.

        Provider utama tanpa credential -> degraded dispatch ke kandidat
        capable pertama yang tersedia (warisan perilaku stream_from lama:
        provider "groq" tanpa API key diam-diam memakai Gemini). Bila tak ada
        satu pun yang tersedia, kembalikan adapter slug asli agar error
        autentikasi aslinya ("... belum dikonfigurasi") yang dilemparkan.
        """
        adapter = self.registry.get(slug)
        if adapter is not None and adapter.is_available():
            return adapter, slug
        for cand in [slug, *plan.fallback_chain]:
            alt = self.registry.get(cand)
            if alt is None or not alt.is_available():
                continue
            if plan.has_image and not alt.capabilities.image:
                continue
            return alt, cand
        return adapter, slug

    def stream(
        self,
        plan: GatewayPlan,
        messages: list[dict],
        *,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> GatewayStream:
        """Mulai satu stream chat (lazy — dieksekusi saat di-iterate)."""
        return GatewayStream(
            self, plan, messages, image_bytes=image_bytes, mime_type=mime_type
        )

    def model_for(self, slug: str | None) -> str | None:
        """Model efektif provider (untuk log usage/penggunaan admin)."""
        adapter = self.registry.get(slug)
        return adapter.resolve_model() if adapter else None


# Gateway tunggal proses (registry dibangun sekali; adapter stateless).
_gateway: AIGateway | None = None


def get_gateway() -> AIGateway:
    global _gateway
    if _gateway is None:
        _gateway = AIGateway()
    return _gateway

"""LangkahTani Backend - AI Gateway: adapter provider.

Adapter adalah SATU-SATUNYA jembatan antara gateway dan layanan provider
(services/ai/providers.py yang memegang google-generativeai + REST Groq).
Endpoint Chat AI tidak menyentuh providers.py lagi setelah migrasi ini.

Adapter tidak menyimpan API key — ia memanggil providers.* yang membaca
env dari services/ai/config.py saat stream dipanggil.
"""
from typing import AsyncIterator

from .. import credentials
from .. import model_registry
from .. import providers
from ..config import get_gemini_keys, get_groq_keys, get_openrouter_keys
from .base import AIProvider, ProviderCapabilities, ProviderError, ProviderQuotaError


def _resolve_keys_for(slug: str, env_keys) -> tuple[list[str], list[str]]:
    """Resolve API key provider lewat Credential Registry TERPADU:

      1. resolve_provider_credentials (source 'environment' = key dibaca
         dari .env saat request; source 'admin' = key terenkripsi DB)
         — urut priority + cooldown, urutan TIDAK hardcoded env#1;
      2. fallback env (.env) langsung — jalur lama utuh bila registry
         kosong / migrasi 042 belum dijalankan.

    Returns: (keys, credential_ids). ID = referensi laporan last_used/error;
    nilai key TIDAK PERNAH disimpan sebagai atribut adapter.
    """
    cred = credentials.resolve_provider_credentials(slug)
    if cred:
        return [k for _, k in cred], [cid for cid, _ in cred]
    return list(env_keys()), []


def _used_cred_ids(all_ids: list[str]) -> list[str]:
    """Sempitkan laporan status ke credential yang BENAR-BENAR dipakai.

    BUG LAMA: adapter melaporkan `last_error`/cooldown ke SEMUA credential
    provider. Akibatnya saat key utama OpenRouter 401, credential cadangan
    yang SEHAT ikut dicatat "gagal" lalu masuk cooldown panjang (auth) —
    sehingga registry benar-benar kehabisan credential sehat padahal tidak.

    Sekarang hanya indeks key yang dipakai percobaan terakhir (dicatat provider
    lewat ContextVar, request-safe) yang dilaporkan. Bila indeks tidak
    memetakan ke credential manapun (mis. key dari .env tanpa registry),
    fallback ke seluruh id — perilaku lama, tidak ada yang hilang.
    """
    if not all_ids:
        return []
    idx = providers.get_last_cred_index()
    if 0 <= idx < len(all_ids):
        return [all_ids[idx]]
    return list(all_ids)


def _report_credential_status(all_ids: list[str], ok: bool, error: str | None) -> None:
    """Laporkan status credential TANPA menyamar credential lain.

    Dua bagian, keduanya memakai pemetaan indeks -> id registry:
      1. credential yang GAGAL saat rotasi key (providers.get_cred_failures) —
         dapat last_error + cooldown supaya request berikutnya tidak memakainya
         lagi; kredensial lain yang sehat tidak tersentuh.
      2. credential yang benar-benar dipakai percobaan terakhir — dapat
         last_used_at, dan cooldown-nya DICABUTkan kalau request sukses.
    """
    if not all_ids:
        return
    try:
        for idx, msg in providers.get_cred_failures():
            if 0 <= idx < len(all_ids):
                credentials.report([all_ids[idx]], False, msg)
        credentials.report(_used_cred_ids(all_ids), ok, error)
    except Exception:  # noqa: BLE001 — laporan tak boleh memengaruhi chat
        pass


def normalize_error(exc: Exception) -> ProviderError:
    """Terjemahkan error provider mentah ke tipe gateway.

    str() hasilnya SELALU identik dengan error aslinya (klasifikasi kuota,
    log breaker, dan log stream tetap sama persis seperti sebelum migrasi).
    """
    if isinstance(exc, ProviderError):
        return exc
    if providers.is_quota_error(exc):
        return ProviderQuotaError(str(exc))
    return ProviderError(str(exc))


class _NormalizedStreamMixin:
    """Bungkus async-generator provider agar semua error keluar ternormalisasi."""

    def _normalize(self, agen: AsyncIterator[str]) -> AsyncIterator[str]:
        async def gen() -> AsyncIterator[str]:
            try:
                async for chunk in agen:
                    yield chunk
            except Exception as e:  # noqa: BLE001 — CancelledError/GeneratorExit TANGAN BaseException, dkk
                raise normalize_error(e) from e

        return gen()


class GeminiProvider(_NormalizedStreamMixin, AIProvider):
    """Gemini (vision + teks) — delegasi ke providers.gemini_chat_*."""

    slug = "gemini"
    label = "Gemini"
    capabilities = ProviderCapabilities(streaming=True, image=True)

    def __init__(self) -> None:
        # ID credential dipakai report_status — bukan nilai key-nya.
        self._stream_cred_ids: list[str] = []

    def is_available(self) -> bool:
        return bool(self.resolve_keys()[0])

    def resolve_keys(self) -> tuple[list[str], list[str]]:
        # CATATAN: TIDAK lagi menulis self._stream_cred_ids di sini — pemanggilan
        # is_available() (saat planning) boleh menyalakan daftar berbeda dari
        # request yang sedang jalan. Penritannan dilakukan di stream().
        return _resolve_keys_for("gemini", get_gemini_keys)

    def resolve_model(self) -> str | None:
        return model_registry.get_gemini_model_effective()

    def stream(
        self,
        messages: list[dict],
        *,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> AsyncIterator[str]:
        keys, ids = self.resolve_keys()
        # ID yang PASAN dengan `keys` request ini — dipakai report_status lewat
        # _used_cred_ids (indeks key -> id), bukan daftar hasil is_available().
        self._stream_cred_ids = ids
        providers.reset_cred_failures()
        return self._normalize(
            providers.gemini_chat_stream(
                messages,
                image_bytes=image_bytes,
                mime_type=mime_type,
                preferred_model=self.resolve_model(),
                api_keys=keys,
            )
        )

    def report_status(self, ok: bool, error: str | None = None) -> None:
        _report_credential_status(self._stream_cred_ids, ok, error)

    async def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str = "image/jpeg",
        context: str | None = None,
    ) -> dict:
        try:
            return await providers.gemini_analyze_image_json(
                image_bytes, mime_type, context=context
            )
        except Exception as e:  # noqa: BLE001
            raise normalize_error(e) from e

    def last_usage(self) -> dict:
        return providers.get_last_usage()


class OpenRouterProvider(_NormalizedStreamMixin, AIProvider):
    """OpenRouter (OpenAI-compatible REST) — delegasi ke providers.openrouter_chat_stream.

    Credential HANYA dari Credential Registry Admin (source='admin') — TIDAK
    ada di .env (jalur env dikembalikan kosong). Model & capability diatur
    per-model di Model Registry (§6/§7): provider aktif TANPA model aktif
    -> tidak tersedia (tak masuk rantai fallback) sampai admin menambah model.
    """

    slug = "openrouter"
    label = "OpenRouter"
    capabilities = ProviderCapabilities(streaming=True, image=True)

    def __init__(self) -> None:
        self._stream_cred_ids: list[str] = []

    def is_available(self) -> bool:
        # Provider harus aktif di registry + ada model aktif + ada credential.
        # Menjaga §6: "provider aktif ≠ semua model otomatis aktif".
        if not model_registry.provider_is_active("openrouter"):
            return False
        if not self.resolve_model():
            return False
        return bool(self.resolve_keys()[0])

    def resolve_keys(self) -> tuple[list[str], list[str]]:
        # Setara gemini/groq: registry dulu (env/admin), fallback key .env
        # (tidak menulis _stream_cred_ids — lihat catatan di GeminiProvider)
        return _resolve_keys_for("openrouter", get_openrouter_keys)

    def resolve_model(self, require_image: bool = False) -> str | None:
        # T19 §3: request foto -> pilih model vision-capable (bukan model
        # teks prioritas biasa yang mungkin tidak bisa image).
        return model_registry.get_openrouter_model_effective(require_image=require_image)

    def stream(
        self,
        messages: list[dict],
        *,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> AsyncIterator[str]:
        model = self.resolve_model(require_image=bool(image_bytes))
        if not model:
            # Model vision tidak ada -> pesan sama seperti model belum
            # dikonfigurasi (frontend tidak boleh melihat detail internal).
            raise ProviderError(
                "Model OpenRouter belum dikonfigurasi — tambahkan di "
                "Admin > Chat AI > Models (provider OpenRouter)"
            )
        if image_bytes and not model_registry.model_supports_image("openrouter"):
            # Guard per-MODEL (§7): capability bukan klaim provider.
            raise ProviderError(
                "Model OpenRouter aktif tidak mendukung image/vision — "
                "aktifkan model ber-capability image di Admin > Models"
            )
        keys, ids = self.resolve_keys()
        # FEEDBACK-LOOP PENTING: key yang dipakai percobaan terakhir dicatat
        # providers.openrouter_chat_stream (rotasi key) — sehingga hanya key
        # yang 401/429 yang dapat last_error + cooldown, bukan semua key.
        self._stream_cred_ids = ids
        providers.reset_cred_failures()
        return self._normalize(
            providers.openrouter_chat_stream(
                messages,
                preferred_model=model,
                api_keys=keys,
                image_bytes=image_bytes,
                mime_type=mime_type,
            )
        )

    def report_status(self, ok: bool, error: str | None = None) -> None:
        _report_credential_status(self._stream_cred_ids, ok, error)

    def last_usage(self) -> dict:
        return providers.get_last_usage()


class GroqProvider(_NormalizedStreamMixin, AIProvider):
    """Groq (teks cepat, REST) — delegasi ke providers.groq_chat_stream.

    Capability image=False: gambar TIDAK PERNAH dikirim ke model text-only
    (dijamin Smart Router + guard di bawah, persis aturan lama).
    """

    slug = "groq"
    label = "Groq"
    capabilities = ProviderCapabilities(streaming=True, image=False)

    def __init__(self) -> None:
        self._stream_cred_ids: list[str] = []

    def is_available(self) -> bool:
        return bool(self.resolve_keys()[0])

    def resolve_keys(self) -> tuple[list[str], list[str]]:
        # (tidak menulis _stream_cred_ids — lihat catatan di GeminiProvider)
        return _resolve_keys_for("groq", get_groq_keys)

    def resolve_model(self) -> str | None:
        return model_registry.get_groq_model_effective()

    def stream(
        self,
        messages: list[dict],
        *,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> AsyncIterator[str]:
        if image_bytes:
            # Guard defensif — router sudah memastikan tak ada gambar ke Groq.
            raise ProviderError("Groq tidak mendukung vision/image")
        keys, ids = self.resolve_keys()
        self._stream_cred_ids = ids
        providers.reset_cred_failures()
        return self._normalize(
            providers.groq_chat_stream(
                messages, preferred_model=self.resolve_model(), api_keys=keys
            )
        )

    def report_status(self, ok: bool, error: str | None = None) -> None:
        _report_credential_status(self._stream_cred_ids, ok, error)

    def last_usage(self) -> dict:
        return providers.get_last_usage()

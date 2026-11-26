"""LangkahTani Backend - AI Gateway: registry provider.

Daftar adapter yang dikenal gateway, dengan urutan pendaftaran yang
menentukan urutan kandidat fallback. Menambah provider baru = menambahkan
satu baris di build_default_registry() — tanpa menyentuh endpoint Chat AI.
"""
from .adapters import GeminiProvider, GroqProvider, OpenRouterProvider
from .base import AIProvider


class ProviderRegistry:
    """Kumpulan adapter provider (unik per slug, terurut pendaftaran)."""

    def __init__(self, providers_list: list[AIProvider] | None = None) -> None:
        self._providers: dict[str, AIProvider] = {}
        for p in providers_list or []:
            self.register(p)

    def register(self, provider: AIProvider) -> None:
        if not provider.slug:
            raise ValueError("provider.slug wajib diisi")
        self._providers[provider.slug] = provider

    def get(self, slug: str | None) -> AIProvider | None:
        if not slug:
            return None
        return self._providers.get(slug)

    def list(self) -> list[AIProvider]:
        """Semua provider terdaftar — urutan pendaftaran (urutan fallback)."""
        return list(self._providers.values())


def build_default_registry() -> ProviderRegistry:
    """Registry bawaan: Gemini (vision) lalu Groq (teks cepat) lalu
    OpenRouter (opsional — hanya aktif bila admin sudah mengonfigurasi
    credential + model di Admin > Chat AI).

    Urutan ini yang menentukan kandidat fallback (diurutkan ulang di
    gateway.plan() menurut priority provider dari Model Registry — no-op
    saat priority setara).
    """
    return ProviderRegistry([GeminiProvider(), GroqProvider(), OpenRouterProvider()])

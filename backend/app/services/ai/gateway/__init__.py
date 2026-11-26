"""LangkahTani Backend - AI Gateway / Model Router (TAHAP 2 migrasi).

Rantai panggilan Chat AI setelah migrasi:

    Chat API (chat.py)  ->  AIGateway  ->  AIProvider (adapter)  ->  providers.py (SDK)

- plan()   : Smart Router (mode + kompleksitas) + capability + breaker
- stream() : retry primary + fallback antar provider + normalisasi error
- registry : daftar adapter (tambah provider baru tanpa ubah Chat AI)

Tidak ada API key yang keluar dari lapisan ini: adapter hanya membaca
env backend via services/ai/config.py, dan tidak pernah mencetak/mengirim
nilai key (lihat base.AIProvider.__repr__).
"""
from .adapters import GeminiProvider, GroqProvider, normalize_error
from .base import (
    AIProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderQuotaError,
    VisionUnavailable,
)
from .gateway import AIGateway, GatewayPlan, GatewayStream, RequestClass, get_gateway
from .registry import ProviderRegistry, build_default_registry
from .response import AIResponse

__all__ = [
    "AIGateway",
    "AIProvider",
    "AIResponse",
    "GatewayPlan",
    "GatewayStream",
    "RequestClass",
    "GeminiProvider",
    "GroqProvider",
    "ProviderCapabilities",
    "ProviderError",
    "ProviderQuotaError",
    "ProviderRegistry",
    "VisionUnavailable",
    "build_default_registry",
    "get_gateway",
    "normalize_error",
]

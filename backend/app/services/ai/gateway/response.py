"""LangkahTani Backend - AI Gateway: AIResponse (TAHAP 11 — standardisasi).

Provider berbeda (Gemini SDK vs Groq REST) punya format response berbeda.
AI Gateway menormalisasi SEMUA hasil stream ke satu tipe internal tunggal:

    AIResponse: content | provider | model | request_type |
                finish_reason | usage | metadata

Aturan ekspos (T11):
  * Endpoint Chat AI mengirim field UI yang dibutuhkan saja (lihat done_event).
  * API key, credential ID, secret, dan kredensial provider internal
    TIDAK PERNAH masuk AIResponse maupun payload SSE (dicek oleh test).
  * Field opsional None boleh tidak dikirim — frontend toleran terhadap
    field tambahan yang hilang (parser hanya membaca key yang dikenal).
"""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AIResponse:
    """Response Chat AI ternormalisasi — satu bentuk untuk SEMUA provider."""

    content: str = ""
    provider: str | None = None          # slug provider yang memproduksi jawaban
    model: str | None = None             # model efektif (admin registry -> env)
    request_type: str = "chat"           # chat | image_analysis
    finish_reason: str | None = None     # stop | max_tokens | ... | None
    usage: dict = field(default_factory=dict)       # input/output tokens
    metadata: dict = field(default_factory=dict)    # reason, sources, dsb.

    def done_event(self, conversation_id: str | None = None) -> dict:
        """Event SSE `done` — DTO aman untuk frontend.

        Hanya field UI; TIDAK PERNAH memuat key/credential ID/secret.
        """
        event: dict[str, Any] = {
            "type": "done",
            "provider": self.provider,
            "conversation_id": conversation_id,
        }
        if self.model:
            event["model"] = self.model
        if self.finish_reason:
            event["finish_reason"] = self.finish_reason
        if self.usage.get("input_tokens") is not None or self.usage.get("output_tokens") is not None:
            event["usage"] = {
                k: v for k, v in self.usage.items()
                if v is not None and k in ("input_tokens", "output_tokens")
            }
        return event

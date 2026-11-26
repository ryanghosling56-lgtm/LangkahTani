"""LangkahTani Backend - AI Package (Chat AI terpadu).

Submodul:
- gateway       : AI Gateway / Model Router (abstraksi AIProvider + adapter
                  Gemini/Groq, routing, fallback, breaker) — Chat API hanya
                  memanggil gateway, tidak lagi provider secara langsung
- providers     : klien Gemini & Groq (generasi teks + streaming, vision)
                  — hanya diakses lewat gateway/adapters
- router        : Smart Router pemilihan provider (dipakai gateway.plan)
- knowledge     : Knowledge-First retrieval (artikel & panduan existing)
- context       : Context Engine (tanaman, progres, tugas, cuaca user)
- conversations : persistence riwayat chat (ai_conversations/ai_messages)
"""

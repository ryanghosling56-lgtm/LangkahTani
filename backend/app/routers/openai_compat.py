"""
LangkahTani Backend - OpenAI-compatible discovery shim (T29)

GET /v1/models
    Klien OpenAI-compatible (OpenCode CLI, ekstensi AI, MCP client) secara
    berkala melakukan "handshake": GET <baseURL>/v1/models untuk menanyakan
    model apa saja yang tersedia. Langkahtani BUKAN server OpenAI - endpoint
    chat-nya `POST /api/v1/ai/chat` (format sendiri) - tapi karena backend dev
    lokal sering autodetected sebagai base URL, probe itu mendarat di sini
    dan sebelumnya membalas 404 yang memenuhi log dengan noise.

    Stub ini menjawab dengan format OpenAI yang VALID tapi KOSONG:
      {"object": "list", "data": []}

    Kenapa "kosong" dan bukan daftar model sungguhan:
    - Klien berhenti retry dan tidak menampilkan error (tujuan utama:
      bersihkan log).
    - Tidak mengiklankan route chat yang tidak ada. Kalau `data` diisi,
      klien akan mencoba `POST /v1/chat/completions` yang tidak ada, lalu
      dapat 404 yang lebih membingungkan.
    - Tidak membocorkan model/credential internal ke siapa pun yang menanya.

    Endpoint ini SENGAJA tanpa prefix /api/v1 - harus persis /v1/models
    supaya handshake klien OpenAI cocok.

    Catatan: stub ini HANYA menutup celah discovery. Ia tidak mengubah
    arsitektur AI gateway; pemanggilan chat tetap lewat /api/v1/ai/chat.
"""

from fastapi import APIRouter

from ..config import get_settings

router = APIRouter(tags=["openai-compat"])


@router.get("/v1/models")
async def list_models_openai_compat():
    """Jawaban handshake OpenAI-compatible.

    `data` sengaja KOSONG: Langkahtani tidak mengekspos endpoint chat
    OpenAI-compatible, jadi mengiklankan model apa pun di sini akan
    membuat klien mencoba `POST /v1/chat/completions` yang tidak ada -
    menukar 404 yang harmless dengan error yang lebih membingungkan.
    """
    settings = get_settings()
    return {
        "object": "list",
        "data": [],
        # Field non-OpenAI (diabaikan klien): petunjuk saat debug manual.
        "note": (
            f"{settings.APP_NAME}: backend ini bukan server "
            "OpenAI-compatible. Chat API: POST /api/v1/ai/chat. "
            "Daftar model tersedia: GET /api/v1/admin/ai/models"
        ),
    }
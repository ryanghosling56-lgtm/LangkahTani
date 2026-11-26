"""LangkahTani Backend - AI Providers.

Dua klien provider:
- Gemini : vision/image + analisis kompleks (memakai pola rotasi key/model
           yang sudah teruji di services/health.py)
- Groq   : chat teks cepat (Llama) — fallback otomatis ke Gemini jika
           GROQ_API_KEY kosong atau provider gagal

API key HANYA dibaca dari env backend; tidak pernah dikirim ke klien.
"""
import asyncio
import json
from contextvars import ContextVar
from typing import AsyncIterator

import google.generativeai as genai

from ...config import get_settings

# Timeout per attempt (detik) — konsisten dengan services/health.py:
# kalau provider hang, fallback segera alih-alih menggantung user.
# T19 §15: TIDAK lagi hardcoded — default tetap 30 (perilaku tidak berubah),
# dapat disesuaikan lewat env AI_PROVIDER_TIMEOUT.
PROVIDER_CALL_TIMEOUT = get_settings().AI_PROVIDER_TIMEOUT

# ---------------------------------------------------------------------------
# Koneksi HTTP provider DI-REUSE (keep-alive) — LATENSI, bukan fitur (§8).
# ---------------------------------------------------------------------------
# Pengukuran [ChatAI][timing] membuktikan handshake TCP+TLS ke api.groq.com /
# openrouter.ai memakan 0.9–1.3 DETIK per request bila AsyncClient baru dibuat
# tiap panggilan — padahal inference-nya sendiri hanya ~100ms. Client kini
# di-cache per event-loop sehingga request berikutnya memakai koneksi yang
# sudah terbuka (connect ~0ms).
# Aman untuk test: bila httpx.AsyncClient di-monkeypatch, kelas pada cache
# berubah -> cache dibuang dan kelas patch-an yang dipakai. Aman lintas loop:
# client terikat event-loop pembuatnya, tidak pernah dipakai silang loop.
_provider_clients: dict[int, tuple] = {}  # id(loop) -> (loop, client, kelas)


def _get_provider_client():
    """AsyncClient bersama untuk stream provider (caching ringan in-process)."""
    import httpx

    loop = asyncio.get_running_loop()
    cls = httpx.AsyncClient
    key = id(loop)
    hit = _provider_clients.get(key)
    if hit is not None and hit[2] is cls:
        return hit[1]
    for old_key, (old_loop, old_cli, _) in list(_provider_clients.items()):
        _provider_clients.pop(old_key, None)
        if old_loop is loop:
            continue
        try:
            if not old_loop.is_closed() and not old_loop.is_running():
                old_loop.run_until_complete(old_cli.aclose())
        except Exception:
            pass  # best-effort — GC yang menutup sisa
    client = cls(timeout=PROVIDER_CALL_TIMEOUT)
    _provider_clients[key] = (loop, client, cls)
    return client


class _SharedClientScope:
    """`async with _SharedClientScope(...) as client` — masuk/keluar scope
    TANPA menutup client bersama (close = milik cache, bukan request ini)."""

    def __init__(self, client) -> None:
        self._client = client

    async def __aenter__(self):
        return self._client

    async def __aexit__(self, *exc) -> bool:
        return False

SYSTEM_PROMPT = """Anda adalah "LangkahTani AI", asisten pertanian berbahasa Indonesia untuk aplikasi LangkahTani.

ATURAN:
1. Jawab dengan Bahasa Indonesia yang ramah dan mudah dipahami petani pemula.
2. PRIORITASKAN informasi dari KONTEKS LANGKAHTANI (panduan tanaman, artikel pengetahuan, data tanaman user) yang disediakan di prompt. Jika konteks tersedia dan relevan, gunakan itu sebagai sumber utama.
3. Jika informasi tidak tersedia di konteks, jawab berdasarkan pengetahuan Anda — jangan mengarang seolah-olah berasal dari panduan LangkahTani.
4. Jawaban ringkas dan terstruktur. Gunakan markdown ringan: '## ' untuk judul bagian, '### ' untuk sub-judul, '- ' untuk poin, '**teks**' untuk penekanan, '1. ' untuk langkah bernomor.
5. Jika user bertanya tentang "tanaman saya", gunakan DATA TANAMAN USER yang diberikan (nama, progres, tahap, tugas). Jika datanya ambigu dan ada beberapa tanaman, tanyakan tanaman mana yang dimaksud.
6. Untuk pertanyaan cuaca/penyiraman, gunakan DATA CUACA yang diberikan jika ada.
7. Jangan gunakan emoji. Jangan menyebut nama model/provider teknis ke user.
8. Jangan menampilkan data user lain. Anda hanya menerima konteks milik user yang sedang chat."""

# [T26] Lapisan 2 kebijakan ruang lingkup: prompt DEFAULT (dipakai saat tidak
# ada system message — mis. uji model di Admin) juga memuat blok ruang lingkup
# non-negosiable yang sama. Chat normal menambahkan blok yang sama di AKHIR
# prompt final (scope.build_final_system_prompt — idempoten, tidak dobel).
from .scope import SCOPE_BLOCK  # noqa: E402

SYSTEM_PROMPT = SYSTEM_PROMPT + SCOPE_BLOCK

# Format khusus analisis foto — HANYA dilampirkan saat benar-benar
# ada gambar (dipasang di router chat), bukan untuk chat teks biasa.
IMAGE_ANALYSIS_PROMPT = """
FORMAT JAWABAN ANALISIS FOTO (user mengirim foto tanaman):
Mulai dengan kalimat diagnosis singkat, lalu:
## Masalah Terdeteksi
- **<nama masalah>** (risiko: rendah/sedang/tinggi) — <penjelasan singkat>
## Penyelesaian Utama
<langkah utama, bisa bernomor>
## Rekomendasi Lain
- <poin tambahan>
Jika gambar bukan tanaman, sampaikan dengan sopan."""


# Statistik token pemakaian TERAKHIR (direset tiap awal stream).
# Gemini mengirim usage_metadata di chunk akhir; Groq di chunk [DONE]
# dengan stream_options include_usage.
# finish_reason (T11): "stop" | "max_tokens" | None (provider tak laporkan).
_last_usage: dict = {"input": None, "output": None, "finish_reason": None, "model": None}


def get_last_usage() -> dict:
    """Pemakaian token panggilan stream terakhir oleh provider.
    Nilai None = provider tidak melaporkan (aman diabaikan)."""
    return dict(_last_usage)


# ---------------------------------------------------------------------------
# Credential yang BENAR-BENAR dipakai request ini (rotasi key) — untuk
# laporan status credential (last_error/cooldown) yang PRESISI.
#
# Kenapa ContextVar, bukan global biasa: `adapters.report_status()` dipanggil
# gateway SESUDAH iterasi, di task yang sama dengan pemanggilan provider. Dengan
# ContextVar, dua request paralel (mis. dua user analisis foto bersamaan) TIDAK
# saling menimpa indeks credential -> key yang sehat tidak lagi ikut dicatat
# "gagal" hanya karena request sebelah gagal memakai key lain.
#
# Nilai = indeks (0-based) key yang dipakai percobaan TERAKHIR pada request ini.
# Direset ke 0 di awal tiap stream (T6: provider yang hanya memakai satu key).
# ---------------------------------------------------------------------------
_last_cred_index: ContextVar[int] = ContextVar("ai_last_cred_index", default=0)
# Credential yang GAGAL di tengah rotasi key: [(index, pesan_error), ...].
# Adapter membacanya lewat get_cred_failures() supaya key yang 401/429 tetap
# dapat last_error + cooldown (tidak dicoba lagi di request berikutnya) —
# tanpa ikut menandai credential lain yang sehat.
_cred_failures: ContextVar[tuple] = ContextVar("ai_cred_failures", default=())


def set_last_cred_index(index: int) -> None:
    """Catat indeks credential yang sedang dicoba (rotasi key)."""
    _last_cred_index.set(max(0, int(index)))


def get_last_cred_index() -> int:
    """Indeks credential yang dipakai request ini (default 0 = key utama)."""
    return _last_cred_index.get()


def reset_cred_failures() -> None:
    """Bersihkan daftar credential gagal — dipanggil adapter sebelum stream.

    Wajib sebelum tiap percobaan provider: request yang sama bisa saja sudah
    gagal di provider lain (mis. OpenRouter) sebelum jatuh ke provider
    berikutnya, dan indeks key kedua provider TIDAK boleh saling ditafsirkan.
    """
    _cred_failures.set(())
    _last_cred_index.set(0)


def record_cred_failure(index: int, error: Exception | str) -> None:
    """Catat credential gagal saat rotasi key (untuk laporan status)."""
    msg = str(error)[:200]
    _cred_failures.set((*_cred_failures.get(), (max(0, int(index)), msg)))


def get_cred_failures() -> tuple[tuple[int, str], ...]:
    """[(indeks, error)] credential gagal pada percobaan provider ini."""
    return _cred_failures.get()


# ============================================================
# Kunci API
# ============================================================
def get_gemini_keys() -> list[str]:
    """Daftar API key Gemini yang tersedia (rotasi, pola health.py)."""
    settings = get_settings()
    keys = []
    for key in [settings.GEMINI_API_KEY, settings.GEMINI_API_KEY_2, settings.GEMINI_API_KEY_3]:
        if key and key.strip():
            keys.append(key.strip())
    return keys


def get_groq_key() -> str | None:
    settings = get_settings()
    return settings.GROQ_API_KEY.strip() if settings.GROQ_API_KEY and settings.GROQ_API_KEY.strip() else None


# ============================================================
# Helpers umum
# ============================================================
def _clean_markdown_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = [l for l in text.split("\n") if not l.strip().startswith("```")]
        text = "\n".join(lines)
    return text


def _is_quota_error(e: Exception) -> bool:
    s = str(e).lower()
    return "429" in s or "resource_exhausted" in s or "quota" in s or "rate limit" in s


def _is_auth_error(e: Exception) -> bool:
    s = str(e).lower()
    return "api_key_invalid" in s or "401" in s or "invalid api key" in s


def _is_notfound_error(e: Exception) -> bool:
    s = str(e).lower()
    return "404" in s or "not found" in s or "no longer available" in s


def is_quota_error(e: Exception) -> bool:
    """True = error KUOTA/RATE LIMIT provider (429 / resource_exhausted /
    quota). Dipakai circuit breaker: hanya error SEMACAM INI yang boleh
    melumpuhkan provider sementara — error lain (timeout/5xx/jaringan)
    tetap lewat jalur retry normal."""
    s = str(e).lower()
    return (
        "429" in s
        or "quota" in s
        or "exhausted" in s
        or "rate limit" in s
        or "too many requests" in s
        or "capacity" in s
    )


def _is_transient_error(e: Exception) -> bool:
    """Error yang layak dicoba ulang/rotasi (selain yang spesifik di atas)."""
    return not (_is_auth_error(e) or _is_notfound_error(e))


# ============================================================
# Gemini (vision + teks, rotasi key/model seperti health.py)
# ============================================================
_gemini_models_cache: list[str] | None = None


def _gemini_available_models() -> list[str]:
    global _gemini_models_cache
    if _gemini_models_cache is not None:
        return _gemini_models_cache
    try:
        _gemini_models_cache = [m.name for m in genai.list_models()]
    except Exception as e:
        print(f"[AI] Could not list Gemini models: {e}")
        _gemini_models_cache = []
    return _gemini_models_cache


def _gemini_models_to_try(preferred: str | None = None) -> list[str]:
    """Urutan model Gemini yang dicoba (utama dulu, lalu fallback teruji).
    `preferred` = model dari admin registry (Model & Provider) — dipakai
    sebagai kandidat pertama; env tetap jadi fallback berikutnya."""
    settings = get_settings()
    models = [preferred] if preferred else []
    if settings.GEMINI_MODEL not in models:
        models.append(settings.GEMINI_MODEL)
    for m in [
        "gemini-3.7-flash",
        "gemini-3.5-flash",
        "gemini-3.5-flash-lite",
        "gemini-flash-latest",
        "gemini-flash-lite-latest",
    ]:
        if m not in models:
            models.append(m)
    return models


async def gemini_chat_stream(
    messages: list[dict],
    image_bytes: bytes | None = None,
    mime_type: str = "image/jpeg",
    preferred_model: str | None = None,
    api_keys: list[str] | None = None,
    call_timeout: float | None = None,
) -> AsyncIterator[str]:
    """
    Streaming chat via Gemini. messages = [{role, content}] dengan role
    'user'/'assistant'. image_bytes opsional (inline_data vision).
    api_keys: override credential dari AI Credentials (Tahap 4, di-resolve
    adapter); None = pakai API key env (.env) seperti biasa.
    call_timeout: override timeout per percobaan (dipakai uji provider admin
    agar model yang hang cepat dilewati, tanpa mengubah timeout chat normal).
    T6 — PEMILIHAN CREDENTIAL: hanya SATU key per request (kandidat terbaik
    hasil seleksi active_keys: active + priority + error/rate-limit state).
    TIDAK ada rotasi key saat kuota/auth (blind rotation dilarang) — bila key
    ini gagal, AI Gateway langsung ke fallback provider; request berikutnya
    otomatis memilih credential lain (cooldown di credentials.py).
    Melempar Exception jika semua model pada key terpilih gagal.
    """
    attempt_timeout = (
        call_timeout if call_timeout and call_timeout > 0 else PROVIDER_CALL_TIMEOUT
    )
    if api_keys is None:
        api_keys = get_gemini_keys()
    if not api_keys:
        raise ValueError("GEMINI_API_KEY belum dikonfigurasi")

    # T6: satu key per request (tanpa rotasi) -> credential yang dilaporkan
    # SELALU indeks 0 dari daftar ter-resolve. Reset eksplisit WAJIB: request
    # yang sama bisa saja sudah mencoba provider lain (mis. OpenRouter dengan
    # rotasi key) sebelum jatuh ke Gemini di sini.
    set_last_cred_index(0)

    settings = get_settings()
    available = _gemini_available_models()
    _last_usage["input"] = None
    _last_usage["output"] = None
    _last_usage["finish_reason"] = None
    _last_usage["model"] = None

    contents: list[dict] = []
    # T19 §9 (hemat token + framing konsisten): chat.py merangkai system
    # prompt (prompt admin + instruksi foto + blok KONTEKS) dan mengirimnya
    # sebagai message role='system'. DULU Gemini menerimanya sebagai giliran
    # 'user' (role di bawah hanya memetakan assistant->model), sementara
    # system_instruction juga diisi SYSTEM_PROMPT hardcoded -> instruksi yang
    # SAMA terkirim dua kali (±293 token tiap request Gemini) dan framing-nya
    # beda dari Groq/OpenRouter yang memakai system message.
    # Sekarang: message role='system' menjadi system_instruction Gemini dan
    # TIDAK lagi ikut contents. Tanpa message system (mis. Judul percakapan,
    # uji model di Admin) -> tetap pakai SYSTEM_PROMPT seperti sebelumnya.
    system_instruction = SYSTEM_PROMPT
    for m in messages:
        if m["role"] == "system":
            if (m.get("content") or "").strip():
                system_instruction = m["content"]
            continue
        role = "model" if m["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})
    if image_bytes:
        contents.append({
            "role": "user",
            "parts": [{"inline_data": {"mime_type": mime_type, "data": image_bytes}}],
        })

    last_error: Exception | None = None
    # T6: SATU key per request — api_keys[:1] memastikan TIDAK ada loop
    # rotasi key (dulu: for api_key in api_keys = coba semua key saat kuota).
    for api_key in api_keys[:1]:
        genai.configure(api_key=api_key)
        for model_name in _gemini_models_to_try(preferred_model):
            full = model_name if model_name.startswith("models/") else f"models/{model_name}"
            # CATATAN: available HANYA menyaring model sama sekali tidak
            # dikenal API; model fallback WAJIB tetap dicoba walau tidak
            # masuk list (bug lama: fallback valid dibuang -> saat model
            # utama 503, tidak ada kandidat lain yang tersisa).
            if available and full not in available and model_name not in available:
                alias_ok = (
                    "flash-latest" in model_name
                    or "flash-lite-latest" in model_name
                    or "flash" in model_name
                )
                if not alias_ok:
                    continue
            model = genai.GenerativeModel(
                model_name=model_name,
                system_instruction=system_instruction,
            )
            # FIX: yielded HARUS diinisialisasi SEBELUM try — jika
            # generate_content_async timeout di awal, blok except TimeoutError
            # membaca variabel ini; sebelumnya UnboundLocalError menimpa
            # error asli dan membatalkan rotasi model fallback.
            yielded = False
            try:
                # generate_content_async adalah coroutine -> await dulu
                # (dengan timeout); hasilnya response async-iterable.
                # Ambil iterator-nya lalu beri timeout per-chunk agar
                # provider yang hang tidak menggantung user.
                response = await asyncio.wait_for(
                    model.generate_content_async(
                        contents,
                        stream=True,
                        generation_config={"max_output_tokens": settings.AI_MAX_OUTPUT_TOKENS},
                        # PENTING (503): google-generativeai 0.8.x memakai retry
                        # bawaan google-api-core untuk 503 UNAVAILABLE — bisa
                        # mengulang ±2 menit sebelum menyerah. Itulah penyebab
                        # tes provider "menggantung" 171 detik. Retry SDK
                        # dimatikan; rotasi model + fallback gateway kita yang
                        # menangani error transient (jauh lebih cepat & terlihat).
                        request_options={"retry": None},
                    ),
                    timeout=attempt_timeout,
                )
                it = response.__aiter__()
                while True:
                    try:
                        chunk = await asyncio.wait_for(
                            it.__anext__(), timeout=attempt_timeout
                        )
                    except StopAsyncIteration:
                        break
                    text = chunk.text or ""
                    if text:
                        yielded = True
                        # Catat model yang BENAR-BENAR melayani (fallback
                        # setelah model utama 429/503) untuk uji provider admin.
                        _last_usage["model"] = model_name
                        yield text
                    # Statistik token (chunk terakhir membawa usage).
                    # usage_metadata = proto-message -> baca via getattr,
                    # BUKAN .get() (menimbulkan error Unknown field).
                    usage = getattr(chunk, "usage_metadata", None)
                    if usage is not None:
                        inp = getattr(usage, "prompt_token_count", None)
                        out = getattr(usage, "candidates_token_count", None)
                        if inp is not None:
                            _last_usage["input"] = inp
                        if out is not None:
                            _last_usage["output"] = out
                    # T11: finish_reason dari candidate terakhir (opsional)
                    cands = getattr(chunk, "candidates", None)
                    if cands:
                        fr = getattr(cands[0], "finish_reason", None)
                        if fr is not None:
                            label = str(fr).split(".")[-1].strip().lower()
                            if label.isdigit():
                                # Enum mentah (IntEnum/protobuf) — terjemahkan:
                                # 1=STOP 2=MAX_TOKENS 3=SAFETY 4=RECITATION
                                # 5=LANGUAGE (sisa -> other)
                                label = {
                                    "1": "stop", "2": "max_tokens", "3": "safety",
                                    "4": "recitation", "5": "language",
                                }.get(label, "other")
                            _last_usage["finish_reason"] = label or None
                if not yielded:
                    # Guard identik Groq/OpenRouter: HTTP OK tapi NOL teks
                    # (thinking menghabiskan seluruh budget token) -> error
                    # -> retry/fallback menjalankan tugasnya, bukan pesan kosong.
                    raise Exception(
                        "Gemini mengembalikan respons kosong "
                        f"(finish_reason={_last_usage.get('finish_reason')}) — "
                        "thinking menghabiskan budget token"
                    )
                if not _last_usage.get("finish_reason"):
                    _last_usage["finish_reason"] = "stop"
                return
            except asyncio.TimeoutError:
                if yielded:
                    # Konteks sebagian sudah terkirim — jangan retry dari nol
                    # (menghindari teks dobel); anggap selesai apa adanya.
                    return
                # BELUM ada output -> model lambat/hang. JANGAN gagalkan
                # request — coba kandidat berikutnya (bug lama: raise di
                # sini membatalkan seluruh rotasi -> user menunggu tanpa
                # jawaban walau masih ada model fallback yang sehat).
                print(f"[AI] Gemini {model_name} timeout, next model...")
                last_error = asyncio.TimeoutError(f"{model_name} timeout")
                continue
            except Exception as e:
                last_error = e
                if _is_notfound_error(e) or "timed out" in str(e).lower():
                    # Model tak ada / timeout: coba kandidat berikutnya
                    # (dulu `break` membuat fallback yang sehat tidak pernah
                    # dicoba sama sekali).
                    print(f"[AI] Gemini {model_name} unavailable ({type(e).__name__}), next model...")
                    continue
                if _is_auth_error(e):
                    print("[AI] Gemini key invalid (T6: tanpa rotasi key -> fallback gateway)")
                    break
                if _is_quota_error(e):
                    # Kuota Gemini Free Tier dibatasi PER MODEL (mis. 20 req/hari
                    # untuk model X) dan rate-limit per-menit juga per model.
                    # Karena itu 429 pada SATU model TIDAK berarti seluruh
                    # provider habis — kandidat berikutnya bisa masih punya
                    # kuota. Key tetap TIDAK dirotasi (T6).
                    print(f"[AI] Gemini {model_name} quota exhausted, next model...")
                    continue
                if _is_transient_error(e):
                    # 503/5xx: coba model Gemini berikutnya. Retry SDK sudah
                    # dimatikan, jadi tiap percobaan gagal cepat (bukan
                    # menggantung menit-menitan seperti sebelumnya).
                    print(f"[AI] Gemini transient error, next model: {type(e).__name__}")
                    continue
                raise

    raise Exception(f"Semua provider Gemini gagal: {last_error}")


async def gemini_chat_once(
    messages: list[dict],
    image_bytes: bytes | None = None,
    mime_type: str = "image/jpeg",
) -> str:
    """Non-streaming Gemini chat (untuk judul percakapan)."""
    parts: list[str] = []
    async for chunk in gemini_chat_stream(messages, image_bytes, mime_type):
        parts.append(chunk)
    return "".join(parts)


async def gemini_analyze_image_json(image_bytes: bytes, mime_type: str, context: str | None = None) -> dict:
    """
    Analisis foto tanaman -> dict terstruktur.
    REUSE penuh logika teruji services/health.analyze_plant_image.
    """
    from ..health import analyze_plant_image

    return await analyze_plant_image(
        image_bytes=image_bytes,
        mime_type=mime_type,
        context=context,
    )


def parse_analysis_to_markdown(analysis: dict) -> str:
    """
    Ubah hasil analisis JSON (pola Scan AI existing) menjadi markdown
    terstruktur agar tampil konsisten sebagai rich message di chat.
    """
    lines: list[str] = [analysis.get("diagnosis", "Hasil analisis foto tanaman")]

    issues = analysis.get("detected_issues") or []
    if issues:
        lines.append("\n## Masalah Terdeteksi")
        for issue in issues:
            name = issue.get("issue", "Masalah")
            sev = issue.get("severity", "")
            desc = issue.get("description", "")
            risk = {"low": "rendah", "medium": "sedang", "high": "tinggi", "critical": "tinggi"}.get(
                str(sev).lower(), str(sev) if sev else ""
            )
            entry = f"- **{name}**" + (f" (risiko: {risk})" if risk else "")
            if desc:
                entry += f" — {desc}"
            lines.append(entry)

    recs = analysis.get("recommendations") or []
    if recs:
        primary = recs[0]
        lines.append("\n## Penyelesaian Utama")
        lines.append(f"**{primary.get('action', '')}**")
        if primary.get("description"):
            lines.append(primary["description"])
        others = recs[1:]
        if others:
            lines.append("\n## Rekomendasi Lain")
            for rec in others:
                entry = f"- {rec.get('action', '')}"
                if rec.get("description"):
                    entry += f" — {rec['description']}"
                lines.append(entry)

    ident = analysis.get("plant_identification")
    conf = analysis.get("confidence")
    meta: list[str] = []
    if ident and str(ident).strip().lower() not in ("tidak diketahui", "unknown"):
        meta.append(f"Tanaman teridentifikasi: **{ident}**")
    if isinstance(conf, (int, float)) and conf > 0:
        meta.append(f"Keyakinan analisis: **{round(conf)}%**")
    if meta:
        lines.append("\n" + " · ".join(meta))

    return "\n".join(lines)


# ============================================================
# Groq (chat teks cepat via REST API, tanpa SDK baru)
# ============================================================
async def groq_chat_stream(
    messages: list[dict], preferred_model: str | None = None,
    api_keys: list[str] | None = None,
) -> AsyncIterator[str]:
    """
    Streaming chat via Groq REST API (httpx, Sudah dipakai project).
    api_keys: override credential dari AI Credentials (Tahap 4, di-resolve
    adapter); None = pakai API key env (.env) seperti biasa.
    Lempar Exception spesifik jika gagal -> router fallback ke Gemini.
    """
    import time as _t

    _t_req = _t.monotonic()

    if api_keys is None:
        api_key = get_groq_key()
    else:
        api_key = api_keys[0] if api_keys else None
    if not api_key:
        raise ValueError("GROQ_API_KEY belum dikonfigurasi")

    # Groq = SATU key per request -> credential yang dilaporkan indeks 0.
    # Reset eksplisit (lihat catatan di gemini_chat_stream).
    set_last_cred_index(0)

    settings = get_settings()
    _last_usage["input"] = None
    _last_usage["output"] = None
    _last_usage["finish_reason"] = None
    payload = {
        "model": preferred_model or settings.GROQ_MODEL,
        "messages": messages,
        "stream": True,
        "temperature": 0.7,
        "max_tokens": settings.AI_MAX_OUTPUT_TOKENS,
        # Groq: kirim usage di chunk terakhir (OpenAI-compatible)
        "stream_options": {"include_usage": True},
    }

    async with _SharedClientScope(_get_provider_client()) as client:
        async with client.stream(
            "POST",
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        ) as resp:
            if resp.status_code == 401:
                raise ValueError("GROQ_API_KEY tidak valid")
            if resp.status_code == 429:
                raise Exception("Groq rate limit / quota exhausted")
            if resp.status_code != 200:
                body = await resp.aread()
                raise Exception(f"Groq HTTP {resp.status_code}: {body[:200].decode('utf-8', 'ignore')}")
            _t_http = _t.monotonic()  # headers diterima (TCP+TLS+request)

            yielded = False
            finish_reason: str | None = None
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data_str = line[6:]
                if data_str.strip() == "[DONE]":
                    break
                try:
                    data = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                choices = data.get("choices") or [{}]
                delta = choices[0].get("delta") or {}
                text = delta.get("content") or ""
                if text:
                    if not yielded:
                        # [ChatAI][timing] pisahkan biaya koneksi HTTP
                        # (TCP+TLS+request) vs inference provider (§2).
                        print(
                            f"[ChatAI][timing] groq connect="
                            f"{int((_t_http - _t_req) * 1000)}ms "
                            f"first_token={int((_t.monotonic() - _t_req) * 1000)}ms"
                        )
                    yielded = True
                    yield text
                if choices[0].get("finish_reason"):
                    finish_reason = choices[0]["finish_reason"]
                # Statistik token: chunk terakhir membawa x_groq.usage
                usage = data.get("x_groq") or {}
                u = usage.get("usage") or {}
                if u.get("prompt_tokens") is not None:
                    _last_usage["input"] = u.get("prompt_tokens")
                    _last_usage["output"] = u.get("completion_tokens")
            # BUG LAMA: HTTP 200 tapi NOL teks (model reasoning memakai
            # seluruh budget token untuk 'berpikir') -> stream selesai tanpa
            # jawaban, user menatap indikator loading tanpa akhir. Sekarang
            # dilempar sebagai error -> retry/fallback menjalankan tugasnya.
            if not yielded:
                raise Exception(
                    f"Groq mengembalikan respons kosong (finish_reason={finish_reason}) "
                    "— reasoning menghabiskan budget token"
                )
            # T11: catat finish_reason ternormalisasi (lopul stok: "stop")
            _last_usage["finish_reason"] = (finish_reason or "stop").lower()


# ============================================================
# OpenRouter (OpenAI-compatible REST — teks + vision opsional)
# ============================================================
async def openrouter_chat_stream(
    messages: list[dict], preferred_model: str | None = None,
    api_keys: list[str] | None = None,
    image_bytes: bytes | None = None,
    mime_type: str = "image/jpeg",
) -> AsyncIterator[str]:
    """Streaming chat via OpenRouter REST API (OpenAI-compatible).

    Credential HANYA dari Credential Registry Admin (TIDAK ada di .env —
    api_keys di-resolve adapter; [] / None = belum dikonfigurasi).
    Gambar (bila model aktif mendukung vision) dikirim sebagai content-part
    OpenAI-compatible — format kawat OpenRouter TIDAK PERNAH bocor ke
    frontend (adapter menormalisasi delta seperti provider lain).
    Lempar Exception spesifik jika gagal -> gateway fallback ke provider lain.

    ROTASI KEY: `api_keys` di-resolve dari registry Admin (priority + cooldown).
    Sebelumnya hanya `api_keys[0]` yang dipakai, sehingga key cadangan yang
    masih valid TIDAK PERNAH dicoba — satu key utama yang dicabut/revoke
    (HTTP 401 "User not found") membuat SEMUA analisis foto gagal, walau
    credential ke-2 sehat. Sekarang: coba key berikutnya selama BELUM ada satu
    pun teks yang terkirim ke user. Setelah delta pertama keluar, JANGAN pindah
    key (jawaban tidak boleh berasal dari dua provider sekaligus).
    """
    import time as _t

    _t_req = _t.monotonic()

    keys = list(api_keys or [])
    if not keys:
        raise ValueError("OpenRouter API key belum dikonfigurasi (Admin > Credentials)")

    settings = get_settings()
    _last_usage["input"] = None
    _last_usage["output"] = None
    _last_usage["finish_reason"] = None

    msgs = list(messages)
    if image_bytes:
        # Terakhir supaya gambar selalu jadi konten terakhir (semantik identik
        # dengan jalur Gemini — gambar = konteks terkini).
        import base64

        b64 = base64.b64encode(image_bytes).decode("ascii")
        msgs = msgs + [{
            "role": "user",
            "content": [
                {"type": "text", "text": "Analisis gambar berikut."},
                {"type": "image_url",
                 "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
            ],
        }]

    payload = {
        "model": preferred_model,  # wajib — adapter menolak bila None
        "messages": msgs,
        "stream": True,
        "temperature": 0.7,
        "max_tokens": settings.AI_MAX_OUTPUT_TOKENS,
        # OpenRouter: kirim usage di chunk terakhir (tanpa ini pun aman)
        "usage": {"include": True},
    }

    last_error: Exception | None = None
    for idx, api_key in enumerate(keys):
        # Laporan status credential (last_error/cooldown) hanya boleh menyasar
        # key yang SEDANG dicoba — bukan semua key provider.
        set_last_cred_index(idx)
        # Usage direset per percobaan: percobaan yang gagal tak boleh
        # menyisakan angka request sebelumnya.
        _last_usage["input"] = None
        _last_usage["output"] = None
        _last_usage["finish_reason"] = None
        emitted = False  # sudah ada teks terkirim? -> jangan rotasi key
        try:
            async with _SharedClientScope(_get_provider_client()) as client:
                async with client.stream(
                    "POST",
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                ) as resp:
                    if resp.status_code == 401:
                        raise ValueError("OpenRouter API key tidak valid")
                    if resp.status_code == 429:
                        raise Exception("OpenRouter rate limit / quota exhausted")
                    if resp.status_code != 200:
                        body = await resp.aread()
                        raise Exception(f"OpenRouter HTTP {resp.status_code}: {body[:200].decode('utf-8', 'ignore')}")
                    _t_http = _t.monotonic()  # headers diterima (TCP+TLS+request)

                    yielded = False
                    finish_reason: str | None = None
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                        except json.JSONDecodeError:
                            continue
                        choices = data.get("choices") or [{}]
                        delta = choices[0].get("delta") or {}
                        text = delta.get("content") or ""
                        if text:
                            if not yielded:
                                # [ChatAI][timing] koneksi vs inference (§2) — sama
                                # seperti jalur Groq di atas.
                                print(
                                    f"[ChatAI][timing] openrouter connect="
                                    f"{int((_t_http - _t_req) * 1000)}ms "
                                    f"first_token={int((_t.monotonic() - _t_req) * 1000)}ms"
                                )
                            yielded = True
                            emitted = True
                            yield text
                        if choices[0].get("finish_reason"):
                            finish_reason = choices[0]["finish_reason"]
                        # Statistik token (field usage bawaan OpenRouter)
                        u = data.get("usage") or {}
                        if u.get("prompt_tokens") is not None:
                            _last_usage["input"] = u.get("prompt_tokens")
                            _last_usage["output"] = u.get("completion_tokens")
                    # Identik guard Groq: HTTP 200 tapi NOL teks -> error ->
                    # retry/fallback menjalankan tugasnya (bukan loading menggantung).
                    if not yielded:
                        raise Exception(
                            f"OpenRouter mengembalikan respons kosong (finish_reason={finish_reason})"
                        )
                    _last_usage["finish_reason"] = (finish_reason or "stop").lower()
                    return  # key ini sukses -> selesai
        except Exception as e:  # noqa: BLE001 — dicoba ke key berikutnya bila aman
            last_error = e
            if emitted:
                # Teks sudah partially terkirim ke user -> JANGAN pindah key.
                raise
            if idx + 1 < len(keys):
                # Log TANPA nilai key (hanya indeks) — tidak membocorkan secret.
                print(
                    f"[ChatAI][openrouter] credential #{idx + 1}/{len(keys)} gagal "
                    f"({type(e).__name__}: {str(e)[:80]}) -> coba credential berikutnya"
                )
                # Dicatat agar adapter memberi last_error + cooldown HANYA ke
                # credential ini (bukan ke semua key provider).
                record_cred_failure(idx, e)
                continue
            raise

    # Semua key habis (tidak mungkin mencapai sini bila keys >= 1, tapi
    # tetap dijaga agar error tidak hilang diam-diam).
    raise last_error or Exception("OpenRouter gagal tanpa error yang jelas")


# ============================================================
# Judul percakapan otomatis (murah, non-streaming)
# ============================================================
async def generate_conversation_title(first_message: str, has_image: bool) -> str:
    """Judul singkat dari pesan pertama. Gagal = fallback judul sederhana."""
    fallback = "Analisis Foto Tanaman" if has_image else first_message[:60].strip() or "Chat baru"
    api_keys = get_gemini_keys()
    if not api_keys:
        return fallback
    try:
        genai.configure(api_key=api_keys[0])
        model = genai.GenerativeModel(model_name=get_settings().GEMINI_MODEL)
        prompt = (
            "Buat judul SINGKAT (maks 5 kata, Bahasa Indonesia, tanpa tanda kutip) "
            "untuk percakapan asisten pertanian berikut:\n\n"
            f"{first_message[:300]}"
        )
        resp = await asyncio.wait_for(
            model.generate_content_async(
                prompt, generation_config={"max_output_tokens": 32}
            ),
            timeout=10.0,
        )
        title = _clean_markdown_fence(resp.text or "").strip().strip('"').split("\n")[0][:60]
        return title or fallback
    except Exception as e:
        print(f"[AI] Title generation failed, fallback: {type(e).__name__}")
        return fallback

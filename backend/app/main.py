"""
LangkahTani Backend - FastAPI Application
Platform pemandu bertani berbasis AI
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
import uuid
import traceback
import time
import logging
from .config import get_settings
from .services import observability as obs
from .services.rate_limit import RateLimitMiddleware
from .routers import weather_router, roadmap_router, health_router, auth_router, admin_router, harvest_router, chat_router, admin_ai_router, security_router, openai_compat_router, growth_router, feedback_router

settings = get_settings()
obs.setup_logging()  # [T24] logging terstruktur — sekali saat import

app = FastAPI(
    title=settings.APP_NAME,
    description="Backend API untuk platform pemandu bertani berbasis AI",
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
)

# =====================
# [T21 §16/§17/§22] Request guard (middleware ASGI murni)
#   - X-Request-ID : satu ID per request, konsisten sampai handler/exception
#                    (tanpa secret di dalamnya — cukup uuid hex).
#   - X-Content-Type-Options: nosniff (header minimal; TIDAK menambah header
#                    lain agar SSE/CORS/OAuth tidak terganggu).
#   - Batas ukuran body: tolak request > 16MB SEBELUM dibaca ke memori
#                    (chat image base64 8MB ~ 10.7MB + overhead -> 16MB aman).
# DITAMBAHKAN SEBELUM CORS agar response 413 tetap menerima header CORS
# (Starlette: add_middleware terakhir = outermost).
# =====================
MAX_REQUEST_BODY_BYTES = 16 * 1024 * 1024


class RequestGuardMiddleware:
    """ASGI murni (bukan BaseHTTPMiddleware) — aman untuk response SSE
    streaming karena tidak membuffer body response."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id

        # §17: tolak body terlalu besar sebelum dibaca (Content-Length;
        # chunked tanpa Content-Length tetap dibatasi oleh handler masing2).
        if scope.get("method") in ("POST", "PUT", "PATCH"):
            headers = {k.lower(): v for k, v in scope.get("headers", [])}
            raw_len = headers.get(b"content-length", b"")
            try:
                too_big = raw_len and int(raw_len) > MAX_REQUEST_BODY_BYTES
            except (ValueError, TypeError):
                too_big = False
            if too_big:
                # [T24 §9] payload raksasa tercatat sebagai UPLOAD_ERROR (WARNING)
                obs.log_event(
                    logging.WARNING, "upload_rejected",
                    method=scope.get("method", "-"), path=scope.get("path", "-"),
                    status=413, category="UPLOAD_ERROR", reason="body_too_large",
                    max_bytes=MAX_REQUEST_BODY_BYTES,
                )
                obs.metrics.inc("storage.rejected")
                obs.metrics.inc("api.status.4xx")
                body = (
                    b'{"success":false,"error":"Payload Too Large",'
                    b'"detail":"Ukuran permintaan terlalu besar (maks 16MB)"}'
                )
                await send({
                    "type": "http.response.start",
                    "status": 413,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                        (b"x-request-id", request_id.encode()),
                        (b"x-content-type-options", b"nosniff"),
                        # [T25 §12] Referrer-Policy ikut di 413 agar konsisten
                        (b"referrer-policy", b"strict-origin-when-cross-origin"),
                        # [Pasca-T25] Permissions-Policy: API minimum — backend
                        # tidak pernah memakai kamera/mikrofon/geolokasi/browser-UI.
                        (b"permissions-policy",
                         b"camera=(), microphone=(), geolocation=(), payment=(), "
                         b"usb=(), magnetometer=(), gyroscope=(), accelerometer=()"),
                    ],
                })
                await send({"type": "http.response.body", "body": body})
                return

        async def _send_with_headers(message):
            if message.get("type") == "http.response.start":
                raw = message.setdefault("headers", [])
                raw.append((b"x-request-id", request_id.encode()))
                raw.append((b"x-content-type-options", b"nosniff"))
                # [T25 §12] Kebijakan referer minimum — aman untuk JSON & SSE
                # (header murni respons, tidak menyentuh CORS/OAuth/stream).
                raw.append((b"referrer-policy", b"strict-origin-when-cross-origin"))
                # [Pasca-T25] Permissions-Policy minimal untuk API backend:
                # semua fitur browser di-nonaktifkan (API JSON tidak butuh).
                # Sengaja TIDAK menyentuh CSP/HSTS di sini — lihat laporan
                # pasca-audit (butuh nonce per respons + domain HTTPS).
                raw.append((b"permissions-policy",
                            b"camera=(), microphone=(), geolocation=(), payment=(), "
                            b"usb=(), magnetometer=(), gyroscope=(), accelerometer=()"))
            await send(message)

        await self.app(scope, receive, _send_with_headers)


# [T23 §2/§8] Rate limit umum (burst guard) DIDAHULUKAN paling dalam agar
# semua lapis di atasnya tetap memproses response 429 ini: RequestGuard
# menambah x-request-id & nosniff, CORSMiddleware menambah header CORS.
# Tanpa urutan ini, 429 dari middleware akan buta-CORS di browser.
app.add_middleware(RateLimitMiddleware)

# [T24 §4/§14] Request logging + metrik: DI DALAM RequestGuard (punya
# request_id) dan DI LUAR RateLimit (ikut mengukur & mencatat 429). ASGI
# murni — tidak mem-buffer body, jadi SSE streaming tetap aman.
REQUEST_LOG_AI_PATHS = {"/api/v1/ai/chat", "/api/v1/health/scan", "/api/v1/roadmap/generate"}


def _slow_threshold_ms(path: str) -> int:
    """Threshold §14: endpoint AI boleh lebih longgar (latency memang tinggi)."""
    s = get_settings()
    if path == "/api/v1/ai/chat":
        return int(s.AI_SLOW_MS)
    if path in REQUEST_LOG_AI_PATHS:
        return int(s.LOG_CRITICAL_SLOW_MS)
    return int(s.LOG_SLOW_MS)


class RequestLoggingMiddleware:
    """Satu baris log terstruktur per request: request_id, method, path,
    status, durasi, kategori error, user_id (bila sudah terautentikasi).
    TIDAK pernah mencatat body/ query string (bisa memuat data sensitif)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        state = scope.get("state") or {}
        request_id = state.get("request_id", "-")
        method = scope.get("method", "-")
        path = scope.get("path", "-")
        obs.set_request_context(request_id)
        obs.log_event(logging.DEBUG, "request_start", method=method, path=path)

        # Header "penuduh" — hanya dipakai kalau request berakhir 4xx/5xx.
        # Tujuan: ONE-liner log jadi langsung menjawab "siapa yang memanggil
        # path ini?" (browser halaman mana / ekstensi Chrome / CLI) tanpa
        # perlu buka DevTools. TIDAK ikut untuk 2xx agar log tetap ramping
        # dan tidak capturing sidik jari browser di setiap request sukses.
        headers_lc = {k.decode("latin-1").lower(): v.decode("latin-1")
                      for k, v in scope.get("headers", [])}

        def _caller_hints() -> dict:
            def _clean(v):
                # Batasi + buang CR/LF agar aman kalau nilainya berisi newline.
                return v[:200].replace("\r", " ").replace("\n", " ") or None
            return {
                "user_agent": _clean(headers_lc.get("user-agent", "")),
                "origin": _clean(headers_lc.get("origin", "")),
                "referer": _clean(headers_lc.get("referer", "")),
                "sec_fetch_site": _clean(headers_lc.get("sec-fetch-site", "")),
                "host": _clean(headers_lc.get("host", "")),
            }

        status_box = {"status": 0}

        async def _send(message):
            if message.get("type") == "http.response.start":
                status_box["status"] = int(message.get("status") or 0)
            await send(message)

        t0 = time.monotonic()
        try:
            await self.app(scope, receive, _send)
        finally:
            duration_ms = int((time.monotonic() - t0) * 1000)
            status = status_box["status"] or 0
            category = obs.category_for_status(status)
            threshold = _slow_threshold_ms(path)
            slow = duration_ms >= threshold
            critical = duration_ms >= int(get_settings().LOG_CRITICAL_SLOW_MS)

            # Level §13: 5xx ERROR; 401/403/413/429/slow WARNING; sisanya INFO
            if status >= 500:
                level = logging.ERROR
            elif status in (401, 403, 413, 415, 429) or slow:
                level = logging.WARNING
            else:
                level = logging.INFO

            obs.log_event(
                level, "request_end",
                method=method, path=path, status=status, duration_ms=duration_ms,
                category=category, slow=("critical" if critical else (True if slow else None)),
                threshold_ms=(threshold if slow else None),
                user_id=state.get("user_id"),
                # Pelaku ada di depan mata saat ada error — termasuk 404
                # "path tidak dikenal" yang biasanya datang dari klien
                # OpenAI-compatible (extension/CLI), bukan dari aplikasi.
                **(_caller_hints() if status >= 400 else {}),
            )

            # Metrik §19 (in-memory, tanpa DB write)
            m = obs.metrics
            m.inc("api.requests")
            m.inc(f"api.status.{status // 100}xx")
            if status == 429:
                m.inc("api.rate_limited")
            elif status == 401:
                m.inc("security.auth_failure")
            elif status == 403:
                m.inc("security.forbidden")
            if slow:
                m.inc("api.slow_requests")
                if critical:
                    m.inc("api.critical_slow_requests")
            m.observe("api", duration_ms)
            obs.clear_request_context()


# Guard DIDAHULUKAN agar CORS (ditambah setelahnya) menjadi outermost.
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RequestGuardMiddleware)

# CORS Configuration
origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]

# [Akses LAN] Origin dari perangkat lain (http://10.9.x.x:3000, http://127.0.0.1:3000,
# http://localhost:3001, dsb) tidak mungkin didaftarkan satu per satu di CORS_ORIGINS
# -> preflight dibalas 400 tanpa Access-Control-Allow-Origin dan browser melempar
# "Failed to fetch" (kasus /auth/forgot-password saat dibuka via IP LAN).
# Regex ini HANYA meloloskan loopback + jaringan privat RFC1918 (port bebas);
# origin publik tetap WAJIB tercantum eksplisit di CORS_ORIGINS.
_LOCAL_ORIGIN = (
    r"^https?://("
    r"localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|::1"
    r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
    r"|169\.254\.\d{1,3}\.\d{1,3}"
    r")(:\d{1,5})?$"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=_LOCAL_ORIGIN,
    # Preflight yang meminta Access-Control-Request-Private-Network (halaman
    # di localhost -> API di IP LAN, sebaliknya) GAGAL bila header ini tidak
    # dibalas "true" -> tetap "Failed to fetch" di browser.
    allow_private_network=True,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(weather_router)
app.include_router(roadmap_router)
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(harvest_router)
app.include_router(chat_router)
app.include_router(admin_ai_router)
app.include_router(security_router)
# [T29] Stub /v1/* untuk silencediscovery probe klien OpenAI-compatible.
app.include_router(openai_compat_router)
# [T30] Visualisasi progress & evolusi tanaman (catatan pertumbuhan + fase).
app.include_router(growth_router)
# [T31] Rating & feedback kontekstual (popup trigger-based).
app.include_router(feedback_router)


# =====================
# Bootstrap Credential Registry (credential .env = utama/bawaan)
# =====================
# Daftarkan GEMINI_API_KEY / GROQ_API_KEY ke ai_credentials sebagai baris
# source='environment' (idempotent — dedup via env_fingerprint). TIDAK
# menyimpan nilai key ke DB (hanya nama var); admin tidak perlu memasukkan
# ulang key .env. Gagal = no-op aman (gateway tetap jalan via fallback env).
def _bootstrap_ai_credentials() -> None:
    try:
        from .services.ai import credentials as _ai_cred

        summary = _ai_cred.bootstrap_environment_credentials(_sync=True)
        if summary.get("registered"):
            print(f"[AICred] bootstrap env credential: {summary['registered']}")
        if summary.get("errors"):
            print(f"[AICred] bootstrap skip/error: {summary['errors']}")
    except Exception as e:  # noqa: BLE001 — startup TIDAK boleh gagal karena ini
        print(f"[AICred] bootstrap dilewati: {type(e).__name__}")


@app.on_event("startup")
async def _startup_bootstrap_credentials() -> None:
    import threading

    threading.Thread(target=_bootstrap_ai_credentials, daemon=True).start()


# =====================
# Root endpoints
# =====================
@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "endpoints": {
            "docs": "/docs",
            "weather": "/api/v1/weather",
            "roadmap": "/api/v1/roadmap/generate",
            "health_scan": "/api/v1/health/scan",
            "growth": "/api/v1/plants/{crop_id}/growth",
        },
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": settings.APP_VERSION}


# =====================
# Error handlers
# =====================
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle unhandled exceptions globally.

    [T21 §19/§21] Response produksi TIDAK pernah memuat stack trace internal
    (kecuali DEBUG eksplisit), tetapi traceback PENUH selalu dicatat ke log
    server agar bisa ditelusuri — disertai request_id yang sama dengan yang
    dikirim di header response (§22).
    """
    request_id = getattr(request.state, "request_id", "-")
    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    print(f"[ERROR] request_id={request_id} path={request.url.path} method={request.method}\n{tb}")
    # [T24 §5/§8] Event terstruktur + kategori (traceback HANYA di server log;
    # response ke klien tetap tanpa stack trace / path file / SQL / secret).
    category = obs.category_for_exception(exc)
    obs.log_event(
        logging.ERROR, "unhandled_error",
        path=request.url.path, method=request.method, category=category,
        error_type=type(exc).__name__, error=str(exc)[:300],
        request_id=request_id,
    )
    obs.metrics.inc("api.errors")
    obs.metrics.inc(f"api.error.{category}")
    if category == "DATABASE_ERROR":
        obs.metrics.inc("db.errors")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal server error",
            "detail": str(exc) if settings.DEBUG else "Terjadi kesalahan server",
            "request_id": request_id,
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """
    Envelope konsisten untuk SEMUA HTTPException — termasuk 404 BISNIS dari
    route handler (mis. "Email tidak terdaftar di LangkahTani").

    BUG LAMA: @app.exception_handler(404) menimpa detail semua HTTPException
    berstatus 404, sehingga pesan bisnis tersamar jadi "Endpoint ... tidak
    ditemukan" — user dikira URL-nya salah padahal emailnya memang tak terdaftar.
    Hanya 404 routing asli (tanpa detail bisnis) yang kini memakai teks itu.

    Headers dari HTTPException (mis. Retry-After dari rate limiter) WAJIB
    diteruskan — tanpa ini header hilang di respons akhir.
    """
    detail = exc.detail
    if exc.status_code == 404 and (not detail or detail == "Not Found"):
        detail = f"Endpoint {request.url.path} tidak ditemukan"
    # [T24 §5] 5xx dari handler bisnis ikut tercatat terstruktur (4xx sudah
    # dicatat RequestLoggingMiddleware dengan kategori turunan status-nya).
    if exc.status_code >= 500:
        obs.log_event(
            logging.ERROR, "http_error",
            path=request.url.path, method=request.method,
            status=exc.status_code, category=obs.category_for_status(exc.status_code),
            detail=str(detail)[:300],
        )
        obs.metrics.inc("api.errors")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": "Not found" if exc.status_code == 404 else "Error",
            "detail": detail,
        },
        headers=exc.headers,
    )

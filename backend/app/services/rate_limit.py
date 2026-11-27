"""
LangkahTani - Rate Limiter (in-memory, sliding window)  [T23 §2/§3/§9/§12/§13]

Mencegah endpoint dipanggil massal: spam OTP, brute-force kode, banjir
request anonim, spam Chat AI / analisis foto / admin. Sengaja TIDAK pakai
Redis/library eksternal — backend single-instance, skala aplikasi kecil;
store in-memory + sweep berkala cukup dan nol-dependency.

KONFIGURASI TERPUSAT (§9): SEMUA angka berasal dari `Settings`
(app/config.py, env-overridable). Default = nilai yang selama ini hardcoded
di file ini, jadi perilaku lama TIDAK berubah. Tidak ada secret di sini.

STRATEGI IDENTITAS (§3) — kombinasi, bukan IP saja:
  - anonymous        -> bucket IP (x-forwarded-for / x-real-ip / client.host)
  - authenticated    -> bucket user_id dari token TERVERIFSI (server-side),
                        TIDAK pernah dari field body/header buatan klien
  - OTP sensitif     -> komposit IP + email (banyak-IP-satu-akun tetap tertahan)
  - middleware umum  -> bucket IP + bucket hash Bearer token (token tidak
                        pernah disimpan/di-log mentah — hanya sha256[:24])
  Urutan selalu LAPIS IP dulu baru LAPIS IDENTITAS, sehingga pesan 429 untuk
  kasus satu-IP (test/dev) identik dengan perilaku lama.

PEMBATASAN (§13) — penting untuk diingat:
  - Ini rate limiter IN-MEMORY per proses: benar untuk deployment
    single-instance (kondisi project saat ini). BUKAN distributed limiter.
  - Jika kelak berjalan multi-instance/pod, bucket harus dipindah ke Redis
    (cukup ganti kelas limiter — API-nya sengaja kecil: check/clear).
  - Tidak ada memory leak: tiap limiter menyapu bucket kosong tiap 300 detik
    dan hanya menyimpan timestamp float per key.
  - Di belakang reverse proxy, IP klien diambil dari X-Forwarded-For (hop
    pertama). Jika backend DIEKSPOS LANGSUNG ke internet (tanpa proxy),
    set env RATE_TRUST_PROXY_HEADERS=false agar header itu tidak bisa
    dipalsukan pembajak untuk menghindari limit per-IP.

LOGGING AMAN (§12): setiap 429 dicatat satu baris `[RateLimit] 429 ...`
berisi timestamp alami (stdout), scope, method, path, IP yang sudah
DIANONIMKAN, subjek (user id / hash token), dan retry_after. TIDAK PERNAH
mencatat: API key, Bearer token, isi image, atau data privat user.
"""
import hashlib
import ipaddress
import json
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from ..config import get_settings


def _enabled() -> bool:
    """Master switch dari konfigurasi terpusat (dibaca per-request, murah)."""
    try:
        return bool(get_settings().RATE_LIMIT_ENABLED)
    except Exception:  # noqa: BLE001 — konfigurasi rusak = jangan blokir traffic
        return True


def _mask_ip(ip: str) -> str:
    """Anonimkan IP untuk log: IPv4 -> 192.168.*.* , IPv6 -> 2 blok pertama."""
    if not ip or ip == "unknown":
        return ip or "unknown"
    if ":" in ip:
        parts = ip.split(":")
        return ":".join(parts[:2]) + ":*"
    parts = ip.split(".")
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.*.*"
    return "*"


def log_rate_limited(*, scope: str, method: str, path: str, ip: str, subject: str, retry_after: int) -> None:
    """Catat event 429 secara aman (§12 / T24 §10) — tanpa token/secret/
    konten body. Sudah memuat: timestamp, endpoint (path), request type
    (method + scope), identitas aman (subject + IP ter-anonimkan), status 429,
    kategori (scope) dan Retry-After.

    ANTI-SPAM (T24 §10): metrik dihitung SETIAP hit (dashboard tetap akurat),
    sedangkan baris log diredam per bucket (1 baris / 60 detik per
    scope+IP+subject) supaya user yang diblokir tidak membanjiri log.
    Redaman ikut ter-reset saat `limiter.clear()` dipanggil skrip uji.
    """
    try:
        from . import observability as _obs

        _obs.record_rate_limit(scope, subject, retry_after)
        if _obs.suppress_duplicate(f"rl:{scope}:{ip}:{subject}", window=60):
            return
        print(
            f"[RateLimit] 429 ts={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} "
            f"scope={scope} method={method} path={path} "
            f"status=429 category={scope} "
            f"ip={_mask_ip(ip)} subject={subject} retry_after={retry_after}"
        )
    except Exception:  # noqa: BLE001 — logging tidak boleh merusak response 429
        pass


def _trust_proxy() -> bool:
    try:
        return bool(get_settings().RATE_TRUST_PROXY_HEADERS)
    except Exception:  # noqa: BLE001
        return False  # Fail-closed


def _get_trusted_proxies_setting() -> str:
    try:
        return str(getattr(get_settings(), "RATE_TRUSTED_PROXIES", "127.0.0.1,::1") or "")
    except Exception:  # noqa: BLE001
        return "127.0.0.1,::1"


def _normalize_ip(val: str | None) -> str | None:
    """Validasi dan normalisasi string IP (IPv4 / IPv6). Return None jika invalid."""
    if not val:
        return None
    val = val.strip()
    try:
        return str(ipaddress.ip_address(val))
    except (ValueError, AttributeError):
        return None


def _is_trusted_proxy(ip_str: str | None, trusted_list: str) -> bool:
    """Cek apakah IP berada dalam daftar IP atau CIDR proxy tepercaya."""
    if not ip_str:
        return False
    try:
        target = ipaddress.ip_address(ip_str.strip())
    except (ValueError, AttributeError):
        return False

    for item in trusted_list.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            if "/" in item:
                if target in ipaddress.ip_network(item, strict=False):
                    return True
            else:
                if target == ipaddress.ip_address(item):
                    return True
        except ValueError:
            continue
    return False


class SlidingWindowLimiter:
    """
    Sliding window per klien: hitung timestamp request dalam jendela waktu.
    Melebihi max_requests dalam window_seconds -> 429 dengan sisa tunggu.
    """

    def __init__(self, max_requests: int, window_seconds: float, scope: str = "-"):
        self.max_requests = max_requests
        self.window = window_seconds
        self.scope = scope
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._last_sweep = time.monotonic()

    # ---------- identitas ----------
    @staticmethod
    def client_ip_from_headers(
        fwd: str | None,
        real_ip: str | None,
        client_host: str | None,
        cf_connecting_ip: str | None = None,
        trust_proxy: bool | None = None,
        trusted_proxies: str | None = None,
    ) -> str:
        norm_source = _normalize_ip(client_host)
        source_fallback = norm_source or (client_host.strip() if client_host and client_host.strip() else "unknown")

        should_trust = _trust_proxy() if trust_proxy is None else bool(trust_proxy)
        if not should_trust:
            return source_fallback

        trusted_list = (
            _get_trusted_proxies_setting() if trusted_proxies is None else trusted_proxies
        )

        # Peer langsung (socket / client_host) HARUS berasal dari proxy tepercaya
        if not _is_trusted_proxy(client_host, trusted_list):
            return source_fallback

        # 1. Cloudflare Connecting IP (paling otoritatif di balik Cloudflare/tunnel)
        if cf_connecting_ip:
            norm_cf = _normalize_ip(cf_connecting_ip)
            if norm_cf:
                return norm_cf

        # 2. X-Real-IP jika valid
        if real_ip:
            norm_real = _normalize_ip(real_ip)
            if norm_real:
                return norm_real

        # 3. X-Forwarded-For: telusuri dari kanan (hop terdekat proxy tepercaya)
        # Ambil hop untrusted paling kanan (client IP asli)
        if fwd:
            hops = [h.strip() for h in fwd.split(",") if h.strip()]
            for hop in reversed(hops):
                norm_hop = _normalize_ip(hop)
                if not norm_hop:
                    # Hop malformed diabaikan
                    continue
                if not _is_trusted_proxy(norm_hop, trusted_list):
                    return norm_hop

            # Jika seluruh hop valid adalah proxy tepercaya, ambil hop valid paling kiri
            for hop in hops:
                norm_hop = _normalize_ip(hop)
                if norm_hop:
                    return norm_hop

        return source_fallback

    @classmethod
    def _client_ip(cls, request: Request) -> str:
        return cls.client_ip_from_headers(
            request.headers.get("x-forwarded-for"),
            request.headers.get("x-real-ip"),
            request.client.host if request.client else None,
            cf_connecting_ip=request.headers.get("cf-connecting-ip"),
        )

    # ---------- inti jendela geser ----------
    def _hit(self, ident: str) -> int | None:
        """Catat satu hit. Return detik tunggal bila MELEBIHI limit, else None."""
        if not _enabled():
            return None
        now = time.monotonic()

        # Sweep berkala: buang key kosong agar dict tidak membesar tanpa batas
        if now - self._last_sweep > 300:
            stale = [
                k for k, q in self._hits.items()
                if not q or now - q[-1] > self.window
            ]
            for k in stale:
                self._hits.pop(k, None)
            self._last_sweep = now

        q = self._hits[ident]
        while q and now - q[0] > self.window:
            q.popleft()

        if len(q) >= self.max_requests:
            return max(1, int(self.window - (now - q[0])) + 1)
        q.append(now)
        return None

    # ---------- API publik ----------
    def check(
        self,
        request: Request,
        key: str | None = None,
        message: str = "Terlalu banyak percobaan dari perangkat ini",
        scope: str | None = None,
        subject: str | None = None,
    ) -> None:
        ip = self._client_ip(request)
        ident = key or ip
        retry = self._hit(ident)
        if retry is None:
            return
        log_rate_limited(
            scope=scope or self.scope,
            method=request.method,
            path=request.url.path,
            ip=ip,
            subject=subject or ("key" if key else "ip"),
            retry_after=retry,
        )
        raise HTTPException(
            status_code=429,
            detail=f"{message}. Coba lagi dalam {retry} detik.",
            # Standar HTTP: klien (browser/axios/fetch) membaca kapan boleh coba lagi
            headers={"Retry-After": str(retry)},
        )

    def check_ident(
        self,
        ident: str,
        *,
        ip: str = "unknown",
        method: str = "-",
        path: str = "-",
        message: str = "Terlalu banyak permintaan",
        subject: str = "key",
    ) -> int | None:
        """
        Varian untuk middleware ASGI (tanpa objek Request FastAPI).
        Return retry bila dibatasi, None bila lolos — pemanggil yang
        membangun response 429-nya sendiri.
        """
        retry = self._hit(ident)
        if retry is None:
            return None
        log_rate_limited(
            scope=self.scope, method=method, path=path,
            ip=ip, subject=subject, retry_after=retry,
        )
        return retry

    def clear(self) -> None:
        """Kosongkan semua bucket (untuk skrip uji) + redaman log 429."""
        self._hits.clear()
        try:
            from . import observability as _obs

            _obs.reset_suppression(prefix=f"rl:{self.scope}")
        except Exception:  # noqa: BLE001
            pass


class CompositeRateLimiter:
    """
    Dua lapis batas untuk aksi sensitif akun (OTP):
      - lapis IP   : check(request) selalu dijalankan
      - lapis email: check(request, identity=email) — bucket terpisah per
                     email + aksi pemanggil, jadi many-IPs-one-account tetap
                     tertahan meski tiap IP di bawah batasnya sendiri
    Pesan 429 dibedakan: "dari perangkat ini" (IP) vs "untuk email ini".
    """

    def __init__(
        self,
        ip_max: int,
        ip_window: float,
        id_max: int,
        id_window: float,
        scope: str = "-",
    ):
        self.ip_limiter = SlidingWindowLimiter(ip_max, ip_window, scope=scope)
        self.id_limiter = SlidingWindowLimiter(id_max, id_window, scope=f"{scope}_identity")

    def check(self, request: Request, identity: str | None = None) -> None:
        # Lapis 1: IP
        self.ip_limiter.check(request)
        # Lapis 2: email (bucket per email + aksi pemanggil)
        if identity and identity.strip():
            self.id_limiter.check(
                request,
                key=f"{self.id_limiter.max_requests}:{identity.strip().lower()}",
                message="Terlalu banyak permintaan untuk email ini",
                subject="email",
            )

    def clear(self) -> None:
        self.ip_limiter.clear()
        self.id_limiter.clear()


# =====================
# Instance limiter — angka dari konfigurasi terpusat (app/config.py)
# =====================
_s = get_settings()

# --- OTP: KOMPOSIT (IP + email) sesuai strategi keamanan akun ---
# forgot-password: sumber email OTP. IP 3/5m (anti spam massal);
# email 3/15m — window lebih panjang agar ganti-IP tidak membantu.
forgot_limiter = CompositeRateLimiter(
    ip_max=_s.RATE_OTP_FORGOT_IP_PER_5MIN, ip_window=300,
    id_max=_s.RATE_OTP_FORGOT_EMAIL_PER_15MIN, id_window=900,
    scope="otp_forgot",
)
# verify-otp & reset-password: percobaan kode. IP 8/5m; email 10/15m
# (satu email boleh dicoba dari perangkat berbeda, tapi tetap ada batas).
otp_verify_limiter = CompositeRateLimiter(
    ip_max=_s.RATE_OTP_VERIFY_IP_PER_5MIN, ip_window=300,
    id_max=_s.RATE_OTP_VERIFY_EMAIL_PER_15MIN, id_window=900,
    scope="otp_verify",
)
# auth/exists: pre-check email di alur daftar (10/5 menit, IP saja —
# membaca data publik, bukan aksi sensitif akun)
exists_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_AUTH_EXISTS_PER_5MIN, window_seconds=300, scope="auth_exists",
)
# --- Admin (super_admin only): komposit juga, identity = email target ---
# admin create-user: ikut mengirim OTP email (IP 5/10m; email target 3/jam)
otp_create_limiter = CompositeRateLimiter(
    ip_max=_s.RATE_OTP_CREATE_IP_PER_10MIN, ip_window=600,
    id_max=_s.RATE_OTP_CREATE_EMAIL_PER_HOUR, id_window=3600,
    scope="otp_create",
)
# admin resend-otp: IP 3/5m; email target 3/15m
otp_resend_limiter = CompositeRateLimiter(
    ip_max=_s.RATE_OTP_RESEND_IP_PER_5MIN, ip_window=300,
    id_max=_s.RATE_OTP_RESEND_EMAIL_PER_15MIN, id_window=900,
    scope="otp_resend",
)
# admin verify-otp: mengonsumsi kode — email target 10/15m
admin_verify_limiter = CompositeRateLimiter(
    ip_max=_s.RATE_OTP_ADMIN_VERIFY_IP_PER_5MIN, ip_window=300,
    id_max=_s.RATE_OTP_ADMIN_VERIFY_EMAIL_PER_15MIN, id_window=900,
    scope="otp_admin_verify",
)
# --- AI / API mahal: lapis IP (murah) + lapis user (identitas token) ---
# health scan: panggil Gemini Vision berbayar per request (6 / 5 menit)
scan_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_SCAN_PER_5MIN, window_seconds=300, scope="health_scan",
)
scan_user_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_SCAN_PER_5MIN, window_seconds=300, scope="health_scan_user",
)
# roadmap generate: panggil Gemini + simpan DB (6 / 5 menit)
roadmap_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_ROADMAP_PER_5MIN, window_seconds=300, scope="roadmap_generate",
)
roadmap_user_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_ROADMAP_PER_5MIN, window_seconds=300, scope="roadmap_generate_user",
)
# weather: API gratis Open-Meteo, dipakai polling dashboard — longgar (20 / menit)
weather_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_WEATHER_PER_MINUTE, window_seconds=60, scope="weather",
)
# tulis panen / evaluasi achievement (anti-spam, tanpa panggilan eksternal)
harvest_write_user_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_HARVEST_WRITE_PER_5MIN, window_seconds=300, scope="harvest_write_user",
)
evaluate_user_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_EVALUATE_PER_5MIN, window_seconds=300, scope="evaluate_user",
)
# T30 - visualisasi pertumbuhan: baca (riwayat catatan) & tulis (catatan/
# konfirmasi fase). Query DB ter-index, tanpa panggilan eksternal, jadi
# batasnya longgar; tujuannya anti-spam, bukan membatasi query sah.
growth_read_user_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_GROWTH_READ_PER_MINUTE, window_seconds=60, scope="growth_read_user",
)
growth_write_user_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_GROWTH_WRITE_PER_5MIN, window_seconds=300, scope="growth_write_user",
)
# growth analysis (Analisis Tanaman): 1 panggilan Gemini Vision berbayar per
# request -> lapis IP + lapis identitas, ketat seperti scan kesehatan.
growth_analysis_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_GROWTH_ANALYSIS_PER_5MIN, window_seconds=300, scope="growth_analysis",
)
growth_analysis_user_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_GROWTH_ANALYSIS_PER_5MIN, window_seconds=300, scope="growth_analysis_user",
)
# Chat AI: batas teks pakai limiter DINAMIS admin (lihat routers/chat.py);
# batas TERPISAH untuk chat berisi foto (analisis = resource jauh lebih mahal)
chat_image_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_CHAT_IMAGE_PER_MINUTE, window_seconds=60, scope="chat_image",
)
# --- Umum (middleware ASGI): burst guard utk semua /api/v1/* ---
general_ip_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_GENERAL_IP_PER_MINUTE, window_seconds=60, scope="general_ip",
)
general_token_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_GENERAL_TOKEN_PER_MINUTE, window_seconds=60, scope="general_token",
)
# --- Admin (§7): lapis IP + lapis akun admin, berlaku utk SEMUA route admin ---
admin_ip_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_ADMIN_IP_PER_MINUTE, window_seconds=60, scope="admin_ip",
)
admin_user_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_ADMIN_USER_PER_MINUTE, window_seconds=60, scope="admin_user",
)
# --- Admin x provider AI (test nyata 1 provider = 1 panggilan AI) ---
admin_ai_test_limiter = SlidingWindowLimiter(
    max_requests=_s.RATE_ADMIN_AI_TEST_PER_MINUTE, window_seconds=60, scope="admin_ai_test",
)


# =====================
# Cek komposit (IP + email) — dipanggil DI AWAL HANDLER, bukan Depends,
# karena butuh email dari body dan tidak boleh mengubah skema body.
# =====================
def check_forgot_composite(request: Request, email: str) -> None:
    """Lapis IP + lapis email target (sumber email OTP)."""
    forgot_limiter.check(request, identity=email)


def check_otp_verify_composite(request: Request, email: str) -> None:
    """Lapis IP + lapis email (verify & reset-password memakai skema sama)."""
    otp_verify_limiter.check(request, identity=email)


def check_otp_resend_composite(request: Request, email: str) -> None:
    otp_resend_limiter.check(request, identity=email)


def check_otp_create_composite(request: Request, email: str) -> None:
    otp_create_limiter.check(request, identity=email)


def check_admin_verify_composite(request: Request, email: str) -> None:
    admin_verify_limiter.check(request, identity=email)


# --- Dependensi sederhana via Depends (hanya Request, tanpa body) ---
def check_exists_limit(request: Request) -> None:
    exists_limiter.check(request)


def check_scan_limit(request: Request) -> None:
    scan_limiter.check(request, message="Terlalu banyak analisis foto. Coba lagi nanti.")


def check_growth_analysis_limit(request: Request) -> None:
    growth_analysis_limiter.check(
        request, message="Terlalu banyak analisis tanaman. Coba lagi nanti."
    )


def check_roadmap_limit(request: Request) -> None:
    roadmap_limiter.check(request)


def check_weather_limit(request: Request) -> None:
    weather_limiter.check(request)


# --- Lapis IDENTITAS (user_id dari token tervalidasi) untuk endpoint berat ---
# Selalu dipanggil SETELAH lapis IP di endpoint yang sama, sehingga pesan 429
# pada lingkungan satu-IP (test/dev) tetap sama seperti sebelumnya.
def check_user_limit(limiter: SlidingWindowLimiter, request: Request, user_id: str, message: str) -> None:
    """Lapis identitas per user_id (dari token tervalidasi) — bukan dari body."""
    limiter.check(
        request,
        key=f"{limiter.scope}:{user_id}",
        message=message,
        subject="user",
    )


# =====================
# [T23 §2] Middleware umum (burst guard) — ASGI murni, tanpa Redis.
# Berjalan SEBELUM routing: semua /api/v1/* dibatasi per IP dan per token.
# Endpoint spesifik (OTP, AI, scan, admin) punya batas LEBIH KETAT lagi di
# level handler — middleware ini hanya lapis pertama yang paling longgar.
# =====================
def _sha256_token(token: str) -> str:
    """Hash token untuk bucket — token TIDAK PERNAH disimpan/hasil log mentah."""
    return hashlib.sha256(token.encode("utf-8", "ignore")).hexdigest()[:24]


class RateLimitMiddleware:
    """ASGI murni (aman untuk SSE — tidak menyentuh response body)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or not _enabled():
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if not path.startswith("/api/v1/"):
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        ip = SlidingWindowLimiter.client_ip_from_headers(
            headers.get("x-forwarded-for"),
            headers.get("x-real-ip"),
            (scope.get("client") or (None,))[0],
            cf_connecting_ip=headers.get("cf-connecting-ip"),
        )
        method = scope.get("method", "-")
        auth = headers.get("authorization") or ""
        token = auth.split(" ", 1)[1].strip() if auth.lower().startswith("bearer ") else None

        retry = general_ip_limiter.check_ident(
            ip, ip=ip, method=method, path=path,
            message="Terlalu banyak permintaan dari perangkat ini",
            subject="ip",
        )
        if retry is None and token:
            retry = general_token_limiter.check_ident(
                f"tok:{_sha256_token(token)}", ip=ip, method=method, path=path,
                message="Terlalu banyak permintaan, mohon tunggu sebentar",
                subject="token",
            )

        if retry is not None:
            body = json.dumps(
                {
                    "success": False,
                    "error": "Error",
                    "detail": f"Terlalu banyak permintaan. Coba lagi dalam {retry} detik.",
                },
                ensure_ascii=False,
            ).encode("utf-8")
            await send({
                "type": "http.response.start",
                "status": 429,
                "headers": [
                    (b"content-type", b"application/json; charset=utf-8"),
                    (b"content-length", str(len(body)).encode()),
                    (b"retry-after", str(retry).encode()),
                ],
            })
            await send({"type": "http.response.body", "body": body})
            return

        await self.app(scope, receive, send)

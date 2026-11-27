"""
LangkahTani Backend - Configuration
Loads environment variables and provides settings.
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    APP_NAME: str = "LangkahTani API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:3001"

    # Open-Meteo (free, no API key needed)
    OPEN_METEO_BASE_URL: str = "https://api.open-meteo.com/v1"

    # Google Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_API_KEY_2: str = ""  # Backup key 2
    GEMINI_API_KEY_3: str = ""  # Backup key 3
    GEMINI_MODEL: str = "gemini-3.6-flash"

    # Groq (chat teks cepat — Llama). Opsional: kosong = router
    # otomatis memakai Gemini untuk semua chat.
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "qwen/qwen3.8-27b"  # llama-3.1-8b-instant sudah di-retire Groq

    # OpenRouter (router multi-model). Opsional: kosong = OpenRouter hanya
    # aktif bila key + model didaftarkan via Admin (registry).
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_API_KEY_2: str = ""  # Backup key 2
    OPENROUTER_MODEL: str = ""  # fallback model env (kosong = wajib via Admin)

    # Chat AI
    # Batas pesan/permintaan user (rate limit), configurable via env.
    AI_CHAT_RPM_LIMIT: int = 10       # chat request per user per menit
    AI_CHAT_DAILY_LIMIT: int = 100    # chat request per user per hari
    # Jumlah pesan terakhir yang dikirim ke provider sebagai konteks
    # conversation (menghemat token; cukup untuk follow-up wajar)
    # BUDGET ITPM GROQ 7.000 tok/menit (free tier): total prompt 2 chat/
    # menit HARUS < 7.000. Kurang dari ~5.500 tok/chat dengan margin output.
    AI_CHAT_CONTEXT_MESSAGES: int = 8
    # PENTING: JANGAN di bawah 1024 — model thinking (qwen3) memakai token
    # untuk reasoning sebelum konten; budget kecil = konten KOSONG walau
    # HTTP 200 (gejala: titik-3 chat bergantung tanpa jawaban).
    AI_MAX_OUTPUT_TOKENS: int = 4096   # cap jawaban AI — 4096 agar model
    # THINKING (gemini-3.6-flash dkk) tetap punya ruang berpikir + jawaban
    # tuntas; 1024 dulu membuat jawaban terpotong di tengah (finish=max_tokens)
    AI_HISTORY_MAX_CHARS: int = 3000   # budget total karakter riwayat chat
    # Batas karakter knowledge yang disisipkan ke prompt per sumber
    AI_KNOWLEDGE_SNIPPET_CHARS: int = 500
    # T19 §15: timeout per panggilan provider (detik) — DULU hardcoded 30.0
    # di services/ai/providers.py. Default TETAP 30 (perilaku tidak berubah),
    # tapi kini dapat disesuaikan lewat env tanpa menyentuh kode.
    AI_PROVIDER_TIMEOUT: float = 30.0
    # T19 §15: budget waktu TOTAL satu request chat (detik) di AI Gateway —
    # dijaga SEBELUM pindah ke kandidat/provider berikutnya (TIDAK memutus
    # stream yang sedang mengalir, jadi jawaban panjang tetap utuh).
    # Gunanya: rantai kandidat (retry primary x2 + rotasi model Gemini 6 +
    # fallback antar provider) secara teoretis bisa >6 menit; data produksi
    # p95=6,7s & max=47s -> default 150s jauh di atas normal (tidak mengubah
    # apa pun untuk request sehat), hanya menghentikan kasus patologis.
    AI_GATEWAY_MAX_SECONDS: float = 150.0

    # =====================
    # [T23 §9] RATE LIMITING — konfigurasi terpusat (env-overridable)
    # =====================
    # Semua angka di bawah DEFAULT = nilai yang SELAMA INI hardcoded di
    # services/rate_limit.py (perilaku lama TIDAK berubah). Ubah lewat env
    # tanpa menyentuh kode; jangan taruh secret di sini.
    RATE_LIMIT_ENABLED: bool = True       # master switch (false = semua lewat)
    # Percayai X-Forwarded-For / X-Real-IP / CF-Connecting-IP.
    # Default false (anti-spoofing). Aktifkan HANYA bila backend berada
    # di belakang reverse proxy / tunnel tepercaya.
    RATE_TRUST_PROXY_HEADERS: bool = False
    # Daftar IP / CIDR proxy tepercaya (pemisah koma).
    # Default: loopback (127.0.0.1, ::1) untuk tunnel/proxy lokal.
    RATE_TRUSTED_PROXIES: str = "127.0.0.1,::1"
    # Umum (burst guard ASGI utk semua /api/v1/*)
    RATE_GENERAL_IP_PER_MINUTE: int = 600      # per IP (anonymous & backstop)
    RATE_GENERAL_TOKEN_PER_MINUTE: int = 900   # per Bearer token (hash, tdk disimpan)
    # Admin (lapis IP + lapis akun admin)
    RATE_ADMIN_IP_PER_MINUTE: int = 240
    RATE_ADMIN_USER_PER_MINUTE: int = 180
    RATE_ADMIN_AI_TEST_PER_MINUTE: int = 10    # POST /admin/ai/providers/{id}/test (panggil AI)
    # Chat AI (per user; text & image dibedakan)
    RATE_CHAT_IMAGE_PER_MINUTE: int = 6        # chat DENGAN foto (analisis)
    # Endpoint berat / berbayar (lapis IP tetap, lapis user DITAMBAH)
    RATE_SCAN_PER_5MIN: int = 6                # /health/scan (Gemini Vision)
    RATE_ROADMAP_PER_5MIN: int = 6             # /roadmap/generate (Gemini + tulis DB)
    RATE_HARVEST_WRITE_PER_5MIN: int = 30      # POST /harvests
    RATE_EVALUATE_PER_5MIN: int = 30           # POST /achievements/evaluate
    # Visualisasi pertumbuhan (T30): baca ringan (DB index), tulis murah
    # tanpa panggilan eksternal -> batas longgar, tetap anti-spam.
    RATE_GROWTH_READ_PER_MINUTE: int = 120     # GET /plants/{id}/growth & /phase-history
    RATE_GROWTH_WRITE_PER_5MIN: int = 60       # POST/PATCH/DELETE growth-logs, fase
    # Analisis Tanaman (AI Vision): 1 panggilan Gemini berbayar per request —
    # ikat ketat seperti scan kesehatan (6 / 5 menit default).
    RATE_GROWTH_ANALYSIS_PER_5MIN: int = 6     # POST /plants/{id}/analyses
    RATE_WEATHER_PER_MINUTE: int = 20          # /weather (Open-Meteo)
    RATE_AUTH_EXISTS_PER_5MIN: int = 10        # POST /auth/exists
    # OTP / auth (komposit IP + email) — paling ketat
    RATE_OTP_FORGOT_IP_PER_5MIN: int = 3
    RATE_OTP_FORGOT_EMAIL_PER_15MIN: int = 3
    RATE_OTP_VERIFY_IP_PER_5MIN: int = 8
    RATE_OTP_VERIFY_EMAIL_PER_15MIN: int = 10
    RATE_OTP_CREATE_IP_PER_10MIN: int = 5
    RATE_OTP_CREATE_EMAIL_PER_HOUR: int = 3
    RATE_OTP_RESEND_IP_PER_5MIN: int = 3
    RATE_OTP_RESEND_EMAIL_PER_15MIN: int = 3
    RATE_OTP_ADMIN_VERIFY_IP_PER_5MIN: int = 8
    RATE_OTP_ADMIN_VERIFY_EMAIL_PER_15MIN: int = 10
    # Batas pagination / pencarian (§10 — cegah query besar)
    RATE_MAX_PAGE_LIMIT: int = 500             # cap `limit` query param mana pun
    RATE_MAX_SEARCH_CHARS: int = 100           # cap panjang `search`/`q`

    # =====================
    # [T24 §13/§15/§21] LOGGING & MONITORING
    # =====================
    # Level: DEBUG (dev) / INFO / WARNING / ERROR / CRITICAL.
    # Jika DEBUG=true dan LOG_LEVEL tidak diubah -> otomatis DEBUG (dev).
    LOG_LEVEL: str = "INFO"
    # json (produksi, satu baris JSON) | text (development, mudah dibaca)
    LOG_FORMAT: str = "json"
    # Kosong = tulis ke STDOUT (aman — biarkan systemd/docker yang merotasi).
    # Diisi -> RotatingFileHandler (retensi terbatas, log tak pernah penuh disk).
    LOG_FILE: str = ""
    LOG_MAX_BYTES: int = 5 * 1024 * 1024       # 5 MB per file
    LOG_BACKUP_COUNT: int = 5                  # ~30 MB maksimum total
    # Slow request (§14) — threshold dari pengukuran baseline T21/T22:
    # endpoint biasa normalnya 1-800ms; AI streaming normalnya 3-50s.
    LOG_SLOW_MS: int = 2000                    # request biasa >2s = WARNING
    LOG_CRITICAL_SLOW_MS: int = 10000          # >10s = critical slow (WARNING + flag)
    AI_SLOW_MS: int = 30000                    # stream AI >30s = WARNING

    # Supabase
    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""

    # Rahasia backend untuk mengenkripsi API key credential AI yang disimpan
    # admin di DB (tabel ai_credentials, migrasi 040). Opsional: kosong ->
    # kunci derive dari SUPABASE_SERVICE_ROLE_KEY (tetap rahasia backend).
    # TIDAK PERNAH dikirim ke frontend / log / response API.
    AI_CREDENTIAL_SECRET: str = ""

    # Resend Email
    RESEND_API_KEY: str = ""
    # Sender address must use a domain verified at resend.com/domains
    # (e.g. "LangkahTani <noreply@your-domain.com>")
    RESEND_FROM_EMAIL: str = "LangkahTani <onboarding@resend.dev>"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()

"""Unit test AI Gateway / Model Router (in-process) — TANPA DB, TANPA jaringan.

Jalankan: cd backend && python -X utf8 scripts/test_ai_gateway.py

Mengapa skrip ini ada
---------------------
Setelah migrasi Chat AI ke AI Gateway (Tahap 2), seluruh keputusan provider
(routing, capability, circuit breaker, retry, fallback, degraded dispatch)
pindah dari chat.py ke app/services/ai/gateway/. Skrip ini membuktikan bahwa
perilaku gateway IDENTIK dengan rantai lama di chat.py — memakai fake provider
+ fake breaker sehingga bebas kuota Gemini/Groq dan bebas DB (kejadian nyata:
kuota harian free-tier Gemini 20 request/project habis di tengah sesi).

Kasus yang dijamin:
  1. Smart Router : image->gemini, mode analisis->gemini, super_cepat->groq,
                    ringan->groq, kompleks->gemini (reason persis router lama)
  2. Vision gate  : foto tanpa provider vision aktif -> VisionUnavailable
  3. Capability   : gambar TIDAK PERNAH jatuh ke provider text-only
  4. Breaker      : alih provider + suffix reason persis lama
                    " (X dilumpuhkan breaker kuota -> Y)" / " (probe)"
  5. Rantai fallback = kandidat sehat (breaker CLOSED), urutan registry
  6. Stream       : retry primary non-kuota (1x, +delay); kuota TIDAK di-retry;
                    trip breaker: primary SELALU, fallback hanya bila belum teks
  7. Degraded     : provider tanpa key diam-diam memakai kandidat capable
  8. Ekstensibilitas: provider baru = daftarkan di registry, tanpa ubah Chat AI
  9. Keamanan     : str(error) IDENTIK (log + klasifikasi breaker sama),
                    repr adapter tidak pernah memuat API key
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ai.gateway import (  # noqa: E402
    AIGateway,
    GeminiProvider,
    GroqProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderQuotaError,
    ProviderRegistry,
    VisionUnavailable,
    normalize_error,
)
from app.services.ai.gateway.base import AIProvider  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def run(coro):
    return asyncio.run(coro)


async def drain(stream) -> tuple[list[str], Exception | None]:
    """Iterasi stream penuh -> (kumpulan delta, exception bila gagal)."""
    chunks: list[str] = []
    try:
        async for c in stream:
            chunks.append(c)
    except Exception as e:  # noqa: BLE001
        return chunks, e
    return chunks, None


# ============================================================
# Fake provider + fake breaker (tanpa jaringan, tanpa env key)
# ============================================================
class FakeProvider(AIProvider):
    """Adapter scripted: perilaku per panggilan stream via `behaviors`.

    behaviors -> di-pop tiap panggilan (elemen terakhir dipakai berulang):
      "ok"              : yield chunks sukses
      "error"           : ProviderError non-kuota SEBELUM teks (layak retry)
      "quota"           : ProviderQuotaError (kuota: TIDAK di-retry, trip)
      "raw"             : Exception mentah (menguji normalisasi gateway)
      "text_then_error" : yield 1 chunk lalu error non-kuota
      "text_then_quota" : yield 1 chunk lalu kuota (fallback dgn teks -> no trip)
    """

    def __init__(
        self,
        slug: str,
        *,
        image: bool = False,
        available: bool = True,
        model: str = "fake-model-1",
        behaviors: list[str] | None = None,
        chunks: list[str] | None = None,
        usage: dict | None = None,
        auth_error: str | None = None,
    ) -> None:
        self.slug = slug
        self.label = slug.title()
        self.capabilities = ProviderCapabilities(streaming=True, image=image)
        self._available = available
        self._model = model
        self._behaviors = list(behaviors or ["ok"])
        self._chunks = chunks if chunks is not None else [
            f"Halo dari {slug}. ",
            "Ini jawaban lengkapnya.",
        ]
        self._usage = usage if usage is not None else {"input": 11, "output": 22}
        self._auth_error = auth_error
        self.calls = 0
        self.images_seen: list[bytes | None] = []
        self.reports: list[tuple[bool, str | None]] = []

    def is_available(self) -> bool:
        return self._available

    def report_status(self, ok: bool, error: str | None = None) -> None:
        # Pelacak laporan credential (Tahap 4) — dipanggil gateway per stream.
        self.reports.append((ok, error))

    def resolve_model(self) -> str | None:
        return self._model

    def last_usage(self) -> dict:
        return self._usage

    async def stream(
        self,
        messages: list[dict],
        *,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ):
        self.calls += 1
        self.images_seen.append(image_bytes)
        if self._auth_error:
            raise ProviderError(self._auth_error)
        b = (
            self._behaviors.pop(0)
            if len(self._behaviors) > 1
            else (self._behaviors[0] if self._behaviors else "ok")
        )
        if b == "quota":
            raise ProviderQuotaError(f"{self.slug} HTTP 429: quota exhausted")
        if b == "error":
            raise ProviderError(f"{self.slug} 503 high demand")
        if b == "raw":
            raise Exception("upstream 502 bad gateway")  # noqa: BLE001
        if b == "text_then_quota":
            yield self._chunks[0]
            raise ProviderQuotaError(f"{self.slug} HTTP 429: quota exhausted")
        if b == "text_then_error":
            yield self._chunks[0]
            raise ProviderError(f"{self.slug} 503 high demand")
        for c in self._chunks:
            yield c


class FakeBreaker:
    """Pengganti services.ai.circuit_breaker — state 100% di uji test."""

    def __init__(self, open_slugs: set[str] | None = None) -> None:
        self.open: set[str] = set(open_slugs or set())
        self.quota_failures: list[tuple[str, str]] = []
        self.successes: list[str] = []

    def is_open(self, provider: str) -> bool:
        return provider in self.open

    def record_quota_failure(self, provider: str, reason: str = "") -> None:
        self.quota_failures.append((provider, reason))

    def record_success(self, provider: str) -> None:
        self.successes.append(provider)


def make_gateway(
    providers_list: list[FakeProvider],
    *,
    open_slugs: set[str] | None = None,
    vision: bool = True,
) -> tuple[AIGateway, FakeBreaker]:
    brk = FakeBreaker(open_slugs)
    gw = AIGateway(
        registry=ProviderRegistry(providers_list),
        breaker=brk,
        vision_available=lambda: vision,
        retry_delay=0.0,  # tanpa sleep 1.5s agar test cepat
    )
    return gw, brk


def std_providers() -> list[FakeProvider]:
    """Susunan default: Gemini (vision) lalu Groq (teks) — seperti registry asli."""
    return [
        FakeProvider("gemini", image=True, model="gemini-3.6-flash"),
        FakeProvider("groq", image=False, model="qwen/qwen3.8-27b"),
    ]


MSG = [{"role": "user", "content": "halo"}]


# ============================================================
# A. PERENCANAAN (plan) — identik Smart Router + breaker lama
# ============================================================
print("\nA. Smart Router & rencana (plan)")

ps = std_providers()
gw, _ = make_gateway(ps)

plan = gw.plan(has_image=True, mode="otomatis", question="cek daun")
check(
    "image -> gemini/image_analysis",
    plan.provider == "gemini" and plan.reason == "image_analysis",
    f"{plan.provider}/{plan.reason}",
)

plan = gw.plan(has_image=False, mode="analisis", question="x")
check(
    "mode analisis -> gemini/mode_analisis",
    plan.provider == "gemini" and plan.reason == "mode_analisis",
    f"{plan.provider}/{plan.reason}",
)

plan = gw.plan(has_image=False, mode="super_cepat", question="x")
check(
    "mode super_cepat -> groq/mode_super_cepat",
    plan.provider == "groq" and plan.reason == "mode_super_cepat",
    f"{plan.provider}/{plan.reason}",
)

plan = gw.plan(has_image=False, mode="otomatis", question="halo")
check(
    "pertanyaan ringan -> groq/otomatis_pertanyaan_ringan",
    plan.provider == "groq" and plan.reason == "otomatis_pertanyaan_ringan",
    f"{plan.provider}/{plan.reason}",
)

plan = gw.plan(
    has_image=False,
    mode="otomatis",
    question="mengapa daun cabai saya menguning dan bagaimana cara mengatasinya?",
)
check(
    "pertanyaan kompleks -> gemini/otomatis_pertanyaan_kompleks",
    plan.provider == "gemini" and plan.reason == "otomatis_pertanyaan_kompleks",
    f"{plan.provider}/{plan.reason}",
)

gw_off, _ = make_gateway(std_providers(), vision=False)
try:
    gw_off.plan(has_image=True, mode="otomatis", question="cek daun")
    check("vision gate mati -> VisionUnavailable", False, "tidak dilempar")
except VisionUnavailable as e:
    check("vision gate mati -> VisionUnavailable", True, str(e)[:40])

plan = gw.plan(has_image=True, mode="otomatis", question="cek daun")
check(
    "capability: rantai fallback foto TIDAK berisi provider teks-only",
    "groq" not in plan.fallback_chain and plan.fallback_chain == [],
    str(plan.fallback_chain),
)

gw_p, _ = make_gateway(std_providers(), open_slugs={"gemini"})
plan = gw_p.plan(has_image=True, mode="otomatis", question="cek daun")
check(
    "foto + primary open tanpa vision pengganti -> suffix ' (probe)'",
    plan.provider == "gemini" and plan.reason.endswith(" (probe)"),
    plan.reason,
)

gw_s, _ = make_gateway(std_providers(), open_slugs={"groq"})
plan = gw_s.plan(has_image=False, mode="super_cepat", question="x")
check(
    "primary open + alternatif sehat -> suffix alih persis lama",
    plan.provider == "gemini"
    and plan.reason
    == "mode_super_cepat (groq dilumpuhkan breaker kuota -> gemini)",
    plan.reason,
)

gw_b, _ = make_gateway(std_providers(), open_slugs={"groq", "gemini"})
plan = gw_b.plan(has_image=False, mode="super_cepat", question="x")
check(
    "semua open -> tetap primary + suffix ' (probe)'",
    plan.provider == "groq" and plan.reason.endswith(" (probe)"),
    plan.reason,
)

gw_c, _ = make_gateway(std_providers(), open_slugs={"groq"})
plan = gw_c.plan(has_image=False, mode="analisis", question="x")
check(
    "rantai fallback MEMBUANG kandidat yang open (persis _fallback_skipped)",
    plan.provider == "gemini" and plan.fallback_chain == [],
    str(plan.fallback_chain),
)

gw_n, _ = make_gateway(std_providers())
plan = gw_n.plan(has_image=False, mode="analisis", question="x")
check(
    "rantai fallback sehat = [groq] (urutan registry)",
    plan.fallback_chain == ["groq"],
    str(plan.fallback_chain),
)

# ============================================================
# B. EKSEKUSI STREAM
# ============================================================
print("\nB. Eksekusi stream (retry / fallback / trip)")

# B1. Sukses primer
ps = std_providers()
gw, brk = make_gateway(ps)
plan = gw.plan(has_image=False, mode="analisis", question="x")
stream = gw.stream(plan, MSG)
check(
    "used_provider awal = provider rencana (inisial persis lama)",
    stream.used_provider == plan.provider,
    str(stream.used_provider),
)
chunks, exc = run(drain(stream))
joined = "".join(chunks)
check("stream sukses: semua delta diterima", exc is None and len(chunks) == 2, joined)
check("stream sukses: used_provider akhir = primary", stream.used_provider == "gemini")
check(
    "stream sukses: last_usage dari adapter terakhir",
    stream.last_usage() == {"input": 11, "output": 22},
    str(stream.last_usage()),
)
check(
    "stream sukses: gambar diteruskan ke adapter (teks: None)",
    ps[0].images_seen == [None] and ps[1].calls == 0,
    f"gemini.calls={ps[0].calls}, groq.calls={ps[1].calls}",
)

# B2. Error non-kuota primer -> retry 1x, SUKSES (fallback tak dipakai)
ps = [
    FakeProvider("gemini", image=True, behaviors=["error", "ok"]),
    FakeProvider("groq"),
]
gw, brk = make_gateway(ps)
plan = gw.plan(has_image=False, mode="analisis", question="x")
chunks, exc = run(drain(gw.stream(plan, MSG)))
check(
    "primary non-kuota -> retry 1x lalu sukses",
    exc is None and ps[0].calls == 2,
    f"calls={ps[0].calls}",
)
check("primary non-kuota sukses -> fallback tak dipakai", ps[1].calls == 0)
check("primary non-kuota sukses -> TIDAK trip breaker", brk.quota_failures == [])

# B3. Error non-kuota primer habis (2x) -> fallback dipakai 1x
ps = [
    FakeProvider("gemini", image=True, behaviors=["error", "error"]),
    FakeProvider("groq", behaviors=["ok"]),
]
gw, brk = make_gateway(ps)
plan = gw.plan(has_image=False, mode="analisis", question="x")
stream = gw.stream(plan, MSG)
chunks, exc = run(drain(stream))
check(
    "primary non-kuota 2x gagal -> fallback mengambil alih",
    exc is None and stream.used_provider == "groq" and ps[1].calls == 1,
    f"used={stream.used_provider}, fb.calls={ps[1].calls}",
)
check(
    "primary non-kuota -> TIDAK trip (hanya kuota yang melumpuhkan)",
    brk.quota_failures == [],
)

# B4. Kuota primer -> TIDAK retry, trip primary dgn errornya, fallback sukses
ps = [
    FakeProvider("gemini", image=True, behaviors=["quota"]),
    FakeProvider("groq", behaviors=["ok"]),
]
gw, brk = make_gateway(ps)
plan = gw.plan(has_image=False, mode="analisis", question="x")
stream = gw.stream(plan, MSG)
chunks, exc = run(drain(stream))
check(
    "kuota primary -> TIDAK di-retry (cuma 1 panggilan)",
    ps[0].calls == 1,
    f"calls={ps[0].calls}",
)
check(
    "kuota primary -> fallback sukses tanpa error ke klien",
    exc is None and stream.used_provider == "groq",
    f"used={stream.used_provider}",
)
check(
    "kuota primary -> trip breaker DENGAN (provider, error) SENDIRI",
    brk.quota_failures
    == [("gemini", "gemini HTTP 429: quota exhausted")],
    str(brk.quota_failures),
)
check("kuota primary -> tercatat di stream.tripped", stream.tripped == ["gemini"])

# B5. Kuota fallback sebelum ada teks -> fallback ikut trip
ps = [
    FakeProvider("gemini", image=True, behaviors=["error", "error"]),
    FakeProvider("groq", behaviors=["quota"]),
]
gw, brk = make_gateway(ps)
plan = gw.plan(has_image=False, mode="analisis", question="x")
stream = gw.stream(plan, MSG)
chunks, exc = run(drain(stream))
check(
    "fallback kuota tanpa teks -> error kuota menerus ke atas",
    isinstance(exc, ProviderQuotaError) and "429" in str(exc),
    str(exc),
)
check(
    "fallback kuota tanpa teks -> fallback di-trip, primary (non-kuota) tidak",
    stream.tripped == ["groq"]
    and brk.quota_failures == [("groq", "groq HTTP 429: quota exhausted")],
    f"tripped={stream.tripped}, failures={brk.quota_failures}",
)

# B6. Kuota fallback SETELAH ada teks -> TIDAK di-trip (persis cabang lama)
ps = [
    FakeProvider(
        "gemini",
        image=True,
        behaviors=["text_then_error"],
        chunks=["Bagian pertama. ", "lanjut"],
    ),
    FakeProvider("groq", behaviors=["text_then_quota"], chunks=["dari groq"]),
]
gw, brk = make_gateway(ps)
plan = gw.plan(has_image=False, mode="analisis", question="x")
stream = gw.stream(plan, MSG)
chunks, exc = run(drain(stream))
check(
    "teks parsial terkumpul sebelum fallback (jawaban tak hilang)",
    chunks == ["Bagian pertama. ", "dari groq"],
    str(chunks),
)
check(
    "fallback kuota SETELAH ada teks -> TIDAK trip breaker",
    stream.tripped == [] and brk.quota_failures == [],
    f"tripped={stream.tripped}",
)
check(
    "fallback kuota setelah teks -> error tetap menerus (chat -> event error)",
    isinstance(exc, ProviderQuotaError),
    str(exc),
)

# B7. GAMBAR tidak pernah jatuh ke provider text-only
ps = [
    FakeProvider("gemini", image=True, behaviors=["quota"]),
    FakeProvider("groq", image=False),
]
gw, brk = make_gateway(ps)
plan = gw.plan(has_image=True, mode="otomatis", question="cek daun", )
img = b"x" * 2048
stream = gw.stream(plan, [{"role": "user", "content": "cek"}], image_bytes=img)
chunks, exc = run(drain(stream))
check(
    "foto: primary kuota & tanpa vision pengganti -> error, TANPA fallback teks",
    isinstance(exc, ProviderQuotaError) and ps[1].calls == 0,
    f"groq.calls={ps[1].calls}",
)
check("foto: gambar diteruskan ke adapter vision", ps[0].images_seen == [img])

# B8. Error mentah (bukan ProviderError) ternormalisasi, str identik
#     (kedua provider gagal -> tak ada fallback sukses -> error menerus)
ps = [
    FakeProvider("gemini", image=True, behaviors=["raw", "raw"]),
    FakeProvider("groq", behaviors=["raw"]),
]
gw, _ = make_gateway(ps)
plan = gw.plan(has_image=False, mode="analisis", question="x")
stream = gw.stream(plan, MSG)
chunks, exc = run(drain(stream))
check(
    "error mentah -> ProviderError dgn str IDENTIK aslinya",
    exc is not None and str(exc) == "upstream 502 bad gateway",
    str(exc),
)

# B9. Degraded dispatch: primary tanpa key -> kandidat capable pertama
ps = [
    FakeProvider("gemini", image=True),
    FakeProvider("groq", available=False),
]
gw, _ = make_gateway(ps)
plan = gw.plan(has_image=False, mode="super_cepat", question="x")
check(
    "rencana: primary groq (walau tanpa key) — alur meta tak berubah",
    plan.provider == "groq",
    plan.provider,
)
stream = gw.stream(plan, MSG)
chunks, exc = run(drain(stream))
check(
    "degraded: primary tanpa key diam-diam memakai kandidat sehat",
    exc is None
    and stream.used_provider == "gemini"
    and ps[0].calls == 1
    and ps[1].calls == 0,
    f"used={stream.used_provider}, gemini={ps[0].calls}, groq={ps[1].calls}",
)

# B10. Semua provider tanpa key -> error autentikasi asli menerus
AUTH_MSG = "GEMINI_API_KEY belum dikonfigurasi"
ps = [
    FakeProvider("gemini", image=True, available=False, auth_error=AUTH_MSG),
    FakeProvider("groq", available=False, auth_error="GROQ_API_KEY belum dikonfigurasi"),
]
gw, _ = make_gateway(ps)
plan = gw.plan(has_image=False, mode="analisis", question="x")
stream = gw.stream(plan, MSG)
chunks, exc = run(drain(stream))
check(
    "semua tanpa key -> str(error autentikasi) IDENTIK aslinya",
    exc is not None and str(exc) == AUTH_MSG,
    str(exc),
)

# B11. Provider terdaftar kosong -> error jelas (registry misconfig)
gw_e, _ = make_gateway([])
plan = gw_e.plan(has_image=False, mode="super_cepat", question="x")
stream = gw_e.stream(plan, MSG)
chunks, exc = run(drain(stream))
check(
    "registry kosong -> ProviderError 'tidak terdaftar di gateway'",
    isinstance(exc, ProviderError)
    and str(exc) == "Provider 'groq' tidak terdaftar di gateway",
    str(exc),
)

# ============================================================
# C. EKSTENSIBILITAS — provider BARU tanpa menyentuh Chat AI
# ============================================================
print("\nC. Ekstensibilitas registry")
custom = FakeProvider("custom", model="model-masa-depan")
ps = [
    FakeProvider("gemini", image=True, behaviors=["quota"]),
    custom,
    FakeProvider("groq"),
]
gw, brk = make_gateway(ps)
plan = gw.plan(has_image=False, mode="analisis", question="x")
check(
    "provider baru otomatis masuk rantai fallback (urutan pendaftaran)",
    plan.fallback_chain == ["custom", "groq"],
    str(plan.fallback_chain),
)
stream = gw.stream(plan, MSG)
chunks, exc = run(drain(stream))
check(
    "primary kuota -> provider BARU dipakai tanpa ubah chat.py",
    exc is None and stream.used_provider == "custom" and custom.calls == 1,
    f"used={stream.used_provider}",
)

# ============================================================
# D. ADAPTER NYATA + KEAMANAN
# ============================================================
print("\nD. Adapter nyata & keamanan")
g, q = GeminiProvider(), GroqProvider()
check("Gemini capability image=True", g.capabilities.image is True)
check("Groq capability image=False", q.capabilities.image is False)
# Jaga-jaga offline: active_keys dipaksa kosong -> is_available pakai env,
# tanpa menyentuh tabel ai_credentials (jiak pun) di test ini.
from app.services.ai import credentials as _creds_mod  # noqa: E402

_orig_ak = _creds_mod.active_keys
_creds_mod.active_keys = lambda slug: []  # type: ignore[assignment]
try:
    avail_ok = isinstance(g.is_available(), bool) and isinstance(q.is_available(), bool)
finally:
    _creds_mod.active_keys = _orig_ak  # type: ignore[assignment]
check(
    "is_available() mengembalikan bool (tanpa membocorkan nilai key)",
    avail_ok,
)
rg = repr(g)
check(
    "repr adapter TIDAK memuat API key",
    "key" not in rg.lower() and "gemini" in rg,
    rg,
)
try:
    q.stream(MSG, image_bytes=b"x" * 2048)
    check("guard: Groq menolak gambar secara eksplisit", False, "tidak dilempar")
except ProviderError as e:
    check(
        "guard: Groq menolak gambar secara eksplisit",
        "vision" in str(e) or "image" in str(e),
        str(e),
    )

# normalize_error: str SELALU identik (klasifikasi breaker & log sama)
raw_q = Exception("Groq HTTP 429: rate limit reached")
ne = normalize_error(raw_q)
check(
    "normalize_error: kuota -> ProviderQuotaError, str identik",
    isinstance(ne, ProviderQuotaError) and str(ne) == str(raw_q),
    str(ne),
)
raw_e = Exception("boom 500")
ne = normalize_error(raw_e)
check(
    "normalize_error: non-kuota -> ProviderError, str identik",
    type(ne) is ProviderError and str(ne) == str(raw_e),
    str(ne),
)
same = ProviderError("sudah provider error")
check(
    "normalize_error: ProviderError dipertahankan (isinstance)",
    normalize_error(same) is same,
)

# model_for
gw_m, _ = make_gateway(std_providers())
check(
    "model_for: provider terdaftar -> model efektif registry",
    gw_m.model_for("gemini") == "gemini-3.6-flash"
    and gw_m.model_for("groq") == "qwen/qwen3.8-27b",
)
check("model_for: provider tak dikenal -> None", gw_m.model_for("lain") is None)

# ============================================================
# E. TAHAP 3: KLASIFIKASI REQUEST + TAHAP 4: LAPORAN CREDENTIAL
# ============================================================
print("\nE. Klasifikasi request (Tahap 3) & laporan credential (Tahap 4)")

rc = gw_n.classify(has_image=True, mode="Analisis")
check(
    "classify foto: mode ternormalisasi + capability image",
    rc.mode == "analisis" and rc.has_image and rc.requires == ("streaming", "image"),
    str(rc),
)
rc = gw_n.classify(has_image=False, mode=None)
check(
    "classify teks: mode default otomatis + capability streaming",
    rc.mode == "otomatis" and rc.requires == ("streaming",),
    str(rc),
)
plan = gw_n.plan(has_image=False, mode="super_cepat", question="halo")
check(
    "plan membawa hasil klasifikasi (mode + requires + provider)",
    plan.mode == "super_cepat"
    and plan.requires == ("streaming",)
    and plan.provider == "groq",
    f"{plan.mode}/{plan.requires}/{plan.provider}",
)
plan = gw_n.plan(has_image=True, mode="otomatis", question="cek daun")
check(
    "plan foto: requires=(streaming, image) & provider vision",
    plan.requires == ("streaming", "image") and plan.provider == "gemini",
    f"{plan.requires}/{plan.provider}",
)

# Sukses -> adapter primary dilaporkan (isi last_used_at credential)
ps = std_providers()
gw_r, _ = make_gateway(ps)
plan = gw_r.plan(has_image=False, mode="analisis", question="x")
chunks, exc = run(drain(gw_r.stream(plan, MSG)))
check(
    "sukses: adapter primary dilaporkan (True) untuk last_used_at",
    exc is None and ps[0].reports == [(True, None)],
    str(ps[0].reports),
)

# Kuota primary -> (False, error-sendiri); fallback sukses -> (True)
ps = [
    FakeProvider("gemini", image=True, behaviors=["quota"]),
    FakeProvider("groq", behaviors=["ok"]),
]
gw_r, _ = make_gateway(ps)
plan = gw_r.plan(has_image=False, mode="analisis", question="x")
chunks, exc = run(drain(gw_r.stream(plan, MSG)))
check(
    "kuota: primary (False, err-sendiri) + fallback (True)",
    exc is None
    and ps[0].reports
    and ps[0].reports[0][0] is False
    and "429" in (ps[0].reports[0][1] or "")
    and ps[1].reports == [(True, None)],
    f"gemini={ps[0].reports}, groq={ps[1].reports}",
)

# Semua gagal -> tiap adapter yang dicoba dilaporkan False (last_error)
ps = [
    FakeProvider("gemini", image=True, behaviors=["error", "error"]),
    FakeProvider("groq", behaviors=["quota"]),
]
gw_r, _ = make_gateway(ps)
plan = gw_r.plan(has_image=False, mode="analisis", question="x")
chunks, exc = run(drain(gw_r.stream(plan, MSG)))
check(
    "gagal total: tiap adapter dicoba dilaporkan (False, error)",
    exc is not None
    and bool(ps[0].reports)
    and ps[0].reports[0][0] is False
    and bool(ps[1].reports)
    and ps[1].reports[0][0] is False,
    f"gemini={ps[0].reports}, groq={ps[1].reports}",
)

# Adapter nyata: report_status tidak melempar & tanpa network (id kosong = no-op)
try:
    GeminiProvider().report_status(True)
    GroqProvider().report_status(False, "x" * 300)
    check("adapter nyata: report_status no-op tanpa credential (tanpa jaringan)", True)
except Exception as e:  # noqa: BLE001
    check("adapter nyata: report_status no-op tanpa credential (tanpa jaringan)", False, str(e))

# ============================================================
# Ringkasan
# ============================================================
total = len(results)
passed = sum(1 for _, ok, _ in results if ok)
failed = total - passed
print("\n" + "=" * 60)
print(f"HASIL: {passed}/{total} PASS" + (f", {failed} FAIL" if failed else ""))
print("=" * 60)
sys.exit(0 if failed == 0 else 1)

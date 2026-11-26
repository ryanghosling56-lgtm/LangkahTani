"""
LangkahTani Backend - Regresi TAHAP 19 (AI Gateway & Token Optimization).

Menguji perubahan T19 TANPA mengubah behavior Chat AI:

  A. §14 Retry policy      : error permanen (401/404/unsupported/400) TIDAK
                             di-retry lagi; error transien (5xx/timeout)
                             tetap di-retry 1x seperti sebelumnya.
  B. §15 Budget total      : gateway berhenti setelah budget terlampaui
                             (diperiksa SEBELUM kandidat berikutnya) dan
                             TIDAK pernah memutus stream yang mengalir.
  C. §9 System prompt      : Gemini memakai message role='system' sebagai
                             system_instruction (TIDAK lagi jadi giliran
                             'user' + tidak ada duplikasi SYSTEM_PROMPT).
  D. §15 Timeout config    : provider timeout mengikuti settings.
  E. §3 Capability         : model_supports_image benar (model vision
                             tidak tercoret karena supports_text=false) dan
                             OpenRouter memilih model vision saat ada foto.

Semua test OFFLINE: tanpa DB, tanpa jaringan, tanpa kuota provider.
Jalankan: cd backend && python -X utf8 scripts/test_t19_gateway_optimization.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import get_settings  # noqa: E402
from app.services.ai import model_registry as mr  # noqa: E402
from app.services.ai import providers  # noqa: E402
from app.services.ai.gateway import gateway as gwmod  # noqa: E402
from app.services.ai.gateway.base import (  # noqa: E402
    AIProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderQuotaError,
)
from app.services.ai.gateway.gateway import AIGateway, GatewayPlan  # noqa: E402
from app.services.ai.gateway.registry import ProviderRegistry  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


# ============================================================
# Helper: provider palsu yang mencatat jumlah panggilan
# ============================================================
class FakeProvider(AIProvider):
    def __init__(self, slug, *, image=False, errors=None, delay=0.0):
        self.slug = slug
        self.label = slug.title()
        self.capabilities = ProviderCapabilities(streaming=True, image=image)
        self.calls = 0
        # errors: list error yang dilempar berurutan; habis itu streaming "ok"
        self._errors = list(errors or [])
        self._delay = delay

    def is_available(self) -> bool:
        return True

    def resolve_model(self) -> str | None:
        return f"{self.slug}-model"

    async def stream(self, messages, *, image_bytes=None, mime_type="image/jpeg"):
        self.calls += 1
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._errors:
            raise self._errors.pop(0)
        for part in ("satu ", "dua ", "tiga"):
            yield part


class BrokenBreaker:
    """Breaker yang selalu tertutup — isolating perilaku retry/budget."""

    def is_open(self, provider: str) -> bool:
        return False

    def record_quota_failure(self, provider: str, reason: str = "") -> None:
        pass

    def record_success(self, provider: str) -> None:
        pass


def _plan(provider="p", fallback=None):
    return GatewayPlan(
        provider=provider,
        reason="test",
        fallback_chain=list(fallback or []),
    )


def _drain(agen):
    async def _run():
        out = []
        async for chunk in agen:
            out.append(chunk)
        return out
    return asyncio.run(_run())


def _error_of(fn):
    """Jalankan sinkronisasi, kembalikan exception atau None."""
    try:
        return None, fn()
    except Exception as e:  # noqa: BLE001
        return e, None


# ============================================================
# A. §14 Retry policy
# ============================================================
print("\n[A] §14 Retry policy — error permanen tidak di-retry")

# A1. error transien (503) -> primary tetap di-retry (perilaku lama)
p = FakeProvider("p", errors=[ProviderError("upstream 503 high demand")])
g = AIGateway(registry=ProviderRegistry([p]), breaker=BrokenBreaker(), retry_delay=0)
_drain(g.stream(_plan(), [{"role": "user", "content": "hi"}]))
check("transien 503 -> retry primary sekali (2x)", p.calls == 2, f"calls={p.calls}")

# A2. error permanen (401) -> TIDAK di-retry, langsung ke fallback
p1 = FakeProvider("a", errors=[ProviderError("GROQ_API_KEY tidak valid (401)")])
p2 = FakeProvider("b")
g = AIGateway(registry=ProviderRegistry([p1, p2]), breaker=BrokenBreaker(), retry_delay=0)
out = _drain(g.stream(_plan("a", ["b"]), [{"role": "user", "content": "hi"}]))
check("401 -> primary TIDAK di-retry (1x)", p1.calls == 1, f"calls={p1.calls}")
check("401 -> langsung fallback ke provider lain", p2.calls == 1 and "".join(out) == "satu dua tiga", f"calls={p2.calls}")

# A3. model/endpoint tidak ditemukan (404) -> tidak di-retry
p1 = FakeProvider("a", errors=[ProviderError("Gemini HTTP 404: model not found")])
p2 = FakeProvider("b")
g = AIGateway(registry=ProviderRegistry([p1, p2]), breaker=BrokenBreaker(), retry_delay=0)
_drain(g.stream(_plan("a", ["b"]), [{"role": "user", "content": "hi"}]))
check("404 model not found -> tidak di-retry", p1.calls == 1, f"calls={p1.calls}")

# A4. request tidak valid (400) -> tidak di-retry
p1 = FakeProvider("a", errors=[ProviderError("Groq HTTP 400: invalid request")])
p2 = FakeProvider("b")
g = AIGateway(registry=ProviderRegistry([p1, p2]), breaker=BrokenBreaker(), retry_delay=0)
_drain(g.stream(_plan("a", ["b"]), [{"role": "user", "content": "hi"}]))
check("400 invalid request -> tidak di-retry", p1.calls == 1, f"calls={p1.calls}")

# A5. capability guard (text-only) -> tidak di-retry
p1 = FakeProvider("a", errors=[ProviderError("Groq tidak mendukung vision/image")])
p2 = FakeProvider("b")
g = AIGateway(registry=ProviderRegistry([p1, p2]), breaker=BrokenBreaker(), retry_delay=0)
_drain(g.stream(_plan("a", ["b"]), [{"role": "user", "content": "hi"}]))
check("text-only guard -> tidak di-retry", p1.calls == 1, f"calls={p1.calls}")

# A6. kuota -> TIDAK di-retry (perilaku lama dipertahankan)
p1 = FakeProvider("a", errors=[ProviderQuotaError("groq HTTP 429: quota exhausted")])
p2 = FakeProvider("b")
tripped: list[str] = []
g = AIGateway(registry=ProviderRegistry([p1, p2]), breaker=BrokenBreaker(), retry_delay=0)
stream = g.stream(_plan("a", ["b"]), [{"role": "user", "content": "hi"}])
_drain(stream)
check("429 kuota -> tidak di-retry (1x)", p1.calls == 1, f"calls={p1.calls}")
check("429 kuota -> breaker tetap di-trip", "a" in stream.tripped, str(stream.tripped))

# ============================================================
# B. §15 Budget total gateway
# ============================================================
print("\n[B] §15 Budget total — hentikan rantai kandidat yang melewati budget")

orig_budget = get_settings().AI_GATEWAY_MAX_SECONDS

# B1. budget habis sebelum kandidat berikutnya -> berhenti (tidak mencoba sisanya)
# (2 error transien supaya retry primary ke-2 juga gagal — kalau hanya 1,
#  percobaan kedua BERHASIL dan fallback memang tidak perlu dijalankan)
try:
    get_settings().AI_GATEWAY_MAX_SECONDS = 0.05
    slow = FakeProvider("slow", errors=[ProviderError("upstream 500"), ProviderError("upstream 500")], delay=0.12)
    backup = FakeProvider("backup")
    g = AIGateway(registry=ProviderRegistry([slow, backup]), breaker=BrokenBreaker(), retry_delay=0)
    err, _ = _error_of(lambda: _drain(g.stream(_plan("slow", ["backup"]),
                                                [{"role": "user", "content": "hi"}])))
    check("budget habis -> error dikembalikan", err is not None, type(err).__name__ if err else "tanpa error")
    check("budget habis -> error dari provider SEBELUM budget (bukan pesan baru)",
          err is not None and "upstream 500" in str(err), str(err)[:60] if err else "")
    check("budget habis -> kandidat berikutnya TIDAK dicoba", backup.calls == 0, f"backup={backup.calls}")
finally:
    get_settings().AI_GATEWAY_MAX_SECONDS = orig_budget

# B2. budget legas -> perilaku normal (fallback tetap jalan)
try:
    get_settings().AI_GATEWAY_MAX_SECONDS = 60.0
    p1 = FakeProvider("a", errors=[ProviderError("upstream 503"), ProviderError("upstream 503")])
    p2 = FakeProvider("b")
    g = AIGateway(registry=ProviderRegistry([p1, p2]), breaker=BrokenBreaker(), retry_delay=0)
    out = _drain(g.stream(_plan("a", ["b"]), [{"role": "user", "content": "hi"}]))
    check("budget legas -> fallback normal", p2.calls == 1 and "".join(out) == "satu dua tiga", f"b={p2.calls}")
finally:
    get_settings().AI_GATEWAY_MAX_SECONDS = orig_budget

# B3. budget TIDAK memutus stream panjang, dan TIDAK memblokir kandidat pertama
try:
    get_settings().AI_GATEWAY_MAX_SECONDS = 0.0  # sudah habis sejak awal

    class SlowStreamer(FakeProvider):
        async def stream(self, messages, *, image_bytes=None, mime_type="image/jpeg"):
            self.calls += 1
            for i in range(6):
                await asyncio.sleep(0.03)
                yield f"potong{i} "

    p = SlowStreamer("slow")
    g = AIGateway(registry=ProviderRegistry([p]), breaker=BrokenBreaker(), retry_delay=0)
    out = _drain(g.stream(_plan("slow"), [{"role": "user", "content": "hi"}]))
    check("budget 0 -> stream berjalan TIDAK dipotong & kandidat pertama jalan",
          len(out) == 6 and p.calls == 1, f"chunks={len(out)} calls={p.calls}")
finally:
    get_settings().AI_GATEWAY_MAX_SECONDS = orig_budget

# B4. kandidat pertama selalu dicoba walau budget sudah habis sebelum mulai
try:
    get_settings().AI_GATEWAY_MAX_SECONDS = -1.0  # konfigurasi salah total

    p = FakeProvider("a")
    g = AIGateway(registry=ProviderRegistry([p]), breaker=BrokenBreaker(), retry_delay=0)
    out = _drain(g.stream(_plan("a"), [{"role": "user", "content": "hi"}]))
    check("budget negatif -> tetap mencoba 1 provider (tidak gagal total)",
          p.calls == 1 and "".join(out) == "satu dua tiga", f"calls={p.calls}")
finally:
    get_settings().AI_GATEWAY_MAX_SECONDS = orig_budget

# ============================================================
# C. §9 System prompt -> system_instruction Gemini (tanpa duplikasi)
# ============================================================
print("\n[C] §9 System prompt — system message jadi system_instruction")

import google.generativeai as genai  # noqa: E402

captured: dict = {}


class _FakeModel:
    def __init__(self, model_name=None, system_instruction=None, **_kw):
        captured.clear()
        captured["model"] = model_name
        captured["system_instruction"] = system_instruction

    async def generate_content_async(self, contents, **_kw):
        # Catat payload yang AKAN dikirim ke provider lalu berhenti (error
        # dinormalisasi gateway seperti error provider biasa).
        captured["contents"] = contents
        raise RuntimeError("stop-after-capture")


_real_model = genai.GenerativeModel
_real_list = genai.list_models
_real_cfg = genai.configure


try:
    genai.GenerativeModel = _FakeModel
    genai.list_models = lambda: []
    genai.configure = lambda **_k: None

    async def _capture(messages):
        try:
            async for _ in providers.gemini_chat_stream(
                messages, api_keys=["fake-key"], preferred_model="gemini-x"
            ):
                pass
        except Exception:  # noqa: BLE001 — tujuannya menangkap payload
            pass

    # C1. ada message role='system' -> jadi system_instruction, TIDAK di contents
    asyncio.run(_capture([
        {"role": "system", "content": "PROMPT ADMIN + KONTEKS"},
        {"role": "user", "content": "halo"},
    ]))
    sysi = captured.get("system_instruction") or ""
    roles = [c["role"] for c in (captured.get("contents") or [])]
    check("system message -> system_instruction", sysi == "PROMPT ADMIN + KONTEKS", sysi[:40])
    check("system message TIDAK jadi giliran user", roles == ["user"], str(roles))
    check("SYSTEM_PROMPT hardcoded tidak menimpa", providers.SYSTEM_PROMPT not in str(sysi), "")

    # C2. tanpa message system -> tetap pakai SYSTEM_PROMPT ( Judul percakapan, uji admin)
    asyncio.run(_capture([{"role": "user", "content": "hai"}]))
    check("tanpa system message -> fallback SYSTEM_PROMPT",
          (captured.get("system_instruction") or "") == providers.SYSTEM_PROMPT,
          str(captured.get("system_instruction"))[:40])

    # C3. system message kosong -> fallback SYSTEM_PROMPT, bukan string kosong
    asyncio.run(_capture([
        {"role": "system", "content": "   "},
        {"role": "user", "content": "hai"},
    ]))
    check("system message kosong -> fallback SYSTEM_PROMPT",
          (captured.get("system_instruction") or "") == providers.SYSTEM_PROMPT, "")
finally:
    genai.GenerativeModel = _real_model
    genai.list_models = _real_list
    genai.configure = _real_cfg

# ============================================================
# D. §15 Timeout provider mengikuti settings
# ============================================================
print("\n[D] §15 Timeout provider — mengikuti settings")
check("PROVIDER_CALL_TIMEOUT == settings.AI_PROVIDER_TIMEOUT",
      providers.PROVIDER_CALL_TIMEOUT == get_settings().AI_PROVIDER_TIMEOUT,
      f"{providers.PROVIDER_CALL_TIMEOUT} vs {get_settings().AI_PROVIDER_TIMEOUT}")
check("default timeout tetap 30s (perilaku lama)",
      get_settings().AI_PROVIDER_TIMEOUT == 30.0, str(get_settings().AI_PROVIDER_TIMEOUT))
check("budget default >= 60s (tidak mengganggu request normal)",
      get_settings().AI_GATEWAY_MAX_SECONDS >= 60.0, str(get_settings().AI_GATEWAY_MAX_SECONDS))

# ============================================================
# E. §3 Capability model
# ============================================================
print("\n[E] §3 Capability — model vision tidak tercoret & OpenRouter pilih model vision")

PROV = [
    {"id": "pg", "slug": "gemini", "is_active": True, "priority": 10},
    {"id": "po", "slug": "openrouter", "is_active": True, "priority": 30},
]
MODELS = [
    # Gemini: model vision utama supports_text=false (kasus nyata di DB)
    {"id": "m1", "provider_id": "pg", "name": "gemini-3.6-flash", "is_active": True,
     "priority": 10, "supports_text": False, "supports_image": True},
    {"id": "m2", "provider_id": "pg", "name": "gemini-2.5-flash-lite", "is_active": True,
     "priority": 100, "supports_text": True, "supports_image": False},
    # OpenRouter: model teks (prio lebih kecil) TANPA image, model vision (prio 100)
    {"id": "m3", "provider_id": "po", "name": "vendor/text-only", "is_active": True,
     "priority": 10, "supports_text": True, "supports_image": False},
    {"id": "m4", "provider_id": "po", "name": "vendor/vision", "is_active": True,
     "priority": 100, "supports_text": True, "supports_image": True},
    # Nonaktif: tidak boleh terpilih meski priority paling kecil
    {"id": "m5", "provider_id": "po", "name": "vendor/off", "is_active": False,
     "priority": 1, "supports_text": True, "supports_image": True},
]


def _mock_reg():
    by: dict = {}
    for m in MODELS:
        by.setdefault(m["provider_id"], []).append(m)
    return {
        "providers": [dict(p, models=by.get(p["id"], [])) for p in PROV],
        "models": MODELS,
    }


orig_lr = mr._load_registry
try:
    mr._load_registry = _mock_reg
    check("gemini supports_image True walau model utama text=false",
          mr.model_supports_image("gemini") is True, str(mr.model_supports_image("gemini")))
    check("provider tanpa model image -> False",
          mr.model_supports_image("groq") is False, "")
    check("model teks default OpenRouter (priority terkecil)",
          mr.get_openrouter_model_effective() == "vendor/text-only",
          str(mr.get_openrouter_model_effective()))
    check("require_image -> model vision-capable",
          mr.get_openrouter_model_effective(require_image=True) == "vendor/vision",
          str(mr.get_openrouter_model_effective(require_image=True)))
    check("model nonaktif tetap tidak terpilih",
          "vendor/off" not in str(mr.get_openrouter_model_effective(require_image=True)), "")

    # E2. adapter OpenRouter: request foto memakai model vision
    from app.services.ai.gateway.adapters import OpenRouterProvider

    orp = OpenRouterProvider()
    check("adapter resolve_model(require_image=True) -> vision",
          orp.resolve_model(require_image=True) == "vendor/vision",
          str(orp.resolve_model(require_image=True)))
    check("adapter resolve_model() default -> teks",
          orp.resolve_model() == "vendor/text-only", str(orp.resolve_model()))
finally:
    mr._load_registry = orig_lr

# ============================================================
# Ringkasan
# ============================================================
print("\n" + "=" * 66)
total = len(results)
passed = sum(1 for _, ok, _ in results if ok)
for name, ok, detail in results:
    if not ok:
        print(f"  FAIL  {name}  [{detail}]")
print(f"HASIL: {passed}/{total} PASS")
print("=" * 66)
sys.exit(0 if passed == total else 1)

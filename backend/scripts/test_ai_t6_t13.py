"""Unit test TAHAP 6-16 (Chat AI) — OFFLINE: tanpa DB, tanpa jaringan, tanpa kuota.

Jalankan: cd backend && python -X utf8 scripts/test_ai_t6_t13.py

Cakupan:
  T6  Smart Router / Credential selection
      - gemini_chat_stream memakai SATU key terpilih (TANPA blind rotation)
      - active_keys melewati credential cooldown (rate-limit / error state)
      - classify_failure mengklasifikasi kuota vs auth vs error biasa
      - plan() men-filter kandidat yang tidak mendukung streaming
  T11 Standardisasi response
      - AIResponse.done_event: field UI lengkap, TANPA key/credential/secret
      - finish_reason ada di _last_usage (providers)
  T12 Error handling terpusat
      - credential gagal kuota/auth -> cooldown -> request berikut skip
      - sukses -> cooldown dicabut; error biasa TIDAK meng-cooldown
  T13 Usage monitoring
      - _log_usage menerima duration_ms + error_code
      - fallback insert TANPA kolom baru bila migrasi 041 belum jalan
      - _error_code mengklasifikasi error provider
  T14 Environment
      - referensi-check: semua variabel .env.example masih dipakai kode
  Keamanan
      - tidak ada API key / credential id / secret di AIResponse/done event
"""
import os
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


# ============================================================
# T6a. providers.py — SATU key per request (tanpa blind rotation)
# ============================================================
print("T6. Credential selection & Smart Router")
prov_src = Path("app/services/ai/providers.py").read_text(encoding="utf-8")
check(
    "T6: gemini_chat_stream pakai SATU key (api_keys[:1]) — tanpa loop rotasi",
    "for api_key in api_keys[:1]:" in prov_src and "for api_key in api_keys:" not in prov_src,
)
check(
    "T6: groq_chat_stream tetap satu key (api_keys[0])",
    "api_key = api_keys[0] if api_keys else None" in prov_src,
)

from app.services.ai import credentials as cred  # noqa: E402

# --- classify_failure (klasifikasi state error/rate-limit) ---
check("classify: 429/rate limit -> quota",
      cred.classify_failure("Groq HTTP 429: rate limit") == "quota")
check("classify: resource_exhausted -> quota",
      cred.classify_failure("429 RESOURCE_EXHAUSTED: quota exceeded") == "quota")
check("classify: API key not valid -> auth",
      cred.classify_failure("400 API key not valid. Please pass a valid API key.") == "auth")
check("classify: unauthenticated -> auth",
      cred.classify_failure("401 unauthenticated") == "auth")
check("classify: error biasa -> None (TIDAK cooldown)",
      cred.classify_failure("503 high demand") is None
      and cred.classify_failure("connection reset") is None
      and cred.classify_failure(None) is None)

# --- active_keys melewati credential cooldown ---
PROV_ID = "00000000-0000-0000-0000-000000000001"
KEY = "AIzaSyDummyTestKeyabcd"


def with_load(data, fn, *args, **kwargs):
    orig = cred._load
    cred._load = lambda: data  # type: ignore[assignment]
    try:
        return fn(*args, **kwargs)
    finally:
        cred._load = orig  # type: ignore[assignment]


row_1 = {"id": "id-cred-1", "provider_id": PROV_ID, "name": "utama",
         "is_active": True, "priority": 10, "created_at": "2026-01-01",
         "api_key_encrypted": cred.encrypt_key(KEY)}
row_2 = {"id": "id-cred-2", "provider_id": PROV_ID, "name": "cadangan",
         "is_active": True, "priority": 50, "created_at": "2026-01-02",
         "api_key_encrypted": cred.encrypt_key(KEY + "2")}
DATA = {"providers": [{"id": PROV_ID, "slug": "gemini"}],
        "credentials": [row_2, row_1]}

cred._cooldown.clear()
keys = with_load(DATA, cred.active_keys, "gemini")
check("tanpa cooldown: urut priority utuh ([10, 50])",
      [i for i, _ in keys] == ["id-cred-1", "id-cred-2"])

cred._cooldown["id-cred-1"] = ("quota", time.monotonic() + 120)
keys = with_load(DATA, cred.active_keys, "gemini")
check("cooldown kuota: credential utama DILEWATI -> pilih cadangan",
      [i for i, _ in keys] == ["id-cred-2"] and [k for _, k in keys] == [KEY + "2"],
      str([i for i, _ in keys]))

# semua credential cooldown -> [] (gateway dispatch ke provider lain)
cred._cooldown["id-cred-2"] = ("auth", time.monotonic() + 600)
keys = with_load(DATA, cred.active_keys, "gemini")
check("semua credential cooldown -> [] (tanpa exception)", keys == [])

# TTL expired -> otomatis pulih
cred._cooldown["id-cred-1"] = ("quota", time.monotonic() - 1)
cred._cooldown["id-cred-2"] = ("auth", time.monotonic() - 1)
keys = with_load(DATA, cred.active_keys, "gemini")
check("cooldown expired -> credential dipakai lagi (self-healing)",
      [i for i, _ in keys] == ["id-cred-1", "id-cred-2"])
cred._cooldown.clear()

# state cooldown TIDAK PERNAH memuat plaintext key
cred._cooldown["id-cred-1"] = ("quota", time.monotonic() + 120)
check("state cooldown tidak memuat API key", KEY not in str(cred._cooldown))
cred._cooldown.clear()

# --- T12: report() menetapkan / mencabut cooldown ---
cap: list[dict] = []
_orig_um = cred._update_many
cred._update_many = lambda patches: cap.extend(patches)  # type: ignore[assignment]
try:
    cred.report(["c-quota"], False, "HTTP 429 rate limit exceeded", _sync=True)
    q_kind = cred._cooldown.get("c-quota", ("", 0.0))[0]
    q_left = cred._cooldown.get("c-quota", ("", 0.0))[1] - time.monotonic()
    cred.report(["c-auth"], False, "API key not valid", _sync=True)
    a_kind = cred._cooldown.get("c-auth", ("", 0.0))[0]
    a_left = cred._cooldown.get("c-auth", ("", 0.0))[1] - time.monotonic()
    cred.report(["c-other"], False, "503 upstream down", _sync=True)
    other_cool = "c-other" in cred._cooldown
    cred.report(["c-quota"], True, None, _sync=True)  # sukses -> cooldown cabut
    quota_cleared = "c-quota" not in cred._cooldown
finally:
    cred._update_many = _orig_um  # type: ignore[assignment]

check("report gagal kuota -> cooldown ~120s (rate-limit state)",
      q_kind == "quota" and 110 < q_left <= 120,
      f"{q_kind}/{q_left:.1f}s")
check("report gagal auth -> cooldown ~600s (error state)",
      a_kind == "auth" and 590 < a_left <= 600,
      f"{a_kind}/{a_left:.1f}s")
check("report error biasa TIDAK meng-cooldown credential", other_cool is False)
check("report SUKSES mencabut cooldown credential", quota_cleared)
cred._cooldown.clear()

# --- T6: plan() filter capability streaming ---
from app.services.ai.gateway import AIGateway, ProviderRegistry  # noqa: E402
from app.services.ai.gateway.base import AIProvider  # noqa: E402
from app.services.ai.gateway import ProviderCapabilities  # noqa: E402


class P(AIProvider):
    def __init__(self, slug: str, streaming: bool = True) -> None:
        self.slug = slug
        self.label = slug
        self.capabilities = ProviderCapabilities(streaming=streaming, image=True)

    def is_available(self) -> bool:
        return True

    def resolve_model(self):
        return "m"

    async def stream(self, messages, *, image_bytes=None, mime_type="image/jpeg"):
        yield "ok"


class Brk:
    def is_open(self, s):
        return False

    def record_quota_failure(self, *a, **k):
        pass

    def record_success(self, *a, **k):
        pass


gw_nostream = AIGateway(
    registry=ProviderRegistry([P("nost", streaming=False), P("groq")]),
    breaker=Brk(), vision_available=lambda: True, retry_delay=0.0,
)
plan = gw_nostream.plan(has_image=False, mode="analisis", question="x")
check("plan: kandidat TANPA streaming dibuang dari fallback chain",
      plan.fallback_chain == ["groq"], str(plan.fallback_chain))

gw_ok = AIGateway(
    registry=ProviderRegistry([P("streamy", streaming=True), P("groq")]),
    breaker=Brk(), vision_available=lambda: True, retry_delay=0.0,
)
plan = gw_ok.plan(has_image=False, mode="analisis", question="x")
check("plan: provider streaming tetap masuk chain (perilaku lama utuh)",
      plan.fallback_chain == ["streamy", "groq"], str(plan.fallback_chain))


# ============================================================
# T11. AIResponse — standardisasi response gateway
# ============================================================
print("\nT11. Standardisasi AIResponse")
from app.services.ai.gateway import AIResponse  # noqa: E402

resp = AIResponse(
    content="jawaban",
    provider="gemini",
    model="gemini-1.5-flash",
    request_type="chat",
    finish_reason="stop",
    usage={"input_tokens": 120, "output_tokens": 340},
    metadata={"reason": "mode_analisis"},
)
ev = resp.done_event("conv-1")
check("done_event: field UI lengkap (provider/model/finish/usage)",
      ev["type"] == "done" and ev["provider"] == "gemini"
      and ev["conversation_id"] == "conv-1"
      and ev["model"] == "gemini-1.5-flash"
      and ev["finish_reason"] == "stop"
      and ev["usage"] == {"input_tokens": 120, "output_tokens": 340},
      str(ev))
check("done_event: TANPA API key / credential id / secret",
      not any(k in ev for k in ("api_key", "key", "credential_id", "secret")),
      str(list(ev)))

resp2 = AIResponse(content="x", provider="groq",
                   usage={"input_tokens": None, "output_tokens": 42})
ev2 = resp2.done_event("c2")
check("done_event: field None di-skip (model/finish absen, usage parsial)",
      "model" not in ev2 and "finish_reason" not in ev2
      and ev2["usage"] == {"output_tokens": 42},
      str(ev2))

check("AIResponse punya 7 field sesuai spesifikasi T11",
      [f for f in resp.__dataclass_fields__]
      == ["content", "provider", "model", "request_type",
          "finish_reason", "usage", "metadata"])

from app.services.ai import providers as prov_mod  # noqa: E402

check("_last_usage memuat finish_reason (T11)", "finish_reason" in prov_mod.get_last_usage())


# ============================================================
# T13. Usage monitoring — duration_ms + error_code
# ============================================================
print("\nT13. Usage monitoring (duration_ms & error_code)")
from app.routers import chat as chat_router  # noqa: E402

check("T13: _error_code klasifikasi rate_limit",
      chat_router._error_code(Exception("Groq HTTP 429: rate limit")) == "rate_limit")
check("T13: _error_code klasifikasi invalid_credential",
      chat_router._error_code(Exception("API key not valid")) == "invalid_credential")
check("T13: _error_code klasifikasi timeout",
      chat_router._error_code(Exception("provider timeout after 60s")) == "timeout")
check("T13: _error_code klasifikasi empty_response",
      chat_router._error_code(RuntimeError("empty response")) == "empty_response")
check("T13: _error_code default provider_error",
      chat_router._error_code(Exception("boom")) == "provider_error")


class _FakeTable:
    def __init__(self, sink: list, allow_new_cols: bool) -> None:
        self._sink = sink
        self._allow = allow_new_cols

    def insert(self, payload: dict):
        if not self._allow and ("duration_ms" in payload or "error_code" in payload):
            raise RuntimeError("PGRST204 column duration_ms not found")  # 041 belum jalan
        self._sink.append(dict(payload))
        return self

    def execute(self):
        return SimpleNamespace(data=[{}])


class _FakeSB:
    def __init__(self, sink: list, allow_new_cols: bool) -> None:
        self._sink = sink
        self._allow = allow_new_cols

    def table(self, name: str):
        return _FakeTable(self._sink, self._allow)


# Kasus 1: migrasi 041 SUDAH jalan -> kolom baru ikut tercatat
sink: list = []
_orig_sb = chat_router.get_supabase
chat_router.get_supabase = lambda: _FakeSB(sink, True)  # type: ignore[assignment]
try:
    chat_router._log_usage("u1", "c1", "gemini", "gem-1.5", "chat", "error",
                           input_tokens=10, output_tokens=20,
                           duration_ms=1234, error_code="rate_limit")
finally:
    chat_router.get_supabase = _orig_sb  # type: ignore[assignment]
check("log usage: duration_ms & error_code tersimpan (041 aktif)",
      sink and sink[0].get("duration_ms") == 1234
      and sink[0].get("error_code") == "rate_limit",
      str(sink[:1]))

# Kasus 2: migrasi 041 BELUM jalan -> fallback insert TANPA kolom baru
sink2: list = []
chat_router.get_supabase = lambda: _FakeSB(sink2, False)  # type: ignore[assignment]
try:
    chat_router._log_usage("u1", "c1", "gemini", "gem-1.5", "chat", "success",
                           duration_ms=999, error_code=None)
finally:
    chat_router.get_supabase = _orig_sb  # type: ignore[assignment]
check("log usage: fallback tanpa kolom 041 tetap mencatat (backward compatible)",
      sink2 and "duration_ms" not in sink2[0] and "error_code" not in sink2[0]
      and sink2[0].get("status") == "success",
      str(sink2[:1]))

# Kasus 3: tanpa duration/error_code -> satu insert normal
sink3: list = []
chat_router.get_supabase = lambda: _FakeSB(sink3, True)  # type: ignore[assignment]
try:
    chat_router._log_usage(None, None, None, None, "chat", "rate_limited",
                           error_code="rate_limited")
finally:
    chat_router.get_supabase = _orig_sb  # type: ignore[assignment]
check("log usage: error_code tercatat, duration_ms None TIDAK dikirim",
      bool(sink3) and sink3[0]["error_code"] == "rate_limited"
      and "duration_ms" not in sink3[0],
      str(sink3[:1]))


# ============================================================
# T14. Environment — referensi-check .env.example
# ============================================================
print("\nT14. Environment reference check")
env_path = Path(".env.example")
env_vars = [
    m.group(1)
    for line in env_path.read_text(encoding="utf-8").splitlines()
    if (m := re.match(r"^([A-Z][A-Z0-9_]+)=", line))
]
blob = "\n".join(
    p.read_text(encoding="utf-8", errors="ignore")
    for p in Path("app").rglob("*.py")
    if "__pycache__" not in str(p)
)
missing = [v for v in env_vars if v not in blob]
check(f"T14: semua {len(env_vars)} variabel .env.example masih direferensikan kode",
      not missing, f"hilang: {missing}" if missing else "")
check("T14: GEMINI_API_KEY_2/3 TIDAK dihapus (masih dipakai providers/health)",
      "GEMINI_API_KEY_2" in blob and "GEMINI_API_KEY_3" in blob)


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

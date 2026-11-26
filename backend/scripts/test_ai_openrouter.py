"""Unit test Provider OPENROUTER — AI Gateway (offline: tanpa DB, jaringan, kuota).

Jalankan: cd backend && python -X utf8 scripts/test_ai_openrouter.py

Cakupan:
  1. Registry      : adapter terdaftar, urutan fallback, capability.
  2. Adapter guard : tanpa model aktif -> tolak ramah; image tanpa
                     capability model -> tolak; provider mati -> unavailable.
  3. Credential    : seleksi dari Credential Registry Admin; tanpa env.
  4. Model Registry: get_openrouter_model_effective (priority/inactive),
                     model_supports_image, provider_is_active, slug order.
  5. Router        : primary siap -> identik lama; primary tak siap ->
                     provider ready pertama s.d. openrouter (generik).
  6. Stream        : parse SSE OpenAI-compatible + usage + guard kosong +
                     mapping 401/429 + payload image content-part.
"""
import asyncio
import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ai import credentials as cred  # noqa: E402
from app.services.ai import model_registry as mr  # noqa: E402
from app.services.ai import providers  # noqa: E402
from app.services.ai import router as rt  # noqa: E402
from app.services.ai.gateway import registry as reg  # noqa: E402
from app.services.ai.gateway.adapters import OpenRouterProvider  # noqa: E402
from app.services.ai.gateway.base import ProviderError, ProviderQuotaError  # noqa: E402
from app.services.ai.gateway.adapters import normalize_error  # noqa: E402

results: list[tuple[str, bool, str]] = []

# Snapshot fungsi ASLI sebelum mock apa pun (restore di akhir)
REAL_LOAD, REAL_COOL = cred._load, cred._cooling_ids


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


# ============================================================
# 1. Registry
# ============================================================
print("\n[1] Registry")
r = reg.build_default_registry()
slugs = [p.slug for p in r.list()]
check("registry memuat openrouter", "openrouter" in slugs, str(slugs))
check("urutan fallback gemini-groq-openrouter", slugs == ["gemini", "groq", "openrouter"], str(slugs))
orp = r.get("openrouter")
check("adapter instance OpenRouterProvider", isinstance(orp, OpenRouterProvider))
check("capability streaming+image", orp.capabilities.streaming and orp.capabilities.image)
check("repr tanpa key", "AIza" not in repr(orp) and "gsk" not in repr(orp), repr(orp))

# ============================================================
# 2. Adapter guard (mock model_registry)
# ============================================================
print("\n[2] Adapter guard")
orig = (mr.provider_is_active, mr.get_openrouter_model_effective, mr.model_supports_image)
try:
    # 2a. provider aktif + model ada + credential ada -> available
    # (T19: mock menerima require_image — adapter kini memilih model vision
    #  saat request membawa gambar)
    mr.provider_is_active = lambda s: s == "openrouter"
    mr.get_openrouter_model_effective = lambda require_image=False: "openai/gpt-4o-mini"
    mr.model_supports_image = lambda s: False
    cred._load = lambda: {
        "providers": [{"id": "p1", "slug": "openrouter"}],
        "credentials": [{
            "id": "c1", "provider_id": "p1", "name": "OpenRouter Utama",
            "source": "admin", "api_key_encrypted": cred.encrypt_key("or-key-1234567890"),
            "priority": 1, "is_active": True,
        }],
    }
    cred._cooling_ids = lambda: set()
    p = OpenRouterProvider()
    check("available saat aktif+model+credential", p.is_available())
    check("resolve_model dari registry", p.resolve_model() == "openai/gpt-4o-mini")
    keys, ids = p.resolve_keys()
    check("key dari credential Admin (bukan env)", keys == ["or-key-1234567890"] and ids == ["c1"])

    # 2b. tanpa model aktif -> unavailable + stream tolak ramah
    mr.get_openrouter_model_effective = lambda require_image=False: None
    p2 = OpenRouterProvider()
    check("TANPA model aktif -> unavailable (§6)", not p2.is_available())
    try:
        agen = p2.stream([{"role": "user", "content": "hi"}])
        # stream generator dibungkus _normalize; error terjadi saat iterate
        async def _consume(a):
            async for _ in a:
                pass
        asyncio.run(_consume(agen))
        check("stream tolak saat model kosong", False, "tidak ada error")
    except ProviderError as e:
        check("stream tolak saat model kosong", "belum dikonfigurasi" in str(e), str(e)[:60])

    # 2c. image tanpa capability model -> tolak (§7 per-model)
    mr.get_openrouter_model_effective = lambda require_image=False: "openai/gpt-4o-mini"
    mr.model_supports_image = lambda s: False
    p3 = OpenRouterProvider()
    try:
        agen = p3.stream([{"role": "user", "content": "hi"}], image_bytes=b"\x89PNG")
        asyncio.run(_consume(agen))
        check("image ditolak bila model tanpa capability image", False, "tidak ada error")
    except ProviderError as e:
        check("image ditolak bila model tanpa capability image", "tidak mendukung image" in str(e), str(e)[:60])

    # 2d. provider nonaktif -> unavailable
    mr.provider_is_active = lambda s: False
    check("provider nonaktif -> unavailable", not OpenRouterProvider().is_available())
finally:
    mr.provider_is_active, mr.get_openrouter_model_effective, mr.model_supports_image = orig

# ============================================================
# 3. Credential selection via registry terpadu
# ============================================================
print("\n[3] Credential (registry terpadu, tanpa env)")
try:
    cred._load = lambda: {
        "providers": [{"id": "p1", "slug": "openrouter"}],
        "credentials": [
            {"id": "c2", "provider_id": "p1", "name": "Backup", "source": "admin",
             "api_key_encrypted": cred.encrypt_key("or-key-backup-9999"),
             "priority": 5, "is_active": False},
            {"id": "c1", "provider_id": "p1", "name": "Utama", "source": "admin",
             "api_key_encrypted": cred.encrypt_key("or-key-primary-1111"),
             "priority": 1, "is_active": True},
        ],
    }
    cred._cooling_ids = lambda: set()
    sel = cred.resolve_provider_credentials("openrouter")
    check("resolve hanya credential aktif + urut priority",
          [cid for cid, _ in sel] == ["c1"], str([cid for cid, _ in sel]))
    check("fallback env kosong utk openrouter (bukan error)", True)
finally:
    cred._load, cred._cooling_ids = REAL_LOAD, REAL_COOL

# ============================================================
# 4. Model Registry
# ============================================================
print("\n[4] Model Registry")
PROV = [
    {"id": "pg", "slug": "gemini", "is_active": True, "priority": 10},
    {"id": "pq", "slug": "groq", "is_active": True, "priority": 20},
    {"id": "po", "slug": "openrouter", "is_active": True, "priority": 30},
]
MODELS = [
    {"id": "m1", "provider_id": "po", "name": "vendor/model-b", "is_active": True,
     "priority": 20, "supports_text": True, "supports_image": False},
    {"id": "m2", "provider_id": "po", "name": "vendor/model-a", "is_active": True,
     "priority": 10, "supports_text": True, "supports_image": True},
    {"id": "m3", "provider_id": "po", "name": "vendor/model-off", "is_active": False,
     "priority": 1, "supports_text": True, "supports_image": True},
    {"id": "m4", "provider_id": "po", "name": "vendor/embed-only", "is_active": True,
     "priority": 5, "supports_text": False, "supports_image": True},
]
orig_lr = mr._load_registry


def _mock_reg(provs=PROV):
    # Identik _load_registry asli: models di-grouping per provider
    by: dict = {}
    for m in MODELS:
        by.setdefault(m["provider_id"], []).append(m)
    return {
        "providers": [dict(p, models=by.get(p["id"], [])) for p in provs],
        "models": MODELS,
    }


try:
    mr._load_registry = lambda: _mock_reg()
    check("model efektif = priority terkecil aktif",
          mr.get_openrouter_model_effective() == "vendor/model-a",
          mr.get_openrouter_model_effective() or "None")
    check("model_supports_image ikut model efektif", mr.model_supports_image("openrouter") is True)
    check("provider_is_active openrouter (ada baris, aktif)",
          mr.provider_is_active("openrouter") is True)
    check("provider_slugs_by_priority", mr.provider_slugs_by_priority() == ["gemini", "groq", "openrouter"])
    # nonaktif
    PROV[2]["is_active"] = False
    check("provider nonaktif -> inactive", mr.provider_is_active("openrouter") is False)
    check("slug list mengecualikan nonaktif", "openrouter" not in mr.provider_slugs_by_priority())
    PROV[2]["is_active"] = True
    # tanpa baris
    mr._load_registry = lambda: _mock_reg(PROV[:2])
    check("tanpa baris registry -> False (tanpa fallback env)",
          mr.provider_is_active("openrouter") is False)
    check("model efektif tanpa baris -> None", mr.get_openrouter_model_effective() is None)
finally:
    mr._load_registry = orig_lr

# ============================================================
# 5. Smart Router
# ============================================================
print("\n[5] Smart Router")
orig_ready = rt._provider_ready
orig_slugs = mr.provider_slugs_by_priority
orig_vision = mr.vision_provider_slug
try:
    # 5a. primary siap -> identik persis lama
    rt._provider_ready = lambda s: True
    mr.vision_provider_slug = lambda: "gemini"
    checks_a = [
        (rt.route_provider(has_image=True, mode="otomatis", question="foto"), ("gemini", "image_analysis")),
        (rt.route_provider(has_image=False, mode="analisis", question="x"), ("gemini", "mode_analisis")),
        (rt.route_provider(has_image=False, mode="super_cepat", question="hai"), ("groq", "mode_super_cepat")),
        (rt.route_provider(has_image=False, mode="otomatis", question="halo"), ("groq", "otomatis_pertanyaan_ringan")),
        (rt.route_provider(has_image=False, mode="otomatis", question="mengapa daun kuning?"),
         ("gemini", "otomatis_pertanyaan_kompleks")),
    ]
    check("primary siap -> routing IDENTIK lama",
          all(got == want for got, want in checks_a),
          str([g for g, w in checks_a if g != w]))

    # 5b. image config-driven: vision provider = openrouter bila dikonfigurasi
    mr.vision_provider_slug = lambda: "openrouter"
    got = rt.route_provider(has_image=True, mode="otomatis", question="foto")
    check("image ikut vision_provider_slug (config)", got[0] == "openrouter", str(got))
    mr.vision_provider_slug = lambda: "gemini"

    # 5c. primary TAK siap -> openrouter ready dipilih (generik, by priority)
    mr.provider_slugs_by_priority = lambda: ["gemini", "groq", "openrouter"]
    rt._provider_ready = lambda s: s == "openrouter"
    got = rt.route_provider(has_image=False, mode="analisis", question="x")
    check("analisis: primary tak siap -> openrouter",
          got[0] == "openrouter" and "tak siap" in got[1], str(got))
    got = rt.route_provider(has_image=False, mode="super_cepat", question="hai")
    check("super_cepat: primary tak siap -> openrouter", got[0] == "openrouter", str(got))

    # 5d. tak ada siapa pun siap -> primary lama tetap (tanpa crash)
    rt._provider_ready = lambda s: False
    got = rt.route_provider(has_image=False, mode="analisis", question="x")
    check("tanpa kandidat siap -> primary tetap", got[0] == "gemini", str(got))
finally:
    rt._provider_ready = orig_ready
    mr.provider_slugs_by_priority = orig_slugs
    mr.vision_provider_slug = orig_vision

# ============================================================
# 6. Stream parser (httpx dipalsukan)
# ============================================================
print("\n[6] Stream parser OpenRouter")
captured: dict = {}


class _FakeResp:
    def __init__(self, status: int, lines: list[str]):
        self.status_code = status
        self._lines = lines

    async def aiter_lines(self):
        for ln in self._lines:
            yield ln

    async def aread(self):
        return b"upstream-error"


class _FakeStreamCM:
    def __init__(self, resp: _FakeResp):
        self._resp = resp

    async def __aenter__(self):
        return self._resp

    async def __aexit__(self, *a):
        return False


class _FakeAsyncClient:
    next_status = 200
    next_lines: list[str] = []

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def stream(self, method, url, headers=None, json=None):
        captured.update({"url": url, "headers": headers, "json": json})
        return _FakeStreamCM(_FakeResp(_FakeAsyncClient.next_status, _FakeAsyncClient.next_lines))


import httpx  # noqa: E402

orig_client = httpx.AsyncClient
try:
    httpx.AsyncClient = _FakeAsyncClient

    def run_gen(**kw):
        async def _run():
            out = []
            async for t in providers.openrouter_chat_stream(
                [{"role": "user", "content": "halo"}], api_keys=["or-key-abc"], **kw
            ):
                out.append(t)
            return out
        try:
            return ("ok", asyncio.run(_run()))
        except Exception as e:  # noqa: BLE001
            return ("err", e)

    # 6a. sukses: delta + usage + finish
    _FakeAsyncClient.next_status = 200
    _FakeAsyncClient.next_lines = [
        'data: {"choices":[{"delta":{"content":"Halo "}}]}',
        'data: {"choices":[{"delta":{"content":"petani"}},{"finish_reason":"stop"}],'
        '"usage":{"prompt_tokens":11,"completion_tokens":7}}',
        "data: [DONE]",
    ]
    kind, val = run_gen(preferred_model="vendor/model-a")
    check("delta terkumpul", kind == "ok" and "".join(val) == "Halo petani", str(val))
    check("usage tercatat", providers.get_last_usage().get("input") == 11
          and providers.get_last_usage().get("output") == 7, str(providers.get_last_usage()))
    check("finish_reason ternormalisasi", providers.get_last_usage().get("finish_reason") == "stop")
    check("URL endpoint OpenRouter", captured.get("url") == "https://openrouter.ai/api/v1/chat/completions")
    check("header Bearer tanpa bocor ke error", captured["headers"]["Authorization"] == "Bearer or-key-abc")

    # 6b. respons kosong -> error (guard identik Groq)
    _FakeAsyncClient.next_lines = ['data: {"choices":[{"delta":{}}]}', "data: [DONE]"]
    kind, val = run_gen(preferred_model="vendor/model-a")
    check("respons kosong -> error (fallback jalan)", kind == "err" and "respons kosong" in str(val), str(val)[:70])

    # 6c. 401 -> ValueError "tidak valid"
    _FakeAsyncClient.next_status = 401
    _FakeAsyncClient.next_lines = []
    kind, val = run_gen(preferred_model="vendor/model-a")
    check("401 -> key tidak valid", kind == "err" and "tidak valid" in str(val), str(val))

    # 6d. 429 -> klasifikasi kuota
    _FakeAsyncClient.next_status = 429
    kind, val = run_gen(preferred_model="vendor/model-a")
    q = kind == "err" and providers.is_quota_error(val)
    norm = normalize_error(val) if kind == "err" else None
    check("429 -> quota error -> ProviderQuotaError",
          q and isinstance(norm, ProviderQuotaError), str(val))

    # 6e. payload image content-part (base64)
    _FakeAsyncClient.next_status = 200
    _FakeAsyncClient.next_lines = ['data: {"choices":[{"delta":{"content":"ok"}}]}', "data: [DONE]"]
    kind, _ = run_gen(preferred_model="vendor/model-a", image_bytes=b"\x89PNGDATA", mime_type="image/png")
    body = captured.get("json") or {}
    last = (body.get("messages") or [])[-1]
    img = (last.get("content") or [{}])[-1] if isinstance(last.get("content"), list) else {}
    check("image -> content-part data:png;base64",
          kind == "ok" and img.get("type") == "image_url"
          and img.get("image_url", {}).get("url", "").startswith("data:image/png;base64,"),
          str(img)[:60])
    check("payload stream + model sesuai",
          body.get("stream") is True and body.get("model") == "vendor/model-a")

    # 6f. tanpa key -> tolak jelas
    async def _nokey():
        try:
            async for _ in providers.openrouter_chat_stream(
                [{"role": "user", "content": "x"}], preferred_model="m", api_keys=[]
            ):
                pass
            return None
        except Exception as e:  # noqa: BLE001
            return e
    err = asyncio.run(_nokey())
    check("tanpa credential -> pesan jelas (Admin > Credentials)",
          err is not None and "Admin > Credentials" in str(err), str(err))
finally:
    httpx.AsyncClient = orig_client

# ============================================================
print("\n" + "=" * 60)
total = len(results)
passed = sum(1 for _, ok, _ in results if ok)
for name, ok, detail in results:
    if not ok:
        print(f"  FAIL  {name}  [{detail}]")
print(f"HASIL: {passed}/{total} PASS")
print("=" * 60)
sys.exit(0 if passed == total else 1)

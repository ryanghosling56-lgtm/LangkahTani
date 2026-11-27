"""
Tests for bounded CSP report ingestion (Finding #2: memory exhaustion/DoS).
Run: cd backend && python scripts/test_csp_report_security.py
"""
import sys
import os
import json
import asyncio

# Allow running from repo root or backend/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import Response

from app.main import app
from app.routers.security import MAX_REPORT_BYTES, csp_report

passed = 0
failed = 0


def check(name: str, condition: bool) -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}")


client = TestClient(app)

print("\n--- Test Suite: CSP Report Bounded Request Body (Finding #2) ---")

# ── Test 1: Normal valid report accepted (status 204) ──
print("\n[1] Body normal valid diterima (204)")
valid_payload = {
    "csp-report": {
        "document-uri": "https://langkahtani.com/dashboard",
        "blocked-uri": "https://evil.com/malicious.js",
        "violated-directive": "script-src 'self'",
        "disposition": "report",
    }
}
resp = client.post(
    "/api/v1/security/csp-report",
    json=valid_payload,
    headers={"content-type": "application/csp-report"},
)
check("valid csp-report returns 204", resp.status_code == 204)

reports_json_payload = [
    {
        "type": "csp-violation",
        "body": {
            "documentURL": "https://langkahtani.com/dashboard",
            "blockedURL": "https://evil.com/tracker.js",
            "effectiveDirective": "script-src",
        },
    }
]
resp2 = client.post(
    "/api/v1/security/csp-report",
    json=reports_json_payload,
    headers={"content-type": "application/reports+json"},
)
check("valid reports+json returns 204", resp2.status_code == 204)


# ── Test 2: Body exactly at size limit (MAX_REPORT_BYTES) ──
print("\n[2] Body tepat pada batas ukuran (MAX_REPORT_BYTES)")
# Construct valid JSON padded exactly to MAX_REPORT_BYTES
base_dict = {"csp-report": {"document-uri": "https://langkahtani.com/", "blocked-uri": "https://test.com/", "padding": ""}}
base_json = json.dumps(base_dict).encode("utf-8")
pad_len = MAX_REPORT_BYTES - len(base_json)
exact_dict = {"csp-report": {"document-uri": "https://langkahtani.com/", "blocked-uri": "https://test.com/", "padding": "x" * pad_len}}
exact_bytes = json.dumps(exact_dict).encode("utf-8")
check(f"payload exactly {MAX_REPORT_BYTES} bytes", len(exact_bytes) == MAX_REPORT_BYTES)

resp_exact = client.post(
    "/api/v1/security/csp-report",
    content=exact_bytes,
    headers={"content-type": "application/csp-report"},
)
check("body exactly at MAX_REPORT_BYTES returns 204", resp_exact.status_code == 204)


# ── Test 3: Body exceeding limit rejected with HTTP 413 (with Content-Length) ──
print("\n[3] Body melebihi batas ditolak HTTP 413 (Content-Length)")
over_bytes = exact_bytes + b"x"
check(f"payload size {len(over_bytes)} > {MAX_REPORT_BYTES}", len(over_bytes) > MAX_REPORT_BYTES)

resp_over = client.post(
    "/api/v1/security/csp-report",
    content=over_bytes,
    headers={"content-type": "application/csp-report"},
)
check("body > MAX_REPORT_BYTES returns 413", resp_over.status_code == 413)


# ── Test 4: Content-Length not available (chunked stream) ──
print("\n[4] Content-Length tidak tersedia (chunked/streaming)")
# Stream chunks under limit
def gen_valid_chunks():
    chunk = b'{"csp-report": {"blocked-uri": "http'
    yield chunk
    yield b's://evil.com/x"}}'

resp_stream_valid = client.post(
    "/api/v1/security/csp-report",
    content=gen_valid_chunks(),
    headers={"content-type": "application/csp-report"},
)
check("chunked valid body without Content-Length returns 204", resp_stream_valid.status_code == 204)

# Stream chunks exceeding limit
def gen_oversized_chunks():
    for _ in range(70):
        yield b"a" * 1024  # 70KB total > 64KB

resp_stream_over = client.post(
    "/api/v1/security/csp-report",
    content=gen_oversized_chunks(),
    headers={"content-type": "application/csp-report"},
)
check("chunked oversized body without Content-Length returns 413", resp_stream_over.status_code == 413)


# ── Test 5: Content-Length invalid or negative ──
print("\n[5] Content-Length tidak valid atau negatif")
resp_invalid_cl = client.post(
    "/api/v1/security/csp-report",
    content=b"{}",
    headers={"content-length": "not-a-number", "content-type": "application/csp-report"},
)
check("non-numeric Content-Length returns 400", resp_invalid_cl.status_code == 400)

resp_neg_cl = client.post(
    "/api/v1/security/csp-report",
    content=b"{}",
    headers={"content-length": "-5", "content-type": "application/csp-report"},
)
check("negative Content-Length returns 413", resp_neg_cl.status_code == 413)


# ── Test 6: Oversized body reading stopped early without consuming entire payload ──
print("\n[6] Oversized body dihentikan tanpa membaca keseluruhan payload (streaming early exit)")
chunks_read = []
async def test_early_exit():
    # Simulate an ASGI receive callable that yields chunks and tracks reads
    chunks_to_send = [b"A" * 32768, b"B" * 32768, b"C" * 32768, b"D" * 32768]  # 4 * 32KB = 128KB
    gen_idx = 0

    async def tracking_receive():
        nonlocal gen_idx
        if gen_idx < len(chunks_to_send):
            c = chunks_to_send[gen_idx]
            gen_idx += 1
            chunks_read.append(len(c))
            return {"type": "http.request", "body": c, "more_body": gen_idx < len(chunks_to_send)}
        return {"type": "http.request", "body": b"", "more_body": False}

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/security/csp-report",
        "headers": [(b"content-type", b"application/csp-report")],
    }
    req = Request(scope, receive=tracking_receive)
    result = await csp_report(req)
    return result

loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)
res = loop.run_until_complete(test_early_exit())
# Let any cleanup tasks finish
loop.run_until_complete(asyncio.sleep(0))
loop.close()

check("early exit returns 413", res.status_code == 413)
# 64KB cap is reached on chunk 3 (32 + 32 + 32 = 96KB > 64KB). Chunk 4 (D) must NEVER be read!
check(f"only read {len(chunks_read)} chunks out of 4 (generator aborted early)", len(chunks_read) == 3)
check("chunk 4 was never consumed", len(chunks_read) < 4)


# ── Test 7: Invalid payload JSON returns 204 (existing behavior preserved) ──
print("\n[7] Payload JSON invalid tetap mengikuti behavior sebelumnya (204)")
resp_bad_json = client.post(
    "/api/v1/security/csp-report",
    content=b"not-valid-json",
    headers={"content-type": "application/csp-report"},
)
check("malformed JSON returns 204 (browser telemetry convention)", resp_bad_json.status_code == 204)

resp_empty = client.post(
    "/api/v1/security/csp-report",
    content=b"",
    headers={"content-type": "application/csp-report"},
)
check("empty body returns 204", resp_empty.status_code == 204)


# ── Test 8: Regression test on existing behavior ──
print("\n[8] Regression test - existing behavior")
# Verify that URL cleaning and field truncation still work correctly
from app.routers.security import _clean_url, _summarize

clean_res = _clean_url("https://example.com/page?token=secret#frag")
check("_clean_url strips query and fragment", clean_res == "https://example.com/page")

summary = _summarize({"csp-report": {"blocked-uri": "https://evil.com/x?leak=1", "violated-directive": "script-src"}})
check("summary extracts correct directive", summary[0]["directive"] == "script-src")
check("summary cleans blocked_uri", summary[0]["blocked_uri"] == "https://evil.com/x")


# ── Summary ──
print(f"\n{'='*50}")
print(f"  {passed} passed / {failed} failed")
if failed:
    sys.exit(1)
print("  All CSP report security tests passed.")

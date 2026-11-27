"""
LangkahTani Backend - Security Router (observability, T25 lanjutan)

POST /api/v1/security/csp-report
    Menerima laporan pelanggaran Content-Security-Policy dari browser.
    Header CSP Report-Only dikirim oleh frontend (routeRules '/**') dengan
    directive `report-uri` menunjuk ke endpoint ini.

    Dua format yang didukung:
      - `application/csp-report`  -> {"csp-report": {"blocked-uri": ..., ...}}
        (directive report-uri klasik — POST no-cors dari halaman manapun)
      - `application/reports+json` -> [ {"type": "csp-violation", ...} ]
        (Reporting API modern)

    TANPA auth (browser mengirim tanpa kredensial) dan TANPA penyimpanan —
    hanya ringkasan ter-truncate ke log terstruktur + metrik in-memory.
    Body dibatasi 64KB agar endpoint tidak bisa dipakai banjir log.
    Respons 204 tanpa isi (browser tidak peduli balasannya).

Keamanan:
    - Field dari laporan BISA dimanipulasi pengirim (tidak ada autentikasi),
      jadi hanya dipakai sebagai telemetri — jangan pernah dijadikan keputusan.
    - Semuai nilai di-truncate (maks 200 char) & query string URL dibuang
      agar tidak ada pemuaian log / kebocoran token via query.
"""

import json
import logging
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Request, Response

from ..services import observability as obs

router = APIRouter(prefix="/api/v1/security", tags=["security"])

MAX_REPORT_BYTES = 64 * 1024  # laporan CSP normal < 1KB; 64KB sudah longgar
_FIELD_MAX = 200


def _clean_url(value: str | None) -> str | None:
    """Truncate URL laporan & buang query/fragment (bisa memuat token)."""
    if not value:
        return None
    v = str(value)[:_FIELD_MAX]
    try:
        parts = urlsplit(v)
        if parts.scheme in ("http", "https"):
            return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))[:_FIELD_MAX]
    except ValueError:
        pass
    return v


def _summarize(payload) -> list[dict]:
    """Ekstrak field inti dari kedua format laporan (tanpa salin mentah)."""
    reports: list[dict] = []
    if isinstance(payload, dict) and "csp-report" in payload:
        payload = [payload]
    if isinstance(payload, dict):
        payload = [payload]
    if not isinstance(payload, list):
        return reports
    for item in payload[:5]:  # maks 5 laporan per POST
        if not isinstance(item, dict):
            continue
        r = item.get("csp-report") if isinstance(item.get("csp-report"), dict) else item
        if not isinstance(r, dict):
            continue
        reports.append({
            "type": str(item.get("type") or "csp-violation")[:40],
            "directive": str(
                r.get("violated-directive") or r.get("effective-directive") or "-"
            )[:_FIELD_MAX],
            "blocked_uri": _clean_url(r.get("blocked-uri")),
            "document_uri": _clean_url(r.get("document-uri")),
            "disposition": str(r.get("disposition") or "-")[:20],
        })
    return reports


@router.post("/csp-report", status_code=204)
async def csp_report(request: Request) -> Response:
    """Terima laporan pelanggaran CSP (telemetri — bukan keputusan keamanan)."""
    # [SEC] Bounded streaming read: jangan buffer body penuh sebelum validasi ukuran.
    # Tolak header Content-Length > MAX_REPORT_BYTES lebih awal.
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            cl = int(content_length)
            if cl < 0 or cl > MAX_REPORT_BYTES:
                obs.log_event(
                    logging.WARNING, "csp_report_rejected",
                    category="SECURITY", reason="body_too_large", size=cl,
                )
                return Response(status_code=413, content="Payload Too Large")
        except (ValueError, TypeError):
            obs.log_event(
                logging.WARNING, "csp_report_rejected",
                category="SECURITY", reason="invalid_content_length",
            )
            return Response(status_code=400, content="Invalid Content-Length")

    # Streaming read dengan hard cap agar chunked transfer tidak bypass limit
    chunks: list[bytes] = []
    total_bytes = 0
    async for chunk in request.stream():
        total_bytes += len(chunk)
        if total_bytes > MAX_REPORT_BYTES:
            obs.log_event(
                logging.WARNING, "csp_report_rejected",
                category="SECURITY", reason="body_too_large", size=total_bytes,
            )
            return Response(status_code=413, content="Payload Too Large")
        chunks.append(chunk)

    body = b"".join(chunks)

    try:
        payload = json.loads(body.decode("utf-8", "ignore") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        obs.log_event(
            logging.WARNING, "csp_report_rejected",
            category="SECURITY", reason="invalid_json",
        )
        return Response(status_code=204)

    reports = _summarize(payload)
    if reports:
        # INFO: pelanggaran CSP Report-Only = data tuning, bukan serangan.
        obs.log_event(
            logging.INFO, "csp_report",
            category="SECURITY", count=len(reports), reports=reports[:5],
        )
        obs.metrics.inc("security.csp_reports")
    return Response(status_code=204)

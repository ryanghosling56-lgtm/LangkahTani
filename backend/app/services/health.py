"""
LangkahTani Backend - Health Scan Service
Analyzes plant images using Gemini 1.5 Flash Vision.

Analisis Tanaman (Detail Progress) MEMAKAI ULANG mesin vision yang sama
(multi-key × multi-model × retry) lewat `_generate_vision_json` — hanya
prompt & schema JSON output-nya yang berbeda. Tidak ada sistem AI duplikat.
"""

import asyncio
import json
import re
import time
import google.generativeai as genai
from ..config import get_settings

# Timeout per attempt panggilan Gemini (detik).
# Sengaja pendek: kalau model nge-hang, rotasi ke model/key berikutnya
# segera alih-alih membiarkan user menunggu 30s+ di satu model.
GEMINI_CALL_TIMEOUT = 15.0


SYSTEM_PROMPT = """Anda adalah ahli fitopatologi (penyakit tanaman) Indonesia yang sangat berpengalaman.
Analisis gambar tanaman/daun yang diberikan dan berikan diagnosis yang AKURAT dan LENGKAP.

ATURAN:
1. Gunakan Bahasa Indonesia sehari-hari
2. Identifikasi masalah dengan tepat berdasarkan gejala visual pada gambar
3. Berikan confidence score yang realistis (0-100)
4. Kategorikan tingkat kesehatan: healthy, mild_issue, moderate_issue, severe_issue
5. Berikan rekomendasi penanganan yang praktis dan bisa dilakukan petani pemula
6. Jangan gunakan emoji
7. Jika gambar bukan tanaman, berikan diagnosis "Gambar bukan tanaman" dengan confidence rendah

CONTOH OUTPUT JSON:
{
    "diagnosis": "Ulat grayak menyerang daun cabai",
    "confidence": 85.5,
    "plant_health": "moderate_issue",
    "plant_identification": "Cabai (Capsicum annuum)",
    "detected_issues": [
        {
            "issue": "Serangan ulat grayak",
            "severity": "medium",
            "description": "Terdapat bekas gigitan ulat pada beberapa daun bagian atas"
        },
        {
            "issue": "Daun menguning ringan",
            "severity": "low",
            "description": "Beberapa daun bawah mulai menguning, kemungkinan kekurangan nitrogen"
        }
    ],
    "recommendations": [
        {
            "action": "Semprotkan insektisida nabati",
            "priority": "high",
            "description": "Gunakan ekstrak neem atau Bt (Bacillus thuringiensis) untuk mengendalikan ulat"
        },
        {
            "action": "Pemupukan NPK",
            "priority": "medium",
            "description": "Berikan pupuk NPK 16-16-16 dengan dosis 2-3 gram per tanaman"
        },
        {
            "action": "Pengamatan rutin",
            "priority": "low",
            "description": "Periksa tanaman setiap 2 hari untuk memantau perkembangan"
        }
    ]
}

PENTING: Output HARUS berupa JSON yang valid saja, tanpa teks lain.
"""


def get_available_api_keys(settings) -> list[str]:
    """Get list of available API keys, filtering out empty ones."""
    keys = []
    for key in [settings.GEMINI_API_KEY, settings.GEMINI_API_KEY_2, settings.GEMINI_API_KEY_3]:
        if key and key.strip():
            keys.append(key.strip())
    return keys


# Cache daftar model agar tidak panggil list_models() di SETIAP scan
# (list_models() = 1 round-trip API, bisa 0.5-1s per scan kalau tidak di-cache)
_models_cache: list[str] | None = None


def get_available_models_cached() -> list[str]:
    """List available Gemini model names, cached for the process lifetime."""
    global _models_cache
    if _models_cache is not None:
        return _models_cache
    try:
        _models_cache = [m.name for m in genai.list_models()]
    except Exception as e:
        print(f"[HealthScan] Could not list models: {e}")
        _models_cache = []
    return _models_cache


def build_scan_prompt(context: str | None = None) -> str:
    """Build the analysis prompt for Gemini Vision."""
    base = """Analisis gambar tanaman/daun ini secara detail.

Berikan:
1. Identifikasi tanaman (jika bisa)
2. Diagnosis kondisi kesehatan
3. Confidence score (0-100)
4. Kategori: healthy / mild_issue / moderate_issue / severe_issue
5. Masalah yang terdeteksi (jika ada)
6. Rekomendasi penanganan

OUTPUT FORMAT (JSON):
{
    "diagnosis": "deskripsi singkat diagnosis",
    "confidence": angka 0-100,
    "plant_health": "healthy|mild_issue|moderate_issue|severe_issue",
    "plant_identification": "nama tanaman",
    "detected_issues": [
        {
            "issue": "nama masalah",
            "severity": "low|medium|high|critical",
            "description": "deskripsi masalah"
        }
    ],
    "recommendations": [
        {
            "action": "nama tindakan",
            "priority": "low|medium|high",
            "description": "deskripsi tindakan"
        }
    ]
}

PENTING: Output HARUS berupa JSON yang valid saja."""

    if context:
        base += f"\n\nKONTEKS TAMBAHAN:\n{context}"

    return base


# ============================================================
# Mesin vision generik — SATU rotasi (key x model x retry) untuk
# semua fitur berbasis Gemini Vision. Dipanggil oleh:
#   - analyze_plant_image  (Scan Kesehatan, endpoint /health/scan)
#   - analyze_growth_image (Analisis Tanaman, endpoint /plants/{id}/analyses)
# ============================================================
async def _generate_vision_json(
    image_bytes: bytes,
    mime_type: str,
    system_prompt: str,
    user_prompt: str,
    tag: str = "HealthScan",
    max_retries: int = 2,
    retry_delay: float = 3.0,
) -> tuple[dict, str, int, int]:
    """
    Panggil Gemini Vision -> kembalikan (data_json, used_model, used_key_index, duration_ms).

    Termasuk logika retry untuk rate limit (429) + rotasi model & key.
    """
    settings = get_settings()

    # Get all available API keys
    api_keys = get_available_api_keys(settings)
    if not api_keys:
        raise ValueError("GEMINI_API_KEY belum dikonfigurasi")

    print(f"[{tag}] Available API keys: {len(api_keys)}")

    start_time = time.time()

    # Validate model exists (cached - tidak menambah latency per scan)
    available_models = get_available_models_cached()
    if available_models:
        model_name_full = settings.GEMINI_MODEL if settings.GEMINI_MODEL.startswith('models/') else f'models/{settings.GEMINI_MODEL}'
        print(f"[{tag}] Available models count: {len(available_models)}")
        if model_name_full not in available_models and settings.GEMINI_MODEL not in available_models:
            print(f"[{tag}] WARNING: Model '{settings.GEMINI_MODEL}' not found. Available: {[m for m in available_models if 'flash' in m.lower() or 'gemini' in m.lower()][:5]}")

    # Build image part
    image_part = {
        "inline_data": {
            "mime_type": mime_type,
            "data": image_bytes,
        }
    }

    # Model utama mengikuti Model Registry (admin) bila ada — vision-capable;
    # fallback ke GEMINI_MODEL env (perilaku lama tetap sama).
    try:
        from .ai import model_registry  # import lokal: hindari siklus impor

        primary_model = model_registry.get_gemini_vision_model_effective()
    except Exception:  # noqa: BLE001 — registry error tidak boleh mematikan scan
        primary_model = settings.GEMINI_MODEL

    # Tested working models - ordered by preference (cheapest first)
    models_to_try = [primary_model]
    known_working = ['gemini-3.7-flash', 'gemini-3.5-flash', 'gemini-3.5-flash-lite', 'gemini-flash-latest', 'gemini-flash-lite-latest']
    for m in known_working:
        if m not in models_to_try:
            models_to_try.append(m)

    print(f"[{tag}] Models to try: {models_to_try}")
    print(f"[{tag}] API keys to try: {len(api_keys)}")

    response = None
    used_model = primary_model
    used_key_index = 0
    success = False

    # Outer loop: API keys
    for key_index, api_key in enumerate(api_keys):
        if success:
            break

        # [T21 §21] JANGAN cetak potongan key — log tidak boleh memuat
        # materi API key sedikit pun (cukup nomor urut key-nya saja).
        print(f"[{tag}] Using API key #{key_index + 1} of {len(api_keys)}")

        # Configure Gemini with current key
        genai.configure(api_key=api_key)

        # Inner loop: Models
        for model_name in models_to_try:
            if success:
                break

            model = genai.GenerativeModel(
                model_name=model_name,
                system_instruction=system_prompt,
            )

            # Innermost loop: Retries
            for attempt in range(max_retries + 1):
                try:
                    print(f"[{tag}] Calling API... key=#{key_index+1}, model={model_name}, attempt {attempt + 1}/{max_retries + 1}")
                    response = await asyncio.wait_for(
                        model.generate_content_async([image_part, user_prompt]),
                        timeout=GEMINI_CALL_TIMEOUT
                    )
                    print(f"[{tag}] Success! Response length: {len(response.text)}")
                    used_model = model_name
                    used_key_index = key_index
                    success = True
                    break
                except Exception as e:
                    error_str = str(e)

                    if '429' in error_str or 'RESOURCE_EXHAUSTED' in error_str.upper() or 'quota' in error_str.lower():
                        if attempt < max_retries:
                            # Retry singkat sekali saja, lalu langsung rotasi ke
                            # model/key berikutnya - jangan biarkan user menunggu
                            # berdiri di key/model yang kehabisan kuota.
                            wait_time = min(retry_delay, 1.0)
                            print(f"[{tag}] Quota exhausted (429), retrying in {wait_time}s...")
                            await asyncio.sleep(wait_time)
                        else:
                            print(f"[{tag}] Key #{key_index+1} quota exhausted for {model_name}")
                    elif '404' in error_str or 'NOT_FOUND' in error_str.upper() or 'no longer available' in error_str.lower():
                        print(f"[{tag}] Model {model_name} not available, skipping...")
                        break
                    elif 'timed out' in error_str.lower() or 'TimeoutError' in type(e).__name__:
                        print(f"[{tag}] Model {model_name} timed out, skipping...")
                        break
                    elif 'API_KEY_INVALID' in error_str or '401' in error_str:
                        print(f"[{tag}] Key #{key_index+1} invalid, trying next key...")
                        break
                    else:
                        raise

    if not success or response is None:
        raise Exception(f"Semua {len(api_keys)} API key kehabisan kuota atau tidak tersedia. Buat API key baru di https://aistudio.google.com/apikey")

    # Parse response
    text = response.text.strip()

    # Clean up markdown code blocks if present
    if text.startswith("```"):
        lines = text.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines)

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        # Try to extract JSON from response
        json_match = re.search(r'\{[\s\S]*\}', text)
        if json_match:
            try:
                data = json.loads(json_match.group())
            except json.JSONDecodeError:
                raise ValueError(f"Gagal parse respons Gemini: {e}")
        else:
            raise ValueError(f"Gagal parse respons Gemini: {e}")

    duration_ms = int((time.time() - start_time) * 1000)
    return data, used_model, used_key_index, duration_ms


async def analyze_plant_image(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    context: str | None = None,
    max_retries: int = 2,
    retry_delay: float = 3.0,
) -> dict:
    """
    Analyze a plant image using Gemini Vision (Scan Kesehatan).
    Includes retry logic for rate limit errors (429).

    Args:
        image_bytes: Raw image bytes
        mime_type: Image MIME type (image/jpeg, image/png, etc.)
        context: Optional additional context about the plant
        max_retries: Maximum number of retries on 429 errors
        retry_delay: Base delay in seconds between retries

    Returns:
        Dict with diagnosis, confidence, issues, and recommendations
    """
    data, used_model, used_key_index, duration_ms = await _generate_vision_json(
        image_bytes,
        mime_type,
        SYSTEM_PROMPT,
        build_scan_prompt(context),
        tag="HealthScan",
        max_retries=max_retries,
        retry_delay=retry_delay,
    )

    # Validate and normalize response
    result = {
        "diagnosis": data.get("diagnosis", "Tidak dapat mendiagnosis"),
        "confidence": min(100, max(0, float(data.get("confidence", 0)))),
        "plant_health": data.get("plant_health", "unknown"),
        "plant_identification": data.get("plant_identification", "Tidak diketahui"),
        "detected_issues": data.get("detected_issues", []),
        "recommendations": data.get("recommendations", []),
        "raw_response": data,
        "scan_duration_ms": duration_ms,
        "model_used": f"{used_model} (key#{used_key_index + 1})",
    }

    return result


# ============================================================
# Analisis Tanaman (Detail Progress) — prompt & schema sendiri
# ============================================================

GROWTH_SYSTEM_PROMPT = """Anda adalah agronomis Indonesia yang berpengalaman membantu petani pemula
memantau pertumbuhan tanamannya dari foto.

ATURAN KERAS (integritas data — WAJIB):
1. Gunakan Bahasa Indonesia sehari-hari, tanpa emoji.
2. DILARANG MENGARANG ANGKA: tinggi tanaman (cm), jumlah daun, lebar batang/kanopi,
   kondisi tanah, kelembapan, suhu, sesuatu yang tidak terlihat di foto. Data terukur
   hanya milik pengguna. Semua pengamatanmu WAJIB deskripsi kualitatif.
3. Satu foto TIDAK CUKUP untuk diagnosis pasti. Gunakan kata "diduga/kemungkinan",
   dan tandai likelihood (low|medium|high) untuk setiap dugaan masalah.
4. Jika foto buram, gelap, terlalu jauh, atau tanaman tidak terlihat jelas:
   set photo_quality="poor", confidence MAKSIMAL 40, isi "limitations", dan
   JANGAN memaksakan kesimpulan masalah/fase. Sarankan cara foto ulang.
5. Fase pertumbuhan hanya BOLEH diduga dari ciri visual yang terlihat
   (pilih nama fase dari DAFTAR FASE yang diberikan). Bukan dari umur tanaman.
6. Identitas tanaman: bandingkan dengan nama tanaman yang diberikan; jika berbeda
   jelas, katakan di plant_detected.matches_selected_crop = "no".

Output HARUS JSON valid saja:
{
  "photo_quality": "good|acceptable|poor",
  "confidence": angka 0-100,
  "headline": "ringkasan satu kalimat untuk petani",
  "plant_detected": {
    "name": "nama tanaman yang terdeteksi atau null",
    "matches_selected_crop": "yes|partial|no|uncertain",
    "note": "penjelasan singkat kecocokan"
  },
  "overall_condition": "healthy|mild_issue|moderate_issue|severe_issue|uncertain",
  "visual_findings": {
    "leaves": "kondisi daun yang terlihat",
    "stem": "kondisi batang yang terlihat",
    "flowers_fruits": "kondisi bunga/buah yang terlihat, atau null",
    "other": ["pengamatan lain yang terlihat"]
  },
  "issues": [
    {
      "name": "nama dugaan hama/penyakit/gejala",
      "kind": "hama|penyakit|defisiensi|lainnya",
      "visual_signs": ["tanda visual yang mendukung"],
      "likelihood": "low|medium|high"
    }
  ],
  "phase_estimate": {
    "phase_name": "salah satu nama fase dari DAFTAR FASE, atau null jika tidak yakin",
    "visual_signs": ["ciri visual yang mendukung dugaan fase"]
  },
  "recommendations": [
    {
      "action": "tindakan perawatan yang praktis",
      "priority": "high|medium|low",
      "description": "cara melakukan tindakan ini"
    }
  ],
  "limitations": ["keterbatasan analisis ini / info yang belum terlihat"],
  "needs_better_photo": true_hanya_jika_foto_kurang
}
"""


def build_growth_analysis_prompt(
    plant_name: str,
    scientific_name: str | None,
    age_days: int | None,
    current_phase_name: str | None,
    phase_names: list[str],
    crop_context: str | None,
    user_note: str | None,
) -> str:
    """Prompt analisis pertumbuhan + konteks tanaman yang MIRIP dengan konteks scan."""
    lines = [
        "Analisis pertumbuhan tanaman dari foto ini.",
        "",
        f"TANAMAN PILIHAN PENGGUNA: {plant_name}",
    ]
    if scientific_name:
        lines.append(f"Nama ilmiah: {scientific_name}")
    if age_days is not None:
        lines.append(f"Umur sejak tanam: hari ke-{age_days} (informasi, bukan dasar dugaan fase)")
    if current_phase_name:
        lines.append(f"Fase aktif saat ini menurut aplikasi: {current_phase_name} (kemungkinan sudah berubah)")
    if phase_names:
        lines.append("DAFTAR FASE (pilih phase_estimate.phase_name HANYA dari daftar ini; null jika tidak yakin): " + ", ".join(phase_names))
    if crop_context:
        lines.append(f"KONDISI TANAM: {crop_context}")
    if user_note:
        lines.append(f"CATATAN PENGGUNA (dapat bermanfaat, tapi tetap berdasarkan foto): {user_note}")

    lines += [
        "",
        "Ingat aturan keras: tanpa angka terukur yang dikarang, dugaan tidak pasti",
        "ditandai likelihood, foto buram berarti photo_quality=poor + confidence rendah.",
        "Output JSON valid saja.",
    ]
    return "\n".join(lines)


def _clamp_confidence(value) -> int:
    try:
        return min(100, max(0, int(float(value))))
    except (TypeError, ValueError):
        return 0


def _norm_str(value, limit: int = 300) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s[:limit] if s else None


def _norm_str_list(value, limit_items: int, item_len: int = 300) -> list[str]:
    if not isinstance(value, list):
        return []
    out = []
    for item in value[:limit_items]:
        s = _norm_str(item, item_len)
        if s:
            out.append(s)
    return out


def analyze_growth_result(
    data: dict,
    used_model: str,
    used_key_index: int,
    duration_ms: int,
    allowed_phase_names: list[str] | None = None,
) -> dict:
    """Normalisasi hasil Gemini -> struktur tervalidasi (aman disimpan JSONB).

    `allowed_phase_names` (opsional) = daftar fase roadmap tanaman ini. Bila
    diberikan, nama fase di luar daftar DIBUANG (null) — mencegah AI "mengarang"
    fase yang tidak ada di roadmap dan memberi kesan fase pasti.
    """
    photo_quality = data.get("photo_quality")
    if photo_quality not in ("good", "acceptable", "poor"):
        photo_quality = "poor" if data.get("needs_better_photo") else "acceptable"

    overall_condition = data.get("overall_condition")
    if overall_condition not in ("healthy", "mild_issue", "moderate_issue", "severe_issue", "uncertain"):
        overall_condition = "uncertain"

    detected = data.get("plant_detected") or {}
    matches = detected.get("matches_selected_crop")
    if matches not in ("yes", "partial", "no", "uncertain"):
        matches = "uncertain"

    findings_raw = data.get("visual_findings") or {}
    visual_findings = {
        "leaves": _norm_str(findings_raw.get("leaves"), 500),
        "stem": _norm_str(findings_raw.get("stem"), 500),
        "flowers_fruits": _norm_str(findings_raw.get("flowers_fruits"), 500),
        "other": _norm_str_list(findings_raw.get("other"), 8, 300),
    }

    issues_raw = data.get("issues") if isinstance(data.get("issues"), list) else []
    issues = []
    for item in issues_raw[:5]:
        if not isinstance(item, dict):
            continue
        name = _norm_str(item.get("name"), 120)
        if not name:
            continue
        kind = item.get("kind")
        if kind not in ("hama", "penyakit", "defisiensi", "lainnya"):
            kind = "lainnya"
        likelihood = item.get("likelihood")
        if likelihood not in ("low", "medium", "high"):
            likelihood = "medium"
        issues.append({
            "name": name,
            "kind": kind,
            "visual_signs": _norm_str_list(item.get("visual_signs"), 5, 200),
            "likelihood": likelihood,
        })

    phase_raw = data.get("phase_estimate") if isinstance(data.get("phase_estimate"), dict) else {}
    phase_name = _norm_str(phase_raw.get("phase_name"), 120) if data.get("phase_estimate") else None
    if phase_name and allowed_phase_names:
        # Cocokkan case-insensitive, lalu simpan EJAAN KANONIK dari roadmap.
        canonical = {str(p).strip().lower(): str(p).strip() for p in allowed_phase_names if str(p).strip()}
        canonical_name = canonical.get(phase_name.strip().lower())
        phase_name = canonical_name or None

    recs_raw = data.get("recommendations") if isinstance(data.get("recommendations"), list) else []
    recommendations = []
    for item in recs_raw[:6]:
        if not isinstance(item, dict):
            continue
        action = _norm_str(item.get("action"), 200)
        if not action:
            continue
        priority = item.get("priority")
        if priority not in ("high", "medium", "low"):
            priority = "medium"
        recommendations.append({
            "action": action,
            "priority": priority,
            "description": _norm_str(item.get("description"), 400),
        })

    confidence = _clamp_confidence(data.get("confidence"))
    needs_better_photo = bool(data.get("needs_better_photo")) or photo_quality == "poor"
    if photo_quality == "poor" and confidence > 40:
        confidence = 40

    headline = _norm_str(data.get("headline"), 300) or "Analisis foto tanaman"

    return {
        "photo_quality": photo_quality,
        "confidence": confidence,
        "headline": headline,
        "plant_detected": {
            "name": _norm_str(detected.get("name"), 120),
            "matches_selected_crop": matches,
            "note": _norm_str(detected.get("note"), 400),
        },
        "overall_condition": overall_condition,
        "visual_findings": visual_findings,
        "issues": issues,
        "phase_estimate": {
            "phase_name": phase_name,
            "visual_signs": _norm_str_list(phase_raw.get("visual_signs"), 5, 200) if data.get("phase_estimate") else [],
        },
        "recommendations": recommendations,
        "limitations": _norm_str_list(data.get("limitations"), 5, 300),
        "needs_better_photo": needs_better_photo,
        "analysis_duration_ms": duration_ms,
        "model_used": f"{used_model} (key#{used_key_index + 1})",
        "raw_response": data,
    }


async def analyze_growth_image(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    plant_name: str = "Tanaman",
    scientific_name: str | None = None,
    age_days: int | None = None,
    current_phase_name: str | None = None,
    phase_names: list[str] | None = None,
    crop_context: str | None = None,
    user_note: str | None = None,
    max_retries: int = 2,
    retry_delay: float = 3.0,
) -> dict:
    """
    Analisis Tanaman (Detail Progress): foto -> kondisi visual, dugaan
    hama/penyakit, dugaan fase, rekomendasi, keterbatasan.

    MEMAKAI mesin vision yang sama dengan Scan Kesehatan (_generate_vision_json);
    tidak ada provider/system AI baru. Hasil TIDAK menyertakan angka terukur
    yang dikarang (lihat GROWTH_SYSTEM_PROMPT) — estimasi hanya kualitatif.
    """
    prompt = build_growth_analysis_prompt(
        plant_name, scientific_name, age_days, current_phase_name,
        phase_names or [], crop_context, user_note,
    )
    data, used_model, used_key_index, duration_ms = await _generate_vision_json(
        image_bytes,
        mime_type,
        GROWTH_SYSTEM_PROMPT,
        prompt,
        tag="GrowthAnalysis",
        max_retries=max_retries,
        retry_delay=retry_delay,
    )
    return analyze_growth_result(
        data, used_model, used_key_index, duration_ms,
        allowed_phase_names=phase_names or None,
    )

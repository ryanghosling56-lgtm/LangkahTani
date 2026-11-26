"""
LangkahTani Backend - Unit Test Analisis Tanaman (AI)
=====================================================
[Fitur Analisis Tanaman] Uji murni-logic tanpa DB/network:

  A. Normalisasi hasil Gemini (analyze_growth_result):
     - field diluar enum -> 'uncertain'/'acceptable'/'lainnya' (anti crash)
     - confidence di-clamp 0..100; foto poor => confidence <= 40
     - angka terukur TIDAK pernah dibuat (tidak ada field metrik numerik)
     - item bermasalah tanpa nama dibuang; list dibatasi jumlah item
  B. build_growth_analysis_prompt: konteks tanaman & daftar fase diteruskan,
     catatan user masuk, tanpa emoji/teks liar.
  C. Mesin vision dipakai ulang: analyze_plant_image & analyze_growth_image
     keduanya memakai _generate_vision_json (cookiecutter rotasi key/model
     TIDAK diduplikasi).

Jalankan:  python -X utf8 scripts/test_growth_analysis_t31.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ai.image_guard import owned_rel_path, sniff_image_mime  # noqa: E402
from app.services.health import (  # noqa: E402
    GROWTH_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    analyze_growth_result,
    build_growth_analysis_prompt,
    build_scan_prompt,
)

PASS = 0
FAIL = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  PASS  {name}" + (f"  [{detail}]" if detail else ""))
    else:
        FAIL += 1
        print(f"  FAIL  {name}" + (f"  [{detail}]" if detail else ""))


# ============================================================
# A. Normalisasi hasil
# ============================================================
raw_bad = {
    "photo_quality": "fotografi_MS",          # enum aneh
    "confidence": 173.5,                      # di luar range
    "headline": "",
    "plant_detected": {
        "name": "Cabai Rawit",
        "matches_selected_crop": "maybe",     # enum aneh
        "note": None,
    },
    "overall_condition": "berapa?",           # enum aneh
    "visual_findings": {
        "leaves": "daun halus",
        "stem": 12345,                        # tipe salah -> dinormalisasi string
        "flowers_fruits": "bunga kuning",
        "other": None,
    },
    "issues": [
        {"name": "Ulat daun", "kind": "hama", "visual_signs": ["lubang daun"], "likelihood": "wow"},
        {"name": None},                        # tanpa nama -> dibuang
        {"name": "Daun kering ujung", "kind": "?", "likelihood": "high"},
    ] + [{"name": f"Issue-{i}"} for i in range(10)],   # dibatasi 5
    "phase_estimate": {"phase_name": "Pembesaran Buah", "visual_signs": ["buah membesar"]},
    "recommendations": [{"action": "Siangi gulma", "priority": "super"}] * 9,
    "limitations": ["fungsi terlihat terbatas"],
    "needs_better_photo": False,
}

res = analyze_growth_result(raw_bad, "gemini-3.5-flash", 0, 1234)

check("A photo_quality enum aneh -> acceptable", res["photo_quality"] == "acceptable")
check("A confidence di-clamp 0..100", 0 <= res["confidence"] <= 100, str(res["confidence"]))
check("A overall_condition enum aneh -> uncertain", res["overall_condition"] == "uncertain")
check("A matches enum aneh -> uncertain",
      res["plant_detected"]["matches_selected_crop"] == "uncertain")
check("A stem number -> string dinormalisasi", res["visual_findings"]["stem"] == "12345")
check("A issue tanpa nama dibuang", all(i["name"] for i in res["issues"]))
check("A issues dibatasi <= 5", len(res["issues"]) <= 5, str(len(res["issues"])))
check("A likelihood enum aneh -> medium",
      res["issues"][0]["likelihood"] == "medium")
check("A kind enum aneh -> lainnya", res["issues"][1]["kind"] == "lainnya")
check("A recommendations dibatasi <= 6", len(res["recommendations"]) <= 6)
check("A model_used dipertahankan", res["model_used"] == "gemini-3.5-flash (key#1)")
check("A duration_ms dipertahankan", res["analysis_duration_ms"] == 1234)

# Tidak ada angka "terukur" palsu yang disimpan oleh sistem:
flat = json.dumps(res, ensure_ascii=False)
for forbidden in ("height_cm", "leaf_count", "canopy_width_cm", "leaf_count_estimate"):
    check(f"A tanpa field metrik terukur: {forbidden}", forbidden not in flat)

# Foto buram memaksa desktop ke bawah & needs_better_photo
res_poor = analyze_growth_result(
    {"photo_quality": "poor", "confidence": 90, "headline": "x"},
    "m", 0, 5,
)
check("A foto poor -> confidence <= 40", res_poor["confidence"] <= 40)
check("A foto poor -> needs_better_photo true", res_poor["needs_better_photo"] is True)
check("A foto poor -> kondisi tidak diklidarkan",
      res_poor["overall_condition"] in ("uncertain", "healthy", "mild_issue",
                                        "moderate_issue", "severe_issue"))

# Fase di luar roadmap DIBUANG (anti fase karangan), fase sah -> ejaan kanonik
res_phase_bad = analyze_growth_result(
    {"phase_estimate": {"phase_name": "Fase Bulan Purnama"}},
    "m", 0, 5,
    allowed_phase_names=["Semai", "Vegetatif", "Pembesaran Buah"],
)
check("A fase di luar roadmap -> null", res_phase_bad["phase_estimate"]["phase_name"] is None)
res_phase_ok = analyze_growth_result(
    {"phase_estimate": {"phase_name": "pembesaran buah"}},
    "m", 0, 5,
    allowed_phase_names=["Semai", "Vegetatif", "Pembesaran Buah"],
)
check("A fase cocok case-insensitive -> ejaan roadmap",
      res_phase_ok["phase_estimate"]["phase_name"] == "Pembesaran Buah")

# ============================================================
# B. Prompt & konteks
# ============================================================
prompt = build_growth_analysis_prompt(
    plant_name="Cabai Rawit",
    scientific_name="Capsicum frutescens",
    age_days=34,
    current_phase_name="Pembesaran Buah",
    phase_names=["Semai", "Vegetatif", "Pembesaran Buah", "Pra-Panen"],
    crop_context="media tanam: polybag lokasi: pekarangan",
    user_note="daun menguning sejak minggu lalu",
)
check("B nama tanaman ada di prompt", "Cabai Rawit" in prompt)
check("B nama ilmiah ada di prompt", "Capsicum frutescens" in prompt)
check("B hari ke- ada di prompt", "hari ke-34" in prompt)
check("B daftar fase ada di prompt", "Pembesaran Buah" in prompt)
check("B catatan user ada di prompt", "daun menguning" in prompt)
check("B larangan angka terukur ada di prompt", "DILARANG MENGARANG ANGKA" in GROWTH_SYSTEM_PROMPT)

# Scan kesehatan lama tetap utuh (regresi Health Scan)
check("B prompt scan lama tetap berisi diagnosis",
      "diagnosis" in build_scan_prompt() and "plant_health" in build_scan_prompt())
check("B system prompt health tetap utuh", "fitopatologi" in SYSTEM_PROMPT)

# ============================================================
# C. Mesin vision dipakai ulang (bukan duplikat rotasi)
# ============================================================
import inspect  # noqa: E402
src_health = inspect.getsource(__import__(
    "app.services.health", fromlist=["_generate_vision_json"])._generate_vision_json)
check("C rotasi key/model di _generate_vision_json",
      "models_to_try" in src_health and "api_keys" in src_health)
analyze_growth_src = inspect.getsource(
    __import__("app.services.health", fromlist=["analyze_growth_image"]).analyze_growth_image)
check("C analyze_growth_image memakai _generate_vision_json",
      "_generate_vision_json" in analyze_growth_src and "rotasi" not in analyze_growth_src.lower())

# ============================================================
# D. Guard gambar: origin/path/kepemilikan + sniff isi file
# ============================================================
PROJECT = "https://demo.supabase.co"
UID = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"
BASE = f"{PROJECT}/storage/v1/object/public/plant-scans"

check("D URL foto milik sendiri diterima",
      owned_rel_path(f"{BASE}/{UID}/a.jpg", UID, PROJECT) == f"{UID}/a.jpg")
check("D host asing + penanda di query DITOLAK",
      owned_rel_path(
          f"https://evil.example/p.png?u={BASE}/{UID}/a.jpg", UID, PROJECT
      ) is None)
check("D folder user lain DITOLAK",
      owned_rel_path(f"{BASE}/{OTHER}/a.jpg", UID, PROJECT) is None)
check("D path traversal DITOLAK",
      owned_rel_path(f"{BASE}/{UID}/../{OTHER}/a.jpg", UID, PROJECT) is None)
check("D bucket lain DITOLAK",
      owned_rel_path(
          f"{PROJECT}/storage/v1/object/public/content/{UID}/a.jpg", UID, PROJECT
      ) is None)

check("D sniff JPEG", sniff_image_mime(b"\xff\xd8\xff" + b"\x00" * 32) == "image/jpeg")
check("D sniff PNG",
      sniff_image_mime(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32) == "image/png")
check("D sniff WebP",
      sniff_image_mime(b"RIFF" + b"\x00" * 4 + b"WEBP" + b"\x00" * 32) == "image/webp")
check("D HTML menyamar sebagai gambar DITOLAK",
      sniff_image_mime(b"<html><script>alert(1)</script></html>") is None)

# ============================================================
print()
print(f"RINGKASAN: {PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)

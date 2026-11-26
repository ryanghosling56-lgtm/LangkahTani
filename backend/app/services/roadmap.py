"""
LangkahTani Backend - Roadmap Service
Generates crop care roadmaps using Gemini 1.5 Flash.
"""

import json
import google.generativeai as genai
from ..config import get_settings
from ..schemas.roadmap import RoadmapData, RoadmapPhase
from ..schemas.weather import WeatherSummary


SYSTEM_PROMPT = """Anda adalah ahli pertanian Indonesia yang membantu petani pemula.
Buatlah roadmap perawatan tanaman yang JELAS, PRAKTIS, dan MUDAH DIPAHAMI.

ATURAN:
1. Gunakan Bahasa Indonesia sehari-hari
2. Format JSON harus VALID dan sesuai skema yang diminta
3. Setiap fase harus punya minimal 1 tugas
4. Tips harus spesifik untuk tanaman dan kondisi cuaca
5. Alat/bahan harus yang umum tersedia di Indonesia
6. Jangan gunakan emoji atau karakter khusus
7. Fase harus logis dan berurutan dari persiapan sampai panen
8. PENTING: Setiap tugas memiliki alat dan tips SENDIRI (task_tools dan task_tips paralel dengan tasks).
   JANGAN menaruh alat/tips yang sama untuk semua tugas dalam satu fase.
9. Tugas yang sifatnya "pelajari panduan/artikel" (misal: pelajari panduan perawatan)
   tidak membutuhkan alat — isi task_tools dengan array kosong [] dan beri task_tips
   berisi hal yang perlu dipelajari. Tandai jenisnya 'learn_article' di task_types.

CONTOH FASE:
- Fase 1: Persiapan (Hari 1-3) - Siapkan media tanam, alat, bibit
- Fase 2: Penanaman (Hari 4-7) - Tanam bibit/benih
- Fase 3: Perawatan Awal (Hari 8-21) - Siram, pupuk, kontrol hama
- Fase 4: Pertumbuhan (Hari 22 - H-14) - Pemeliharaan rutin
- Fase 5: Pra-Panen (Hari terakhir 14 hari) - Persiapan panen
- Fase 6: Panen (Hari terakhir) - Waktu panen dan cara panen
"""


def build_prompt(
    plant_name: str,
    scientific_name: str | None,
    media_tanam: str,
    luas_lahan: float,
    budget: float,
    difficulty: str,
    growth_duration_days: int,
    weather: WeatherSummary | None,
) -> str:
    """Build the generation prompt for Gemini."""

    weather_section = ""
    if weather:
        # Klasifikasi dataran dari elevasi (standar umum Indonesia)
        elevation_line = ""
        if weather.elevation is not None:
            if weather.elevation < 300:
                band = "dataran rendah (hangat, tropis)"
            elif weather.elevation <= 700:
                band = "dataran sedang (sejuk)"
            else:
                band = "dataran tinggi (dingin)"
            elevation_line = f"- Ketinggian: ±{weather.elevation:.0f} mdpl -> {band}\n"

        weather_section = f"""
KONDISI CUACA LOKASI:
- Kondisi: {weather.weather_condition}
- Suhu rata-rata: {weather.avg_temperature} derajat Celsius
- Total hujan 7 hari: {weather.total_precipitation} mm
- Hari hujan: {weather.rainy_days} hari
{elevation_line}- Cuaca harian: {json.dumps([{"date": d.date, "temp": f"{d.temperature_min}-{d.temperature_max}", "hujan": d.precipitation_sum} for d in weather.daily[:7]], ensure_ascii=False)}
"""
    else:
        weather_section = """
KONDISI CUACA: Tidak tersedia. Asumsikan kondisi tropis umum Indonesia.
"""

    return f"""
Buat roadmap perawatan tanaman untuk:

TANAMAN: {plant_name}
{f"Nama Latin: {scientific_name}" if scientific_name else ""}
Media Tanam: {media_tanam.replace('_', ' ')}
Luas Lahan: {luas_lahan} m2
Budget: Rp {budget * 1000:,.0f}
Tingkat Kesulitan: {difficulty}
Durasi Hingga Panen: {growth_duration_days} hari
{weather_section}
OUTPUT FORMAT (JSON):
{{
    "plant_name": "nama tanaman",
    "total_duration_days": angka,
    "phases": [
        {{
            "phase": 1,
            "name": "Nama Fase",
            "start_day": 1,
            "end_day": 3,
            "duration_days": 3,
            "tasks": ["Tugas 1", "Tugas 2"],
            "task_types": ["manual", "learn_article"],
            "task_tools": [["Alat khusus tugas 1"], []],
            "task_tips": [["Tips khusus tugas 1"], ["Hal yang perlu dipelajari"]],
            "tips": ["Tips ringkasan fase"],
            "tools": ["Alat umum fase"]
        }}
    ],
    "summary": "Ringkasan roadmap dalam 2-3 kalimat",
    "weather_note": "Catatan cuaca untuk perawatan",
    "estimated_harvest": "Estimasi waktu panen"
}}

PENTING: Output HARUS berupa JSON yang valid saja, tanpa teks lain.
"""


async def generate_roadmap(
    plant_name: str,
    scientific_name: str | None,
    media_tanam: str,
    luas_lahan: float,
    budget: float,
    difficulty: str,
    growth_duration_days: int,
    weather: WeatherSummary | None = None,
) -> RoadmapData:
    """
    Generate crop care roadmap using Gemini 1.5 Flash.

    Args:
        plant_name: Nama tanaman
        scientific_name: Nama latin (opsional)
        media_tanam: Media tanam
        luas_lahan: Luas lahan (m2)
        budget: Budget (ribu Rupiah)
        difficulty: Tingkat kesulitan
        growth_duration_days: Durasi hingga panen (hari)
        weather: Data cuaca (opsional)

    Returns:
        RoadmapData dengan fase-fase roadmap
    """
    settings = get_settings()

    if not settings.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY belum dikonfigurasi")

    # Configure Gemini
    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel(
        model_name=settings.GEMINI_MODEL,
        system_instruction=SYSTEM_PROMPT,
    )

    # Build prompt
    prompt = build_prompt(
        plant_name=plant_name,
        scientific_name=scientific_name,
        media_tanam=media_tanam,
        luas_lahan=luas_lahan,
        budget=budget,
        difficulty=difficulty,
        growth_duration_days=growth_duration_days,
        weather=weather,
    )

    # Generate
    # [T21 §7] WAJIB timeout — tanpa ini panggilan Gemini bisa
    # menggantung tanpa batas dan menahan request/worker selamanya.
    # 30 dtk jauh di atas latensi normal; frontend sudah abort di 20 dtk,
    # timeout server hanya membersihkan sisa kerja.
    import asyncio

    try:
        response = await asyncio.wait_for(
            model.generate_content_async(prompt), timeout=30.0
        )
    except asyncio.TimeoutError:
        raise ValueError("Timeout menunggu respons AI (30 detik)")

    # Parse response
    text = response.text.strip()

    # Clean up: remove markdown code blocks if present
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first and last lines (code block markers)
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines)

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Gagal parse respons Gemini: {e}")

    # Validate and convert to RoadmapData
    try:
        phases = []
        for p in data.get("phases", []):
            phases.append(
                RoadmapPhase(
                    phase=p["phase"],
                    name=p["name"],
                    start_day=p["start_day"],
                    end_day=p["end_day"],
                    duration_days=p["duration_days"],
                    tasks=p["tasks"],
                    task_tools=p.get("task_tools", []),
                    task_tips=p.get("task_tips", []),
                    task_types=p.get("task_types", []),
                    tips=p.get("tips", []),
                    tools=p.get("tools", []),
                )
            )

        roadmap = RoadmapData(
            plant_name=data.get("plant_name", plant_name),
            total_duration_days=data.get("total_duration_days", growth_duration_days),
            phases=phases,
            summary=data.get("summary", ""),
            weather_note=data.get("weather_note", ""),
            estimated_harvest=data.get("estimated_harvest", ""),
        )
    except (KeyError, TypeError) as e:
        raise ValueError(f"Format respons Gemini tidak sesuai: {e}")

    return roadmap

"""
LangkahTani Backend - Roadmap Template Service
Membangun roadmap dari template tugas admin (tabel plant_tasks).

Ini adalah lapisan fallback ke-2 dalam rantai roadmap:
    1. Gemini (roadmap personal, custom per kondisi)
    2. Template admin dari database (plant_tasks per tanaman + tahapan)  <-- di sini
    3. Default roadmap bawaan frontend (generateDefaultRoadmap)

Template dikelola lewat Admin CMS (/admin/tasks), sehingga konten yang
dikurasi admin langsung dipakai user tanpa deploy ulang.
"""

from ..schemas.roadmap import RoadmapData, RoadmapPhase
from ..services.supabase import get_supabase


def _next_int(values: dict, key: str, default: int) -> int:
    """Safely read an int from a possibly-malformed template row."""
    try:
        return int(values.get(key) or default)
    except (TypeError, ValueError):
        return default


async def get_plant_template(plant_id: str) -> dict | None:
    """
    Ambil info tanaman + template tugasnya dari database.

    Returns:
        { "plant": {...}, "tasks": [plant_tasks rows] } atau None bila
        tanaman tidak ada / tidak punya template aktif.
    """
    supabase = get_supabase()

    # 1. Data tanaman
    plant_result = (
        supabase.table("master_plants")
        .select("id, name, scientific_name, growth_duration_days, difficulty")
        .eq("id", plant_id)
        .limit(1)
        .execute()
    )
    plants = plant_result.data or []
    if not plants:
        return None
    plant = plants[0]

    # 2. Template tugas aktif, urut per tahapan lalu sort_order
    tasks_result = (
        supabase.table("plant_tasks")
        .select("phase, title, description, task_type, tools, tips, sort_order")
        .eq("plant_id", plant_id)
        .eq("is_active", True)
        .execute()
    )
    tasks = tasks_result.data or []
    if not tasks:
        return None

    return {"plant": plant, "tasks": tasks}


async def build_roadmap_from_template(plant_id: str) -> RoadmapData | None:
    """
    Bangun RoadmapData dari template admin.

    Grouping: tugas dikelompokkan per `phase` (persiapan/penanaman/...),
    lalu durasi total tanaman dibagi proporsional ke fase-fase yang ADA
    template-nya (fase tanpa template dilewati, bukan dikosongkan).

    Returns None bila template tidak tersedia - caller lanjut ke fallback
    berikutnya (default roadmap frontend).
    """
    data = await get_plant_template(plant_id)
    if not data:
        return None

    plant = data["plant"]
    tasks = data["tasks"]
    total_days = _next_int(plant, "growth_duration_days", 90) or 90
    difficulty = plant.get("difficulty") or "sedang"

    # Canonical phase order (konsisten dengan Admin CMS)
    phase_order = ["persiapan", "penanaman", "pertumbuhan", "perawatan", "panen"]
    phase_labels = {
        "persiapan": "Persiapan",
        "penanaman": "Penanaman",
        "pertumbuhan": "Pertumbuhan",
        "perawatan": "Perawatan",
        "panen": "Panen",
    }

    # Group tasks by phase key
    grouped: dict[str, list[dict]] = {}
    for t in tasks:
        phase_key = (t.get("phase") or "").lower()
        grouped.setdefault(phase_key, []).append(t)

    # Urutkan tugas dalam tiap fase berdasarkan sort_order lalu title
    for key in grouped:
        grouped[key].sort(key=lambda t: (_next_int(t, "sort_order", 0), t.get("title") or ""))

    # Hanya fase yang punya template, urut sesuai phase_order
    present = [k for k in phase_order if grouped.get(k)]
    if not present:
        return None

    # Bagi durasi proporsional (sisa hari diberikan ke fase terakhir)
    per_phase_days = max(1, total_days // len(present))
    boundaries: list[tuple[int, int]] = []
    start = 1
    for i, _key in enumerate(present):
        if i < len(present) - 1:
            end = start + per_phase_days - 1
        else:
            end = total_days
        boundaries.append((start, end))
        start = end + 1

    phases: list[RoadmapPhase] = []
    for i, key in enumerate(present):
        rows = grouped[key]
        s, e = boundaries[i]
        phase_tasks: list[str] = []
        task_tools: list[list[str]] = []
        task_tips: list[list[str]] = []
        task_types: list[str] = []

        for t in rows:
            title = (t.get("title") or "").strip()
            if not title:
                continue
            desc = (t.get("description") or "").strip()
            phase_tasks.append(f"{title} — {desc}" if desc else title)

            tools = [x for x in (t.get("tools") or []) if x]
            tips = [x for x in (t.get("tips") or []) if x]
            task_tools.append(tools)
            task_tips.append(tips)
            task_types.append(t.get("task_type") or "manual")

        if not phase_tasks:
            continue

        phases.append(
            RoadmapPhase(
                phase=i + 1,
                name=phase_labels.get(key, key.capitalize()),
                start_day=s,
                end_day=e,
                duration_days=e - s + 1,
                tasks=phase_tasks,
                task_tools=task_tools,
                task_tips=task_tips,
                task_types=task_types,
                tips=[],
                tools=[],
            )
        )

    if not phases:
        return None

    plant_name = plant.get("name") or "Tanaman"
    return RoadmapData(
        plant_name=plant_name,
        total_duration_days=total_days,
        phases=phases,
        summary=(
            f"Roadmap perawatan {plant_name} selama {total_days} hari, "
            f"dibuat dari panduan kurasi LangkahTani (tingkat kesulitan {difficulty})."
        ),
        weather_note="Sesuaikan jadwal penyiraman dengan kondisi cuaca.",
        estimated_harvest=f"{total_days} hari setelah penanaman",
    )

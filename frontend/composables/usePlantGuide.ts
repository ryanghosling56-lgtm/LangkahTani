/**
 * LangkahTani - Buku Panduan Tanaman
 * Pusat referensi/ensiklopedia tanaman. SEMUA data diambil dari sumber
 * existing — TANPA data duplikat:
 *   - master_plants : info tanaman, care_tips, media, iklim, dataran
 *   - plant_tasks   : langkah panduan + perawatan per fase (kurasi admin,
 *                     sama sumbernya dengan generator roadmap)
 * Fase pertumbuhan juga konsisten dengan fase roadmap Persiapan → Panen.
 */
import type { MasterPlant } from '~/types/database.types'

/** Fase kanonik, konsisten dengan roadmap & Admin CMS */
export const GUIDE_PHASES: { key: string; label: string; icon: string; description: string }[] = [
  { key: 'persiapan', label: 'Persiapan', icon: 'Package', description: 'Siapkan media, bibit, dan alat' },
  { key: 'penanaman', label: 'Penanaman', icon: 'Sprout', description: 'Tanam bibit ke media' },
  { key: 'pertumbuhan', label: 'Pertumbuhan', icon: 'Sun', description: 'Vegetatif & perkembangan tanaman' },
  { key: 'perawatan', label: 'Perawatan', icon: 'Droplets', description: 'Siram, pupuk, kendalikan hama' },
  { key: 'panen', label: 'Panen', icon: 'Wheat', description: 'Panen & pasca panen' },
]

/** Tipe task yang termasuk kategori "Perawatan" (bukan langkah penanaman) */
const CARE_TASK_TYPES = new Set(['penyiraman', 'pemupukan', 'pemangkasan', 'pengendalian_hama'])

export interface GuideTask {
  phase: string
  title: string
  description: string | null
  tools: string[]
  tips: string[]
  duration_minutes: number | null
}

export interface GuidePhaseGroup {
  key: string
  label: string
  icon: string
  tasks: GuideTask[]
  /** Estimasi rentang hari (dihitung proporsional dari durasi tanaman) */
  startDay?: number
  endDay?: number
}

export function usePlantGuide() {
  const client = useSupabaseClient<any>()

  /**
   * Daftar tanaman aktif untuk daftar Buku Panduan.
   * Dedupe by name (copy terlama = kanonik): beberapa seed pernah jalan
   * berulang sehingga master_plants bisa berisi >1 baris per nama —
   * ensiklopedia harus tampil 1x per tanaman. Non-destruktif (display-level).
   */
  async function fetchGuidePlants(): Promise<MasterPlant[]> {
    const { data, error } = await client
      .from('master_plants')
      .select('*')
      .eq('is_active', true)
      .order('created_at', { ascending: true })

    if (error) {
      console.error('[LangkahTani] fetchGuidePlants error:', error)
      return []
    }

    const seen = new Set<string>()
    const unique: MasterPlant[] = []
    for (const p of (data || []) as MasterPlant[]) {
      const key = p.name.trim().toLowerCase()
      if (seen.has(key)) continue
      seen.add(key)
      unique.push(p)
    }
    return unique.sort((a, b) => a.name.localeCompare(b.name, 'id'))
  }

  /** Satu tanaman by id */
  async function fetchGuidePlant(id: string): Promise<MasterPlant | null> {
    const { data, error } = await client
      .from('master_plants')
      .select('*')
      .eq('id', id)
      .maybeSingle()

    if (error) {
      console.error('[LangkahTani] fetchGuidePlant error:', error)
      return null
    }
    return (data as MasterPlant) || null
  }

  /**
   * Template tugas tanaman dari plant_tasks — sumber yang sama dengan
   * roadmap template (backend). Dipisah: langkah penanaman berurutan
   * per fase, dan item perawatan rutin.
   *
   * Jika tanaman ini tidak punya template tapi ada duplikat namanya yang
   * punya (efek seed berulang), template dari duplikat dipakai — konten
   * panduan sama per nama tanaman.
   */
  async function fetchGuideSteps(plantId: string, plantName?: string): Promise<{
    plantingSteps: GuidePhaseGroup[]
    careItems: GuideTask[]
  }> {
    const rows = await fetchTaskRows([plantId])

    // Fallback: cari di duplikat bernama sama
    if (rows.length === 0 && plantName) {
      const { data: siblings } = await client
        .from('master_plants')
        .select('id')
        .eq('name', plantName)
        .neq('id', plantId)
      const siblingIds = (siblings || []).map(s => s.id)
      if (siblingIds.length > 0) {
        const siblingRows = await fetchTaskRows(siblingIds)
        if (siblingRows.length > 0) {
          return splitSteps(siblingRows)
        }
      }
    }

    return splitSteps(rows)
  }

  /** Fetch baris plant_tasks aktif untuk daftar plant_id */
  async function fetchTaskRows(plantIds: string[]): Promise<Record<string, any>[]> {
    const { data, error } = await client
      .from('plant_tasks')
      .select('plant_id, phase, title, description, task_type, tools, tips, duration_minutes, sort_order')
      .in('plant_id', plantIds)
      .eq('is_active', true)
      .order('sort_order', { ascending: true })
    if (error) {
      console.error('[LangkahTani] fetchTaskRows error:', error)
      return []
    }
    return (data || []) as Record<string, any>[]
  }

  /**
   * Pisahkan baris plant_tasks jadi langkah berurutan per fase + item perawatan.
   */
  function splitSteps(rows: Record<string, any>[]): {
    plantingSteps: GuidePhaseGroup[]
    careItems: GuideTask[]
  } {
    const plantingSteps: GuidePhaseGroup[] = []
    const careItems: GuideTask[] = []

    function toTask(r: Record<string, any>, phase: string): GuideTask {
      return {
        phase,
        title: r.title || '',
        description: r.description || null,
        tools: (r.tools || []).filter(Boolean),
        tips: (r.tips || []).filter(Boolean),
        duration_minutes: r.duration_minutes ?? null,
      }
    }

    // Langkah panduan: semua fase berurutan (persiapan → panen)
    for (const meta of GUIDE_PHASES) {
      const phaseRows = rows.filter(r => (r.phase || '').toLowerCase() === meta.key)
      if (phaseRows.length === 0) continue
      plantingSteps.push({
        key: meta.key,
        label: meta.label,
        icon: meta.icon,
        tasks: phaseRows.map(r => toTask(r, meta.key)),
      })
    }

    // Bagian Perawatan: seluruh task fase 'perawatan' + task dari fase lain
    // yang diberi task_type perawatan eksplisit oleh admin
    for (const r of rows) {
      const phaseKey = (r.phase || '').toLowerCase()
      const tt = (r.task_type || '').toLowerCase()
      if (phaseKey === 'perawatan' || CARE_TASK_TYPES.has(tt)) {
        careItems.push(toTask(r, phaseKey))
      }
    }

    return { plantingSteps, careItems }
  }

  /**
   * Estimasi rentang hari per fase — proporsional terhadap durasi total
   * tanaman (logika sama dengan backend roadmap template). TIDAK menyimpan
   * data duplikat; murni dihitung dari growth_duration_days.
   */
  function estimatePhaseRanges(plantingSteps: GuidePhaseGroup[], totalDays: number): GuidePhaseGroup[] {
    const present = plantingSteps.filter(g => g.tasks.length > 0)
    if (present.length === 0 || !totalDays || totalDays <= 0) return plantingSteps

    const per = Math.max(1, Math.floor(totalDays / present.length))
    let start = 1
    return plantingSteps.map((group) => {
      if (group.tasks.length === 0) return group
      const idx = present.indexOf(group)
      const isLast = idx === present.length - 1
      const end = isLast ? totalDays : start + per - 1
      const result = { ...group, startDay: start, endDay: end }
      start = end + 1
      return result
    })
  }

  /** Split care_tips (kalimat pendek) jadi bullet perawatan */
  function parseCareTips(careTips: string | null): string[] {
    if (!careTips) return []
    return careTips
      .split(/\.\s+/)
      .map(s => s.trim().replace(/\.$/, ''))
      .filter(Boolean)
  }

  /** Label kategori tanaman → tampilan Indonesia */
  const PLANT_CATEGORY_LABELS: Record<string, string> = {
    sayuran: 'Sayuran',
    buah: 'Buah',
    herbal: 'Herbal & Rempah',
    hias: 'Tanaman Hias',
    jamur: 'Jamur',
  }

  function plantCategoryLabel(cat: string | null): string {
    if (!cat) return 'Lainnya'
    return PLANT_CATEGORY_LABELS[cat] || cat.charAt(0).toUpperCase() + cat.slice(1)
  }

  const PLANT_CATEGORY_COLORS: Record<string, string> = {
    sayuran: 'bg-emerald-50 text-emerald-700 border-emerald-100',
    buah: 'bg-red-50 text-red-700 border-red-100',
    herbal: 'bg-amber-50 text-amber-700 border-amber-100',
    hias: 'bg-purple-50 text-purple-700 border-purple-100',
    jamur: 'bg-cyan-50 text-cyan-700 border-cyan-100',
  }

  function plantCategoryColor(cat: string | null): string {
    return (cat && PLANT_CATEGORY_COLORS[cat]) || 'bg-gray-50 text-gray-600 border-gray-200'
  }

  const MEDIA_LABELS: Record<string, string> = {
    pot_polybag: 'Pot / Polybag',
    tanah_direct: 'Tanah Langsung',
    hidroponik: 'Hidroponik',
    vertikultur: 'Vertikultur',
  }

  function mediaLabel(m: string): string {
    return MEDIA_LABELS[m] || m.replace(/_/g, ' ')
  }

  return {
    fetchGuidePlants,
    fetchGuidePlant,
    fetchGuideSteps,
    splitSteps,
    estimatePhaseRanges,
    parseCareTips,
    plantCategoryLabel,
    plantCategoryColor,
    mediaLabel,
  }
}

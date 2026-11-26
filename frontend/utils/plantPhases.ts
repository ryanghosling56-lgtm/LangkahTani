/**
 * LangkahTani - Logika Tahap Visual Tanaman
 * ==========================================
 * Satu-satunya tempat yang decides "tanaman ini sedang di tahap mana secara
 * VISUAL". Sengaja TIDAK memakai persentase progress, dan TIDAK memakai jadwal
 * panen universal:
 *
 *   - Sumber kebenaran fase = roadmap TANAMAN INI (dibuat per tanaman,
 *     default `generateDefaultRoadmap()` atau template Admin CMS).
 *   - Nama fase dari roadmap itu dipetakan ke 5 tahap visual kanonik
 *     lewat kata kunci. Nama roadmap yang dikenali wins; kalau tidak,
 *     dipakai POSISI fase di dalam roadmap tanaman tersebut (bukan
 *     persentase tetap untuk semua tanaman).
 *
 * Tahap visual kanonik (urutan = urutan evolusi):
 *   0 semai       -> tunas kecil / bibit
 *   1 vegetatif   -> batang & daun berkembang
 *   2 berbunga    -> bunga / buah mulai tampil
 *   3 pra_panen   -> matang, belum dipanen
 *   4 panen       -> matang & siap dipanen
 *
 * CATATAN PENTING: fungsi-fungsi di file ini MURNI (pure). Dipanggil ulang
 * saat render/refresh tidak mengubah apa pun -> tidak ada auto-maju fase.
 */

// =====================
// Tahap visual
// =====================
export const GROWTH_STAGES = ['semai', 'vegetatif', 'berbunga', 'pra_panen', 'panen'] as const
export type GrowthStage = (typeof GROWTH_STAGES)[number]

/** Urutan tahap sebagai angka (0..4) untuk perbandingan. */
export function stageIndex(stage: GrowthStage | null | undefined): number {
  const i = GROWTH_STAGES.indexOf((stage || 'semai') as GrowthStage)
  return i < 0 ? 0 : i
}

export const STAGE_LABEL: Record<GrowthStage, string> = {
  semai: 'Bibit / Semai',
  vegetatif: 'Fase Vegetatif',
  berbunga: 'Berbunga / Berbuah',
  pra_panen: 'Pra-Panen',
  panen: 'Panen',
}

export const STAGE_DESCRIPTION: Record<GrowthStage, string> = {
  semai: 'Benih sudah ditanam dan mulai berkecambah. Bibit masih sangat kecil dan baru mulai membentuk akar serta daun pertama.',
  vegetatif: 'Tanaman masuk fase fokus menambah tinggi, batang, dan daun. Fase paling aktif untuk pemupukan dan penyiraman rutin.',
  berbunga: 'Tanaman membentuk bunga dan/atau buah. Perhatikan kondisi bunga, kekentalan buah, serta tetap upkeep penyiraman.',
  pra_panen: 'Buah atau hasil panen sudah mendekati kematangan. Kurangi penyiraman, hentikan pemupukan, dan siapkan alat panen.',
  panen: 'Tanaman sudah matang dan memenuhi kriteria panen. Panen tepat waktu agar hasil tetap segar.',
}

// =====================
// Peran fase dari nama roadmap
// =====================
export type PhaseRole =
  | 'setup' | 'semai' | 'vegetatif' | 'berbunga' | 'pra_panen' | 'panen' | 'unknown'

function normalize(text: string): string {
  return (text || '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

/**
 * Kata kunci per peran fase.
 *
 * URUTAN PENGECEKAN PENTING: 'pra panen' diperiksa SEBELUM 'panen' supaya
 * "Pra-Panen" tidak salah diklasifikasikan sebagai "Panen".
 */
const ROLE_KEYWORDS: Array<[PhaseRole, string[]]> = [
  ['pra_panen', [
    'pra panen', 'prapanen', 'pra harvest', 'persiapan panen', 'pembinaan',
    'pematangan', 'kematangan', 'menjelang panen', 'pemanasan',
  ]],
  ['panen', [
    'panen', 'pemanenan', 'hasil panen', 'harvest', 'pemanen tanaman',
  ]],
  ['berbunga', [
    'berbunga', 'bunga', 'berbuah', 'pembbuah', 'buah', 'flower', 'fruiting',
    'berkembang', 'generatif',
  ]],
  ['semai', [
    'semai', 'tunas', 'kecambah', 'benih', 'bibit', 'penanaman', 'menanam',
    'tanam',
  ]],
  ['setup', [
    'persiapan', 'pratendem', 'siapkan', 'menyiapkan', 'media tanam',
    'pembibitan', 'alat dan media',
  ]],
  ['vegetatif', [
    'vegetatif', 'pertumbuhan', 'perawatan', 'tumbuh', 'pembentukan',
    'perkembangan', 'vegetasi',
  ]],
]

export function classifyPhaseRole(phaseName: string | null | undefined): PhaseRole {
  const n = normalize(phaseName || '')
  if (!n) return 'unknown'
  for (const [role, words] of ROLE_KEYWORDS) {
    if (words.some((w) => n.includes(normalize(w)))) return role
  }
  return 'unknown'
}

const ROLE_TO_STAGE: Record<PhaseRole, GrowthStage> = {
  setup: 'semai',
  semai: 'semai',
  vegetatif: 'vegetatif',
  berbunga: 'berbunga',
  pra_panen: 'pra_panen',
  panen: 'panen',
  unknown: 'semai',
}

/**
 * Tahap visual dari SATU fase roadmap.
 * `index`/`total` dipakai hanya bila nama fase tidak dikenali.
 */
export function stageForPhase(
  phase: { name?: string | null } | null | undefined,
  index = 0,
  total = 1,
): GrowthStage {
  const role = classifyPhaseRole(phase?.name)
  if (role !== 'unknown') return ROLE_TO_STAGE[role]
  // Fallback POSISI (bukan persentase global): pada roadmap 6 fase, fase
  // pertama = tahap awal, fase terakhir = panen.
  const denom = Math.max(1, total - 1)
  const ratio = Math.min(1, Math.max(0, index / denom))
  return GROWTH_STAGES[Math.round(ratio * (GROWTH_STAGES.length - 1))]
}

export interface RoadmapPhaseLike {
  phase: number
  name: string
  start_day?: number
  end_day?: number
  duration_days?: number
  tasks?: string[]
  tips?: string[]
}

/** Fase roadmap yang sedang aktif (cermin `getCurrentPhase()` di useDashboard). */
export function activePhaseIndex(phases: RoadmapPhaseLike[] | null | undefined, dayNumber: number): number {
  if (!phases || phases.length === 0) return -1
  const ordered = [...phases].sort((a, b) => (a.phase || 0) - (b.phase || 0))
  for (let i = 0; i < ordered.length; i++) {
    const p = ordered[i]
    if (p.start_day == null || p.end_day == null) continue
    if (dayNumber >= p.start_day && dayNumber <= p.end_day) return i
  }
  const last = ordered[ordered.length - 1]
  if (dayNumber > (last.end_day ?? Number.POSITIVE_INFINITY)) return ordered.length - 1
  return 0
}

/**
 * Tahap visual AKTIF untuk tanaman.
 * `phaseOverride` dipakai saat user mengonfirmasi/koreksi fase (sumber
 * 'user_confirmed'); kalau null, pakai estimasi roadmap seperti biasa.
 */
export function resolveActiveStage(params: {
  phases?: RoadmapPhaseLike[] | null
  dayNumber: number
  phaseOverride?: number | null
}): GrowthStage {
  const { phases, dayNumber, phaseOverride } = params
  if (!phases || phases.length === 0) return 'semai'
  const ordered = [...phases].sort((a, b) => (a.phase || 0) - (b.phase || 0))

  if (phaseOverride != null) {
    const idx = ordered.findIndex((p) => p.phase === phaseOverride)
    if (idx >= 0) return stageForPhase(ordered[idx], idx, ordered.length)
  }
  const active = activePhaseIndex(ordered, dayNumber)
  if (active < 0) return 'semai'
  return stageForPhase(ordered[active], active, ordered.length)
}

// =====================
// Bentuk pertumbuhan (growth form)
// =====================
/**
 * Bentuk dasar tanaman menentukan SILHUET ilustrasi, bukan tahap.
 * Ilustrasi harus sesuai jenis tanaman: buah cabai TIDAK boleh muncul di
 * tanaman wortel, dan sebaliknya.
 */
export type GrowthForm =
  | 'leafy'        // daun lebar, batang pendek (bayam, kangkung, sawi, kol)
  | 'rosette'      // daun rapat mengelilingi pusat, ada kuntum/buah tengah (brokoli, nanas)
  | 'bush_fruit'   // batang tegak bercabang, buah menggantung (cabai, tomat, terong)
  | 'vine'         // batang melilit, buah/mentul (mentimun, pare, kacang panjang, semangka)
  | 'root'         // daun tegak dari rizom/bulb (bawang, jahe, kunyit, wortel)
  | 'flower'       // batang + bunga mencolok (melati, mawar, lavender)
  | 'tree'         // batang kayu + tajuk + buah (mangga, jambu, alpukat)
  | 'grass'        // rumpun daun panjang-runcing (serai, pandan)
  | 'succulent'    // daun tebal bergelombang (lidah buaya)
  | 'mushroom'     // jamur (tiram, merang)

export interface GrowthFormSpec {
  form: GrowthForm
  /** Warna buah/bunga utama - dipakai untuk aksen per jenis tanaman. */
  accent: string
  accent2?: string
}

/**
 * Pemetaan TANAMAN -> bentuk. Kunci = `master_plants.name` persis seperti
 * tersimpan di master_plants (48 tanaman aktif).
 *
 * Kalau nama tidak ditemukan -> fallback per kategori, supaya tanaman baru
 * yang ditambahkan admin tetap punya ilustrasi yang masuk akal.
 */
const PLANT_FORMS: Record<string, GrowthFormSpec> = {
  // Sayuran daun
  'Bayam Hijau': { form: 'leafy', accent: '#5FA85B' },
  'Kangkung': { form: 'leafy', accent: '#4E9B4C' },
  'Sawi Hijau': { form: 'leafy', accent: '#7BB661' },
  'Selada Air': { form: 'leafy', accent: '#6FB65A' },
  'Pakcoy': { form: 'rosette', accent: '#86C066' },
  'Kol': { form: 'rosette', accent: '#9BCB7A' },
  'Brokoli': { form: 'rosette', accent: '#4E7C3A' },
  // Solanaceae berbuah tegak
  'Cabai Rawit': { form: 'bush_fruit', accent: '#E0453A' },
  'Tomat': { form: 'bush_fruit', accent: '#E2492F' },
  'Terong Ungu': { form: 'bush_fruit', accent: '#6C3F8F' },
  // Merambat / berbuah di tanah
  'Mentimun': { form: 'vine', accent: '#4F9440' },
  'Pare': { form: 'vine', accent: '#8CBF3F' },
  'Kacang Panjang': { form: 'vine', accent: '#6FA83C' },
  'Buncis': { form: 'vine', accent: '#63A845' },
  'Labu Siam': { form: 'vine', accent: '#9DBE52' },
  'Semangka': { form: 'vine', accent: '#D8483F' },
  'Melon': { form: 'vine', accent: '#C9C05A' },
  'Strawberry': { form: 'leafy', accent: '#D6404A' },
  // Akar / rizom
  'Wortel': { form: 'root', accent: '#E08236' },
  'Bawang Merah': { form: 'root', accent: '#B8546B' },
  'Bawang Putih': { form: 'root', accent: '#D8C7A8' },
  'Jahe': { form: 'root', accent: '#C7A96B' },
  'Kunyit': { form: 'root', accent: '#D79A33' },
  'Lengkuas': { form: 'root', accent: '#B98B5E' },
  'Kencur': { form: 'root', accent: '#C9A24B' },
  'Temulawak': { form: 'root', accent: '#B4762C' },
  // Bunga
  'Melati': { form: 'flower', accent: '#F5F1E4' },
  'Mawar Merah': { form: 'flower', accent: '#D93A54' },
  'Lavender': { form: 'flower', accent: '#8B6FC4' },
  'Lidah Buaya': { form: 'succulent', accent: '#5FA87F' },
  // Pohon buah
  'Alpukat': { form: 'tree', accent: '#5E8C3A' },
  'Jambu Biji': { form: 'tree', accent: '#7FA84A' },
  'Jeruk Kesturi': { form: 'tree', accent: '#E8A33C' },
  'Mangga': { form: 'tree', accent: '#E2A32C' },
  'Nangka': { form: 'tree', accent: '#D9A63C' },
  'Pepaya': { form: 'tree', accent: '#E4B23F' },
  'Pisang Cavendish': { form: 'tree', accent: '#E0C33F' },
  // Rumpun
  'Serai': { form: 'grass', accent: '#7FA84A' },
  'Pandan': { form: 'grass', accent: '#4F8A46' },
  // Daun aromatik
  'Kemangi': { form: 'leafy', accent: '#5FA85B' },
  'Mint': { form: 'leafy', accent: '#63A96B' },
  'Seledri': { form: 'leafy', accent: '#6FA356' },
  'Daun Bawang': { form: 'grass', accent: '#6BA44E' },
  'Daun Jeruk Purut': { form: 'tree', accent: '#4E8A46' },
  'Kelor': { form: 'leafy', accent: '#6FB65A' },
  'Nanas': { form: 'rosette', accent: '#D8B33A' },
  // Jamur
  'Jamur Tiram': { form: 'mushroom', accent: '#B9A88E' },
  'Jamur Merang': { form: 'mushroom', accent: '#E0D3B4' },
}

const CATEGORY_FALLBACK: Record<string, GrowthFormSpec> = {
  sayuran: { form: 'leafy', accent: '#5FA85B' },
  rempah: { form: 'root', accent: '#C7A96B' },
  buah: { form: 'tree', accent: '#D9A63C' },
  bunga: { form: 'flower', accent: '#D93A54' },
  jamur: { form: 'mushroom', accent: '#B9A88E' },
}

/** Bentuk + aksen warna untuk satu tanaman (aman kalau data tidak lengkap). */
export function resolveGrowthForm(plant?: {
  name?: string | null
  category?: string | null
} | null): GrowthFormSpec {
  const name = (plant?.name || '').trim()
  if (name && PLANT_FORMS[name]) return PLANT_FORMS[name]

  const cat = (plant?.category || '').trim().toLowerCase()
  if (cat && CATEGORY_FALLBACK[cat]) return CATEGORY_FALLBACK[cat]
  // Heuristik nama (aman untuk tanaman baru dari Admin).
  const n = name.toLowerCase()
  if (n.includes('jamur')) return { form: 'mushroom', accent: '#B9A88E' }
  if (n.includes('bunga') || n.includes('mawar') || n.includes('melati')) return { form: 'flower', accent: '#D93A54' }
  return { form: 'leafy', accent: '#5FA85B' }
}

// =====================
// Detail ilustrasi per jenis tanaman (parametrik, tanpa aset file)
// =====================
/**
 * Varian visual HALUS per tanaman supaya ilustrasi tidak seragam:
 * bentuk daun, wujud buah, motif permukaan, dan jenis bunga.
 *
 * Semuanya tetap dihasilkan dari KODE (SVG parametrik) - tidak ada satu pun
 * file gambar yang ditambahkan. Detail hanya memengaruhi TAMPILAN; klaim
 * biologis tetap urusan teks/label, bukan ilustrasi.
 */
export type LeafKind = 'blade' | 'broad' | 'serrated' | 'needle'
export type FruitKind =
  | 'none' | 'hanging' | 'oval' | 'round' | 'berry_low'
  | 'carrot' | 'bulb' | 'rhizome' | 'bunch' | 'cap'
export type MarkKind = 'none' | 'stripes' | 'net' | 'spots' | 'scales'
export type BloomKind = 'star' | 'spike' | 'rose' | 'none'

export interface PlantDetailSpec {
  /** Bentuk daun. */
  leaf: LeafKind
  /** Wujud hasil/buah (menyesuaikan growth form). */
  fruit: FruitKind
  /** Motif permukaan buah/daun. */
  marks: MarkKind
  /** Jenis bunga (khusus tanaman hias/berbunga). */
  bloom: BloomKind
}

/** Detail default PER BENTUK - dipakai untuk tanaman yang tidak dikenali. */
const FORM_DETAIL: Record<GrowthForm, PlantDetailSpec> = {
  leafy: { leaf: 'blade', fruit: 'none', marks: 'none', bloom: 'star' },
  rosette: { leaf: 'blade', fruit: 'round', marks: 'none', bloom: 'star' },
  bush_fruit: { leaf: 'serrated', fruit: 'hanging', marks: 'none', bloom: 'star' },
  vine: { leaf: 'broad', fruit: 'hanging', marks: 'none', bloom: 'star' },
  root: { leaf: 'blade', fruit: 'rhizome', marks: 'none', bloom: 'star' },
  flower: { leaf: 'blade', fruit: 'none', marks: 'none', bloom: 'star' },
  tree: { leaf: 'broad', fruit: 'round', marks: 'none', bloom: 'star' },
  grass: { leaf: 'needle', fruit: 'none', marks: 'none', bloom: 'none' },
  succulent: { leaf: 'broad', fruit: 'none', marks: 'spots', bloom: 'none' },
  mushroom: { leaf: 'needle', fruit: 'cap', marks: 'spots', bloom: 'none' },
}

/** Detail khusus per tanaman (kunci = `master_plants.name`). */
const PLANT_DETAIL: Record<string, Partial<PlantDetailSpec>> = {
  // Sayuran daun
  'Strawberry': { leaf: 'serrated', fruit: 'berry_low' },
  'Kol': { leaf: 'broad' },
  'Pakcoy': { leaf: 'broad' },
  // Solanaceae berbuah tegak
  'Cabai Rawit': { fruit: 'hanging' },
  'Tomat': { fruit: 'round' },
  'Terong Ungu': { fruit: 'oval' },
  // Merambat
  'Mentimun': { fruit: 'oval', marks: 'spots' },
  'Pare': { fruit: 'oval', marks: 'spots' },
  'Kacang Panjang': { fruit: 'hanging' },
  'Buncis': { fruit: 'hanging' },
  'Labu Siam': { fruit: 'oval' },
  'Semangka': { fruit: 'round', marks: 'stripes' },
  'Melon': { fruit: 'round', marks: 'net' },
  // Akar / rizom
  'Wortel': { fruit: 'carrot' },
  'Bawang Merah': { fruit: 'bulb' },
  'Bawang Putih': { fruit: 'bulb' },
  'Jahe': { fruit: 'rhizome' },
  'Kunyit': { fruit: 'rhizome' },
  'Lengkuas': { fruit: 'rhizome' },
  'Kencur': { fruit: 'rhizome' },
  'Temulawak': { fruit: 'rhizome' },
  // Bunga
  'Mawar Merah': { bloom: 'rose' },
  'Lavender': { leaf: 'needle', bloom: 'spike' },
  // Pohon buah
  'Pisang Cavendish': { fruit: 'bunch' },
  'Pepaya': { fruit: 'bunch' },
  'Jeruk Kesturi': { marks: 'spots' },
  // Rumpun / daun aromatik
  'Daun Bawang': { leaf: 'broad' },
  'Nanas': { fruit: 'round', marks: 'scales' },
  // Jamur
  'Jamur Tiram': { marks: 'none' },
  'Jamur Merang': { marks: 'spots' },
}

/**
 * Kata kunci untuk tanaman BARU (tidak ada di PLANT_DETAIL).
 * Posisi penting: aturan paling spesifik di atas; tiap kunci hanya boleh
 * ditentukan oleh aturan pertama yang cocok.
 */
const DETAIL_KEYWORDS: Array<[Partial<PlantDetailSpec>, string[]]> = [
  [{ leaf: 'broad' }, ['daun bawang', 'daun jeruk', 'selada', 'pakcoy', 'kol']],
  [{ fruit: 'carrot' }, ['wortel']],
  [{ fruit: 'bulb' }, ['bawang merah', 'bawang putih', 'bawang bombay']],
  [{ fruit: 'rhizome' }, ['jahe', 'kunyit', 'lengkuas', 'kencur', 'temulawak', 'rimpang']],
  [{ fruit: 'berry_low', leaf: 'serrated' }, ['strawberry', 'stroberi']],
  [{ fruit: 'hanging' }, ['cabai', 'cabe', 'kacang', 'buncis']],
  [{ fruit: 'round' }, ['tomat', 'nanas']],
  [{ fruit: 'oval' }, ['terong', 'mentimun', 'timun', 'pare', 'labu']],
  [{ marks: 'stripes' }, ['semangka']],
  [{ marks: 'net' }, ['melon']],
  [{ fruit: 'bunch' }, ['pisang', 'pepaya']],
  [{ marks: 'scales' }, ['nanas']],
  [{ bloom: 'spike', leaf: 'needle' }, ['lavender']],
  [{ bloom: 'rose' }, ['mawar']],
  [{ marks: 'spots' }, ['jeruk']],
  [{ marks: 'none' }, ['jamur tiram']],
  [{ marks: 'spots' }, ['jamur']],
]

/** Detail default untuk satu growth form (salinan baru tiap pemanggilan). */
export function defaultPlantDetail(form: GrowthForm): PlantDetailSpec {
  return { ...FORM_DETAIL[form] }
}

/** Penugasan aman per-kunci (menghindari pelebaran tipe union ke `never`). */
function assignDetail<K extends keyof PlantDetailSpec>(
  target: PlantDetailSpec,
  key: K,
  value: PlantDetailSpec[K] | undefined,
): void {
  if (value !== undefined) target[key] = value
}

/**
 * Detail ilustrasi untuk satu tanaman.
 * Urutan: peta eksak PLANT_DETAIL -> kata kunci nama -> default per bentuk.
 */
export function resolvePlantDetail(plant?: {
  name?: string | null
  category?: string | null
} | null): PlantDetailSpec {
  const spec = resolveGrowthForm(plant)
  const detail = { ...FORM_DETAIL[spec.form] }
  const name = normalize(plant?.name || '')
  if (!name) return detail

  if (plant?.name && PLANT_DETAIL[plant.name.trim()]) {
    return { ...detail, ...PLANT_DETAIL[plant.name.trim()] }
  }
  const decided = new Set<keyof PlantDetailSpec>()
  for (const [patch, words] of DETAIL_KEYWORDS) {
    if (!words.some(w => name.includes(normalize(w)))) continue
    for (const key of Object.keys(patch) as Array<keyof PlantDetailSpec>) {
      if (decided.has(key)) continue // aturan sebelumnya sudah menentukan kunci ini
      assignDetail(detail, key, patch[key])
      decided.add(key)
    }
  }
  return detail
}

// =====================
// Aset ilustrasi statis
// =====================
/**
 * Manifest aset ilustrasi fase yang BENAR-BENAR ada di
 * `frontend/public/images/plants/`.
 *
 * Konvensi nama file: `{slug-tanaman}-{tahap}.svg`
 * Contoh nama aset:
 *   `cabai-rawit-semai.svg`, `cabai-rawit-panen.svg`
 *
 * PENTING: daftar di sini TIDAK boleh berisi file yang tidak ada. Ilustrasi
 * yang tidak terdaftar di sini (atau tidak ada di `master_plants.phase_images`)
 * memakai ILUSTRASI PARAMETRIK sebagai fallback - bukan file 404, dan bukan
 * ilustrasi tanaman lain.
 *
 * Status aset saat ini: BELUM ADA ilustrasi khusus per tanaman yang di-commit,
 * jadi SEMUA tanaman memakai ilustrasi parametrik (growth form) yang konsisten
 * pot/kamera/skala/warna antar tahap. Jalur override lewat
 * `master_plants.phase_images` (migrasi 052) sudah disiapkan: admin cukup
 * mengisi path aset, lalu path itu dipakai otomatis.
 */
export const PLANT_ILLUSTRATION_ASSETS: Record<string, string> = {}

/** Path aset yang direncanakan (dipakai admin & dokumentasi, bukan dirender). */
export const PLANT_ILLUSTRATION_PLAN: Array<{ slug: string; label: string; stages: GrowthStage[] }> = [
  { slug: 'cabai-rawit', label: 'Cabai Rawit', stages: [...GROWTH_STAGES] },
  { slug: 'tomat', label: 'Tomat', stages: [...GROWTH_STAGES] },
  { slug: 'bayam-hijau', label: 'Bayam Hijau', stages: [...GROWTH_STAGES] },
  { slug: 'wortel', label: 'Wortel', stages: [...GROWTH_STAGES] },
  { slug: 'mentimun', label: 'Mentimun', stages: [...GROWTH_STAGES] },
]

/** Slug aset dari nama tanaman (konvensi nama file di atas). */
export function plantSlug(name: string | null | undefined): string {
  return (name || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
}

/**
 * Resolusi path ilustrasi untuk satu tahap.
 * Urutan (sesuai kebutuhan "jangan menganggap seluruh aset sudah tersedia"):
 *   1. `master_plants.phase_images[stage]` (diisi admin, path dari DB)
 *   2. aset statis terdaftar di PLANT_ILLUSTRATION_ASSETS
 *   3. null -> pakai ilustrasi parametrik
 */
export function resolveIllustrationPath(params: {
  plantName?: string | null
  stage: GrowthStage
  phaseImages?: Record<string, unknown> | null
}): string | null {
  const { plantName, stage, phaseImages } = params

  const fromDb = phaseImages?.[stage]
  if (typeof fromDb === 'string' && fromDb.trim()) return fromDb.trim()

  const slug = plantSlug(plantName)
  if (slug && PLANT_ILLUSTRATION_ASSETS[`${slug}:${stage}`]) {
    return `/images/plants/${slug}-${stage}.svg`
  }
  return null
}

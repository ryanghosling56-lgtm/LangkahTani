/**
 * [T30] Unit test frontend utils Visualisasi Progress & Evolusi Pertumbuhan
 * Jalankan:
 *   node --experimental-strip-types frontend/scripts/test_growth_visualization_t30.ts
 *
 * Bagian B (cakupan 48 tanaman aktif) butuh daftar tanaman dari database,
 * yang di-dump otomatis oleh backend test:
 *   python -X utf8 backend/scripts/test_growth_visualization_t30.py
 * -> menulis %TEMP%/t30_plants.json (lalu jalankan skrip ini).
 * Path lain bisa ditimpa lewat env T30_PLANTS_JSON.
 * Tanpa file itu bagian B di-SKIP (skrip tetap jalan untuk A/C/D/E).
 *
 * Yang dijaga:
 *   A. buildPlantScene: 10 growth form x 5 tahap -> scene valid (viewBox,
 *      bagian tidak kosong, tanpa NaN/undefined).
 *   B. resolveGrowthForm: semua tanaman aktif punya bentuk (ada fallback
 *      kategori + heuristik nama, tidak pernah tanpa bentuk/ilustrasi).
 *   C. classifyPhaseRole/stageForPhase: nama fase non-standar tetap
 *      menghasilkan tahap valid (fallback POSISI dalam roadmap tanaman itu,
 *      bukan persentase global).
 *   D. resolveActiveStage: konfirmasi user (phaseOverride) menang atas
 *      estimasi; tanpa override tetap estimasi sistem.
 *   E. resolveIllustrationPath: tanpa manifest -> null (tidak pernah menebak
 *      file yang tidak ada); manifest dipakai bila ada.
 *   F. detail per spesies: resolusi karakteristik daun/buah/motif/bunga,
 *      variasi deterministik dari nama tanaman (render ulang identik,
 *      tanaman beda tidak identik), pot tetap sama antar tahap, scene
 *      tetap valid + di dalam viewBox, tanpa Math.random/tanpa aset baru.
 */
import { readFileSync, existsSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import {
  GROWTH_STAGES,
  classifyPhaseRole,
  resolveActiveStage,
  resolveGrowthForm,
  resolveIllustrationPath,
  resolvePlantDetail,
  stageForPhase,
  type GrowthForm,
} from '../utils/plantPhases.ts'
import { VIEWBOX, buildPlantScene } from '../utils/plantIllustration.ts'

let pass = 0
let fail = 0

function check(name: string, ok: boolean, detail = ''): void {
  if (ok) pass++
  else fail++
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  [${detail}]` : ''}`)
}

function skip(name: string, reason: string): void {
  console.log(`  SKIP  ${name}  [${reason}]`)
}

// 10 bentuk pertumbuhan kanonik (lihat utils/plantPhases.ts)
const ALL_FORMS: GrowthForm[] = [
  'leafy', 'rosette', 'bush_fruit', 'vine', 'root',
  'flower', 'tree', 'grass', 'succulent', 'mushroom',
]

// --- A. semua form x semua tahap ---
const problems: string[] = []
for (const form of ALL_FORMS) {
  for (const stage of GROWTH_STAGES) {
    try {
      const scene = buildPlantScene({ form, stage, accent: '#2f7d32' })
      if (!scene.viewBox.includes(String(VIEWBOX.w))) {
        problems.push(`${form}/${stage}: viewBox=${scene.viewBox}`)
      }
      if (!scene.parts.length) problems.push(`${form}/${stage}: kosong`)
      const flat = JSON.stringify(scene.parts)
      if (flat.includes('NaN') || flat.includes('undefined')) {
        problems.push(`${form}/${stage}: nilai rusak`)
      }
    } catch (e: any) {
      problems.push(`${form}/${stage}: ${e?.message}`)
    }
  }
}
check(
  `A ${ALL_FORMS.length} form x ${GROWTH_STAGES.length} tahap = ${ALL_FORMS.length * GROWTH_STAGES.length} scene valid`,
  problems.length === 0,
  problems.slice(0, 3).join('; '),
)

// --- B. cakupan tanaman aktif (butuh dump daftar tanaman) ---
const plantsPath = process.env.T30_PLANTS_JSON
  || join(tmpdir(), 't30_plants.json')
if (existsSync(plantsPath)) {
  const plants: Array<{ id: string; name: string; category: string }> =
    JSON.parse(readFileSync(plantsPath, 'utf8'))
  const missing: string[] = []
  const formsSeen = new Set<string>()
  for (const p of plants) {
    const r = resolveGrowthForm({ name: p.name, category: p.category })
    if (!r?.form) missing.push(p.name)
    else formsSeen.add(r.form)
  }
  check(
    `B ${plants.length} tanaman aktif semuanya punya growth form`,
    plants.length > 0 && missing.length === 0,
    `hilang: ${missing.join(', ')} | bentuk: ${[...formsSeen].join(',')}`,
  )
} else {
  skip('B cakupan tanaman aktif', `dump tidak ada di ${plantsPath} (lihat header skrip)`)
}

// --- C. nama fase non-standar -> fallback posisi roadmap tanaman itu ---
const customPhases = [
  { name: 'Siapkan Media Tanam', start_day: 1, end_day: 4, duration_days: 4, tasks: [], tips: [] },
  { name: 'Sowing Benih Premium', start_day: 5, end_day: 12, duration_days: 8, tasks: [], tips: [] },
  { name: 'Rawat & Siram Rutin', start_day: 13, end_day: 40, duration_days: 28, tasks: [], tips: [] },
  { name: 'Menunggu Kematangan Buah', start_day: 41, end_day: 70, duration_days: 30, tasks: [], tips: [] },
  { name: 'Waktunya Panen!', start_day: 71, end_day: 90, duration_days: 20, tasks: [], tips: [] },
]
const mapped = customPhases.map((p, i) => stageForPhase(p, i, customPhases.length))
check(
  'C fase non-standar -> 5 tahap valid (fallback posisi, bukan % global)',
  mapped.every(s => (GROWTH_STAGES as readonly string[]).includes(s)),
  mapped.join(' -> '),
)
check('C role dikenali: Panen -> panen', stageForPhase({ name: 'Panen Raya' }, 0, 6) === 'panen')
check('C Pra-Panen BUKAN panen', classifyPhaseRole('Pra-Panen / Persiapan') === 'pra_panen')
check('C role dikenali: berbuah -> berbunga', classifyPhaseRole('Fase Berbuah') === 'berbunga')
check('C role dikenali: bibit -> semai', classifyPhaseRole('Perawatan Bibit') === 'semai')

// --- D. override konfirmasi user menang atas estimasi ---
const roadmap = [
  { phase: 1, name: 'Penanaman', start_day: 1, end_day: 5, duration_days: 5, tasks: [], tips: [] },
  { phase: 2, name: 'Pertumbuhan', start_day: 6, end_day: 50, duration_days: 45, tasks: [], tips: [] },
  { phase: 3, name: 'Panen', start_day: 51, end_day: 90, duration_days: 40, tasks: [], tips: [] },
]
const est = resolveActiveStage({ phases: roadmap, dayNumber: 10 })
const conf = resolveActiveStage({ phases: roadmap, dayNumber: 10, phaseOverride: 3 })
check('D estimasi hari 10 -> vegetatif (fase Pertumbuhan)', est === 'vegetatif', est)
check('D konfirmasi user fase 3 menang -> panen', conf === 'panen', conf)

// --- E. aset: tidak pernah menebak file yang tidak ada ---
const noAsset = resolveIllustrationPath({ plantName: 'Cabai Rawit', stage: 'panen' })
check('E tanpa manifest -> null (fallback parametrik)', noAsset === null, String(noAsset))
const withManifest = resolveIllustrationPath({
  plantName: 'Cabai Rawit',
  stage: 'panen',
  phaseImages: { panen: '/images/plants/cabai-rawit-panen.webp' },
})
check('E manifest dipakai bila ada',
  withManifest === '/images/plants/cabai-rawit-panen.webp', String(withManifest))
const missingStage = resolveIllustrationPath({
  plantName: 'Cabai Rawit',
  stage: 'berbunga',
  phaseImages: { panen: '/images/plants/cabai-rawit-panen.webp' },
})
check('E tahap tanpa path -> null (bukan mengarang path)', missingStage === null,
  String(missingStage))

// --- F. detail per spesies + variasi deterministik (semuanya kode, 0 aset) ---
const detailCases: Array<{ name: string; ok: boolean }> = [
  { name: 'Cabai Rawit', ok: resolvePlantDetail({ name: 'Cabai Rawit' }).fruit === 'hanging' },
  { name: 'Tomat', ok: resolvePlantDetail({ name: 'Tomat' }).fruit === 'round' },
  { name: 'Terong Ungu', ok: resolvePlantDetail({ name: 'Terong Ungu' }).fruit === 'oval' },
  { name: 'Wortel', ok: resolvePlantDetail({ name: 'Wortel' }).fruit === 'carrot' },
  { name: 'Bawang Merah', ok: resolvePlantDetail({ name: 'Bawang Merah' }).fruit === 'bulb' },
  { name: 'Jahe', ok: resolvePlantDetail({ name: 'Jahe' }).fruit === 'rhizome' },
  { name: 'Semangka', ok: resolvePlantDetail({ name: 'Semangka' }).marks === 'stripes' },
  { name: 'Melon', ok: resolvePlantDetail({ name: 'Melon' }).marks === 'net' },
  { name: 'Nanas', ok: resolvePlantDetail({ name: 'Nanas' }).marks === 'scales' },
  { name: 'Strawberry', ok: (() => { const d = resolvePlantDetail({ name: 'Strawberry' }); return d.leaf === 'serrated' && d.fruit === 'berry_low' })() },
  { name: 'Mawar Merah', ok: resolvePlantDetail({ name: 'Mawar Merah' }).bloom === 'rose' },
  { name: 'Lavender', ok: (() => { const d = resolvePlantDetail({ name: 'Lavender' }); return d.bloom === 'spike' && d.leaf === 'needle' })() },
  { name: 'Pisang Cavendish', ok: resolvePlantDetail({ name: 'Pisang Cavendish' }).fruit === 'bunch' },
  { name: 'Jamur Tiram', ok: resolvePlantDetail({ name: 'Jamur Tiram' }).marks === 'none' },
  { name: 'Daun Bawang', ok: resolvePlantDetail({ name: 'Daun Bawang' }).leaf === 'broad' },
]
const badDetail = detailCases.filter(c => !c.ok).map(c => c.name)
check(`F detail spesies (${detailCases.length} tanaman) ter-resolve`, badDetail.length === 0,
  badDetail.join(', '))

// tanaman BARU tidak ada di peta -> kata kunci nama / default per bentuk
const viaKeyword = resolvePlantDetail({ name: 'Cabe Keriting', category: 'sayuran' })
check('F tanaman baru via kata kunci (cabe -> menggantung)', viaKeyword.fruit === 'hanging',
  JSON.stringify(viaKeyword))
const unknown = resolvePlantDetail({ name: 'Tanaman Misterius 9', category: 'sayuran' })
check('F tanaman tak dikenal -> default per bentuk valid',
  unknown.leaf === 'blade' && unknown.fruit === 'none', JSON.stringify(unknown))

// deterministik: render ulang identik; dua tanaman beda tidak identik
const bayamPanen = buildPlantScene({
  form: resolveGrowthForm({ name: 'Bayam Hijau' }).form,
  stage: 'panen', accent: '#5FA85B', plantName: 'Bayam Hijau',
  detail: resolvePlantDetail({ name: 'Bayam Hijau' }),
})
const bayamUlang = buildPlantScene({
  form: resolveGrowthForm({ name: 'Bayam Hijau' }).form,
  stage: 'panen', accent: '#5FA85B', plantName: 'Bayam Hijau',
  detail: resolvePlantDetail({ name: 'Bayam Hijau' }),
})
check('F render ulang identik (deterministik dari nama)',
  JSON.stringify(bayamPanen.parts) === JSON.stringify(bayamUlang.parts))
const kangkungPanen = buildPlantScene({
  form: resolveGrowthForm({ name: 'Kangkung' }).form,
  stage: 'panen', accent: '#4E9B4C', plantName: 'Kangkung',
  detail: resolvePlantDetail({ name: 'Kangkung' }),
})
check('F tanaman beda (sama growth form) tidak identik',
  JSON.stringify(bayamPanen.parts) !== JSON.stringify(kangkungPanen.parts))

// pot identik di semua tahap untuk tanaman yang sama
const potOf = (name: string, stage: (typeof GROWTH_STAGES)[number]): string => {
  const spec = resolveGrowthForm({ name })
  return JSON.stringify(buildPlantScene({
    form: spec.form, stage, accent: spec.accent, plantName: name,
    detail: resolvePlantDetail({ name }),
  }).parts.slice(-6)) // potParts() selalu 6 bagian & selalu terakhir
}
const pots = GROWTH_STAGES.map(st => potOf('Tomat', st))
check('F pot identik di semua tahap (kamera/skala konsisten)',
  pots.every(p => p === pots[0]))

// scene nama+detail tetap valid, di dalam viewBox, dan tidak meledak jumlah part-nya
const sampleNames = [
  'Cabai Rawit', 'Semangka', 'Wortel', 'Nanas', 'Lavender',
  'Pisang Cavendish', 'Jamur Tiram', 'Strawberry',
]
const numRe = /-?\d+(?:\.\d+)?/g
const sceneProblems: string[] = []
let maxParts = 0
for (const name of sampleNames) {
  const spec = resolveGrowthForm({ name })
  const detail = resolvePlantDetail({ name })
  for (const stage of GROWTH_STAGES) {
    try {
      const sc = buildPlantScene({
        form: spec.form, stage, accent: spec.accent, plantName: name, detail,
      })
      const flat = JSON.stringify(sc.parts)
      if (!sc.parts.length) sceneProblems.push(`${name}/${stage}: kosong`)
      if (flat.includes('NaN') || flat.includes('undefined')) sceneProblems.push(`${name}/${stage}: nilai rusak`)
      if (sc.parts.length > 400) sceneProblems.push(`${name}/${stage}: ${sc.parts.length} part`)
      maxParts = Math.max(maxParts, sc.parts.length)
      // setiap angka koordinat tetap di dalam kanvas (margin 20px)
      for (const part of sc.parts) {
        const nums = part.kind === 'path'
          ? (part.d.match(numRe) || []).map(Number)
          : part.kind === 'line'
            ? [part.x1, part.y1, part.x2, part.y2]
            : [part.cx, part.cy, 'r' in part ? part.r : part.rx, 'r' in part ? part.r : part.ry]
        for (const n of nums) {
          if (!Number.isFinite(n) || n < -20 || n > VIEWBOX.h + 20) {
            sceneProblems.push(`${name}/${stage}: koordinat di luar kanvas (${n})`)
          }
        }
      }
    } catch (e: any) {
      sceneProblems.push(`${name}/${stage}: ${e?.message}`)
    }
  }
}
check(`F scene nama+detail valid (${sampleNames.length} tanaman x ${GROWTH_STAGES.length} tahap)`,
  sceneProblems.length === 0,
  `${sceneProblems.slice(0, 3).join('; ')} | max part: ${maxParts}`)

// ilustrasi tetap murni kode: tanpa Math.random & tanpa aset gambar baru
const src = readFileSync(new URL('../utils/plantIllustration.ts', import.meta.url), 'utf8')
check('F generator tanpa Math.random (render deterministik)',
  !/\bMath\.random\s*\(/.test(src))
check('F generator tidak menyentuh path aset gambar',
  !src.includes('/images/') && !src.includes('.png') && !src.includes('.webp'))

console.log(`\nRINGKASAN: ${pass} PASS, ${fail} FAIL`)
process.exit(fail ? 1 : 0)

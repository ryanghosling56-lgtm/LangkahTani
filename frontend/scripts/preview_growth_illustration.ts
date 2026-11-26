/**
 * [T30] Contact sheet ilustrasi parametrik (QC visual, bukan bagian CI)
 * Jalankan:
 *   node --experimental-strip-types frontend/scripts/preview_growth_illustration.ts
 *
 * Tujuan: melihat sekaligus evolusi satu tanaman antar tahap + variasi
 * antar spesies TANPA membuka aplikasi. Output:
 *   %TEMP%/t30_sheet.svg   (selalu)
 *   %TEMP%/t30_sheet.png   (bila modul `sharp` tersedia)
 *
 * Catatan: skrip ini HANYA merender ulang fungsi murni `buildPlantScene`.
 * Tidak ada request jaringan, tidak ada data user, tidak mengubah state.
 */
import { writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import {
  GROWTH_STAGES,
  STAGE_LABEL,
  resolveGrowthForm,
  resolvePlantDetail,
} from '../utils/plantPhases.ts'
import type { GrowthStage } from '../utils/plantPhases.ts'
import { buildPlantScene } from '../utils/plantIllustration.ts'
import type { Part } from '../utils/plantIllustration.ts'

function attrs(obj: Record<string, string | number | undefined>): string {
  return Object.entries(obj)
    .filter(([, v]) => v !== undefined)
    .map(([k, v]) => `${k}="${v}"`)
    .join(' ')
}

/** Sama persis dengan template <PlantStageIllustration>. */
function partToSvg(p: Part): string {
  if (p.kind === 'path') {
    return `<path ${attrs({
      d: p.d, fill: p.fill ?? 'none', stroke: p.stroke ?? 'none',
      'stroke-width': p.sw ?? 0, opacity: p.opacity ?? 1,
      'stroke-linecap': 'round', 'stroke-linejoin': 'round',
    })}/>`
  }
  if (p.kind === 'ellipse') {
    return `<ellipse ${attrs({
      cx: p.cx, cy: p.cy, rx: p.rx, ry: p.ry,
      fill: p.fill ?? 'none', stroke: p.stroke ?? 'none',
      'stroke-width': p.sw ?? 0, opacity: p.opacity ?? 1,
      transform: p.rotate ? `rotate(${p.rotate} ${p.cx} ${p.cy})` : undefined,
    })}/>`
  }
  if (p.kind === 'circle') {
    return `<circle ${attrs({
      cx: p.cx, cy: p.cy, r: p.r,
      fill: p.fill ?? 'none', stroke: p.stroke ?? 'none',
      'stroke-width': p.sw ?? 0, opacity: p.opacity ?? 1,
    })}/>`
  }
  return `<line ${attrs({
    x1: p.x1, y1: p.y1, x2: p.x2, y2: p.y2,
    stroke: p.stroke, 'stroke-width': p.sw ?? 2, opacity: p.opacity ?? 1,
    'stroke-linecap': 'round',
  })}/>`
}

const cells: Array<{ plant: string; stage: GrowthStage }> = []
// 1) evolusi satu tanaman penuh (konsistensi pot/sudut antar tahap)
for (const stage of GROWTH_STAGES) cells.push({ plant: 'Tomat', stage })
// 2) variasi antar spesies pada tahap panen
for (const plant of [
  'Cabai Rawit', 'Wortel', 'Semangka', 'Nanas', 'Mawar Merah', 'Lavender',
  'Strawberry', 'Jamur Tiram', 'Bawang Merah', 'Pisang Cavendish', 'Mentimun',
  'Terong Ungu', 'Melon', 'Jahe', 'Lidah Buaya',
  'Bayam Hijau', 'Kol', 'Brokoli', 'Serai', 'Daun Bawang',
]) cells.push({ plant, stage: 'panen' })

const COLS = 5
const CELL_W = 200
const CELL_H = 262
const rows = Math.ceil(cells.length / COLS)
const sheetW = COLS * CELL_W
const sheetH = rows * CELL_H

const body = cells.map((c, i) => {
  const spec = resolveGrowthForm({ name: c.plant })
  const scene = buildPlantScene({
    form: spec.form,
    stage: c.stage,
    accent: spec.accent,
    plantName: c.plant,
    detail: resolvePlantDetail({ name: c.plant }),
  })
  const x = (i % COLS) * CELL_W
  const y = Math.floor(i / COLS) * CELL_H
  return [
    `<g transform="translate(${x} ${y})">`,
    `<rect x="4" y="4" width="${CELL_W - 8}" height="${CELL_H - 8}" rx="12" fill="#F7FAF6" stroke="#DDE8DC"/>`,
    `<svg x="0" y="18" width="${CELL_W}" height="${CELL_H - 44}" viewBox="0 0 200 240">`,
    ...scene.parts.map(partToSvg),
    `</svg>`,
    `<text x="${CELL_W / 2}" y="${CELL_H - 14}" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#2E5D30">`
      + `${c.plant} - ${STAGE_LABEL[c.stage]}</text>`,
    `</g>`,
  ].join('')
}).join('')

const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${sheetW}" height="${sheetH}" `
  + `viewBox="0 0 ${sheetW} ${sheetH}"><rect width="${sheetW}" height="${sheetH}" fill="#FFFFFF"/>${body}</svg>`

const svgPath = join(tmpdir(), 't30_sheet.svg')
writeFileSync(svgPath, svg, 'utf8')
console.log(`SVG: ${svgPath} (${cells.length} sel)`)
try {
  const sharp = (await import('sharp')).default
  const pngPath = join(tmpdir(), 't30_sheet.png')
  await sharp(Buffer.from(svg)).png().toFile(pngPath)
  console.log(`PNG: ${pngPath}`)
} catch (e: any) {
  console.log(`PNG dilewati (sharp tidak tersedia): ${e?.message}`)
}

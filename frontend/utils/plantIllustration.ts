/**
 * LangkahTani - Generator Ilustrasi Tanaman (parametrik)
 * =====================================================
 * Menghasilkan bentuk SVG (path/ellipse/circle/line) untuk satu kombinasi
 * `growth form x tahap visual`. Semua objek digambar di dalam satu kanvas
 * yang sama, dengan pot, sudut kamera, skala, dan palet warna yang IDENTIK
 * untuk semua tanaman dan semua tahap - supaya pergantian tahap terasa
 * sebagai "tanaman yang sama tumbuh", bukan "ganti gambar".
 *
 * Aturan yang dijaga di file ini:
 *  - Ilustrasi hanya mewakili PERUBAHAN VISUAL antar tahap. Ilustrasi
 *    tidak pernah dipakai sebagai bukti kondisi biologis tanaman; itu
 *    urusan label & teks yang menyertainya.
 *  - Bentuk (growth form) mengikuti jenis tanaman, sehingga buah hanya
 *    muncul pada tanaman berbuah.
 *  - Tanpa aset eksternal: fallback parametrik selalu tersedia, jadi tidak
 *    pernah ada permintaan gambar yang gagal (404).
 */

import type { GrowthForm, GrowthStage, LeafKind, MarkKind, BloomKind, PlantDetailSpec } from './plantPhases'
// Impor nilai ber-ekstensi .ts: skrip uji Node (type stripping) tidak
// me-resolve impor tanpa ekstensi; tsconfig sudah allowImportingTsExtensions.
import { defaultPlantDetail } from './plantPhases.ts'

export const VIEWBOX = { w: 200, h: 240 }

/** Garis tanah (permukaan tanah di dalam pot). */
const SOIL_Y = 182
/** Tinggi maksimum tanaman yang boleh dipakai di dalam kanvas. */
const MAX_PLANT_H = 158

export const ILLUSTRATION_PALETTE = {
  potBody: '#C98A5B',
  potRim: '#B0743F',
  potShade: '#A96B3A',
  soil: '#5C4433',
  soilDark: '#4A3628',
  stem: '#4C8B46',
  stemDark: '#3B7038',
  leaf: '#5FA85B',
  leafDark: '#3F7A3C',
  leafLight: '#8CCB84',
  outline: '#2E5D30',
  shadow: 'rgba(46, 93, 48, 0.10)',
}

type Tone = 'dark' | 'mid' | 'light'

export type Part =
  | { kind: 'path'; d: string; fill?: string; stroke?: string; sw?: number; opacity?: number }
  | { kind: 'ellipse'; cx: number; cy: number; rx: number; ry: number; fill?: string; rotate?: number; stroke?: string; sw?: number; opacity?: number }
  | { kind: 'circle'; cx: number; cy: number; r: number; fill?: string; stroke?: string; sw?: number; opacity?: number }
  | { kind: 'line'; x1: number; y1: number; x2: number; y2: number; stroke: string; sw?: number; opacity?: number }

/** Seberapa "grown" tanaman pada tiap tahap (0..1). */
const STAGE_GROWTH: Record<GrowthStage, number> = {
  semai: 0.14,
  vegetatif: 0.48,
  berbunga: 0.76,
  pra_panen: 0.92,
  panen: 1,
}

const lerp = (a: number, b: number, t: number) => a + (b - a) * t
const count = (n: number, min = 0) => Math.max(min, Math.round(n))

/**
 * Hash deterministik (FNV-1a) dari nama tanaman -> seed variasi ilustrasi.
 * Karena hash-nya murni dari nama: tanaman yang SAMA selalu tampil sama di
 * semua render/refresh, sedangkan dua tanaman berbeda (walau growth form
 * sama) tidak terlihat seperti salinan.
 */
function hashSeed(text: string): number {
  let h = 2166136261
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

/** RNG kecil (mulberry32): deterministik, tanpa Math.random di mana pun. */
function makeRng(seed: number): () => number {
  let a = (seed || 1) >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** Perubahan kecil terkontrol dalam rentang [-amp, +amp]. */
function jitter(rng: () => number, amp: number): number {
  return (rng() * 2 - 1) * amp
}

function leafFill(tone: Tone): string {
  if (tone === 'dark') return ILLUSTRATION_PALETTE.leafDark
  if (tone === 'light') return ILLUSTRATION_PALETTE.leafLight
  return ILLUSTRATION_PALETTE.leaf
}

// =====================
// Pot (SELALU sama untuk semua bentuk & tahap)
// =====================
function potParts(): Part[] {
  const P = ILLUSTRATION_PALETTE
  return [
    { kind: 'ellipse', cx: 100, cy: 232, rx: 40, ry: 6, fill: P.shadow },
    { kind: 'path', d: 'M64 188 H136 L126 226 A4 4 0 0 1 122 230 H78 A4 4 0 0 1 74 226 Z', fill: P.potBody },
    // sisi kanan sedikit gelap -> pencahayaan konsisten dari kiri
    { kind: 'path', d: 'M118 188 H136 L126 226 A4 4 0 0 1 122 230 H112 Z', fill: P.potShade, opacity: 0.55 },
    { kind: 'path', d: 'M58 180 H142 A4 4 0 0 1 146 184 V190 A4 4 0 0 1 142 194 H58 A4 4 0 0 1 54 190 V184 A4 4 0 0 1 58 180 Z', fill: P.potRim },
    { kind: 'ellipse', cx: 100, cy: 186, rx: 42, ry: 5, fill: P.soil },
    { kind: 'ellipse', cx: 100, cy: 186.5, rx: 34, ry: 3.4, fill: P.soilDark, opacity: 0.45 },
  ]
}

// =====================
// Helper bentuk
// =====================
interface LeafOpts {
  x: number
  y: number
  len: number
  angle: number
  tone?: Tone
  /** Varian bentuk daun per spesies (default bilah runcing). */
  shape?: LeafKind
}

/**
 * Daun berbentuk bilah(runcing), bukan elips.
 * `angle` = arah tumbuh: 0 = ke atas, positif = ke kanan (derajat).
 * Empat varian: blade (runcing), broad (lebar), needle (lidi), serrated
 * (bergerigi) - semuanya path murni, tanpa aset.
 */
function leafBlade({ x, y, len, angle, tone = 'mid', shape = 'blade' }: LeafOpts): Part {
  const rad = (angle * Math.PI) / 180
  const dx = Math.sin(rad)
  const dy = -Math.cos(rad)
  const px = -dy
  const py = dx
  const tipX = x + dx * len
  const tipY = y + dy * len
  let d: string

  if (shape === 'serrated') {
    // tepi bergerigi: beberapa segmen kecil di sepanjang kedua sisi
    const w = Math.max(2, len * 0.3)
    const steps = 4
    const pt = (t: number, off: number): string =>
      `${round(x + dx * len * t + px * off)} ${round(y + dy * len * t + py * off)}`
    const edge: string[] = []
    for (let i = 1; i <= steps; i++) {
      const t = i / steps
      const prof = Math.pow(Math.sin(t * Math.PI), 0.7)
      const zig = i < steps && i % 2 === 0 ? 0.22 : 0
      edge.push(`L${pt(t, w * prof * (1 - zig))}`)
    }
    const back: string[] = []
    for (let i = steps - 1; i >= 1; i--) {
      const t = i / steps
      const prof = Math.pow(Math.sin(t * Math.PI), 0.7)
      const zig = i % 2 === 1 ? 0.22 : 0
      back.push(`L${pt(t, -w * prof * (1 - zig))}`)
    }
    d = [`M${round(x)} ${round(y)}`, ...edge, ...back, 'Z'].join(' ')
  } else {
    const w = shape === 'needle' ? Math.max(1.2, len * 0.11)
      : shape === 'broad' ? Math.max(3, len * 0.44)
        : Math.max(2, len * 0.3)
    const midAt = shape === 'broad' ? 0.5 : 0.45
    const midX = x + dx * len * midAt
    const midY = y + dy * len * midAt
    d = [
      `M${round(x)} ${round(y)}`,
      `Q${round(midX + px * w)} ${round(midY + py * w)} ${round(tipX)} ${round(tipY)}`,
      `Q${round(midX - px * w * 0.72)} ${round(midY - py * w * 0.72)} ${round(x)} ${round(y)}`,
      'Z',
    ].join(' ')
  }
  return { kind: 'path', d, fill: leafFill(tone), stroke: ILLUSTRATION_PALETTE.outline, sw: 0.9, opacity: 0.5 }
}

function round(n: number): number {
  return Math.round(n * 10) / 10
}

function stemParts(x: number, yTop: number, yBottom: number, sway = 0, sw = 3): Part[] {
  const midY = (yTop + yBottom) / 2
  return [{
    kind: 'path',
    d: `M${round(x)} ${round(yBottom)} C ${round(x + sway * 0.4)} ${round(midY)}, ${round(x + sway)} ${round(midY)}, ${round(x + sway)} ${round(yTop)}`,
    stroke: ILLUSTRATION_PALETTE.stem,
    sw,
    fill: 'none',
  }]
}

function berry(x: number, y: number, r: number, fill: string): Part[] {
  return [
    { kind: 'circle', cx: round(x), cy: round(y), r: round(r), fill },
    { kind: 'circle', cx: round(x - r * 0.32), cy: round(y - r * 0.34), r: round(r * 0.26), fill: '#FFFFFF', opacity: 0.28 },
  ]
}

/** Buah elongasi (cabai, terong, mentimun) yang menggantung dari (x, y). */
function hangingFruit(x: number, y: number, len: number, wide: number, fill: string): Part[] {
  const bottom = y + len
  const d = [
    `M${round(x)} ${round(y)}`,
    `C ${round(x + wide)} ${round(y + len * 0.28)}, ${round(x + wide * 0.9)} ${round(bottom - 2)}, ${round(x)} ${round(bottom)}`,
    `C ${round(x - wide * 0.9)} ${round(bottom - 2)}, ${round(x - wide)} ${round(y + len * 0.28)}, ${round(x)} ${round(y)}`,
    'Z',
  ].join(' ')
  return [
    { kind: 'line', x1: round(x), y1: round(y - 3), x2: round(x), y2: round(y), stroke: ILLUSTRATION_PALETTE.stemDark, sw: 1.6 },
    { kind: 'path', d, fill, stroke: ILLUSTRATION_PALETTE.outline, sw: 0.8, opacity: 0.8 },
    { kind: 'ellipse', cx: round(x - wide * 0.35), cy: round(y + len * 0.35), rx: round(wide * 0.2), ry: round(len * 0.22), fill: '#FFFFFF', opacity: 0.2 },
  ]
}

/** Buah bulat menempel di ranting (tomat, jambu, mangga). */
function roundFruit(x: number, y: number, r: number, fill: string): Part[] {
  return [
    { kind: 'ellipse', cx: round(x), cy: round(y), rx: round(r), ry: round(r * 0.92), fill, stroke: ILLUSTRATION_PALETTE.outline, sw: 0.8, opacity: 0.85 },
    { kind: 'ellipse', cx: round(x - r * 0.3), cy: round(y - r * 0.34), rx: round(r * 0.24), ry: round(r * 0.18), fill: '#FFFFFF', opacity: 0.26 },
  ]
}

/** Bunga 5 kelopak. */
function blossom(x: number, y: number, r: number, fill: string): Part[] {
  const parts: Part[] = []
  for (let i = 0; i < 5; i++) {
    const a = (i * 72 - 90) * (Math.PI / 180)
    parts.push({
      kind: 'ellipse',
      cx: round(x + Math.cos(a) * r * 0.62),
      cy: round(y + Math.sin(a) * r * 0.62),
      rx: round(r * 0.5),
      ry: round(r * 0.5),
      fill,
      stroke: ILLUSTRATION_PALETTE.outline,
      sw: 0.7,
      opacity: 0.85,
    })
  }
  parts.push({ kind: 'circle', cx: round(x), cy: round(y), r: round(r * 0.34), fill: '#E8C15A' })
  return parts
}

/** Bintik/bercak kecil tersebar di dalam lingkaran (jeruk, jamur, lidah buaya). */
function speckles(
  cx: number, cy: number, r: number, n: number,
  rng: () => number, color: string,
): Part[] {
  const parts: Part[] = []
  for (let i = 0; i < n; i++) {
    const a = rng() * Math.PI * 2
    const dist = Math.sqrt(rng()) * r * 0.7
    parts.push({
      kind: 'circle',
      cx: round(cx + Math.cos(a) * dist),
      cy: round(cy + Math.sin(a) * dist),
      r: round(Math.max(0.6, r * 0.09)),
      fill: color,
      opacity: 0.5,
    })
  }
  return parts
}

/** Buah bulat bermotif garis (semangka). */
function stripedFruit(x: number, y: number, r: number, fill: string): Part[] {
  const parts = roundFruit(x, y, r, fill)
  for (const f of [-0.5, -0.17, 0.17, 0.5]) {
    const dx = f * r
    const hh = Math.sqrt(Math.max(0, r * r - dx * dx)) * 0.9
    parts.push({
      kind: 'path',
      d: `M${round(x + dx)} ${round(y - hh)} Q ${round(x + dx + r * 0.14)} ${round(y)} ${round(x + dx)} ${round(y + hh)}`,
      stroke: '#2F6B33',
      sw: Math.max(1, r * 0.14),
      fill: 'none',
      opacity: 0.65,
    })
  }
  return parts
}

/** Buah bulat bermotif jaring (melon). */
function nettedFruit(x: number, y: number, r: number, fill: string): Part[] {
  const parts = roundFruit(x, y, r, fill)
  for (const f of [-0.45, 0, 0.45]) {
    const dv = f * r
    const hv = Math.sqrt(Math.max(0, r * r - dv * dv)) * 0.85
    parts.push({
      kind: 'line',
      x1: round(x + dv), y1: round(y - hv),
      x2: round(x + dv), y2: round(y + hv),
      stroke: '#F2E9C9', sw: 1, opacity: 0.55,
    })
    parts.push({
      kind: 'line',
      x1: round(x - hv), y1: round(y + dv),
      x2: round(x + hv), y2: round(y + dv),
      stroke: '#F2E9C9', sw: 1, opacity: 0.55,
    })
  }
  return parts
}

/** Dispatcher motif buah bulat sesuai karakteristik tanaman. */
function fruitBody(
  x: number, y: number, r: number, fill: string,
  marks: MarkKind, rng: () => number,
): Part[] {
  if (marks === 'stripes') return stripedFruit(x, y, r, fill)
  if (marks === 'net') return nettedFruit(x, y, r, fill)
  const parts = roundFruit(x, y, r, fill)
  if (marks === 'spots') parts.push(...speckles(x, y, r, 4, rng, '#F6E3A0'))
  return parts
}

/** Mahkota umbi wortel yang menonjol di atas garis tanah. */
function carrotCrown(g: number): Part[] {
  const w = 4 + 3 * g
  const h = 8 + 8 * g
  const topY = SOIL_Y - 1 - h
  return [
    {
      kind: 'path',
      d: `M${round(100 - w)} ${SOIL_Y - 1} L${round(100 + w)} ${SOIL_Y - 1} `
        + `L${round(100 + w * 0.45)} ${round(topY)} L${round(100 - w * 0.45)} ${round(topY)} Z`,
      fill: '#E08236',
      stroke: '#B8641F',
      sw: 1,
      opacity: 0.95,
    },
    {
      kind: 'line',
      x1: round(100 - w * 0.55), y1: round(SOIL_Y - 4),
      x2: round(100 + w * 0.55), y2: round(SOIL_Y - 4),
      stroke: '#B8641F', sw: 0.8, opacity: 0.5,
    },
  ]
}

/** Gugusan rimpang (jahe/kunyit/dll) di permukaan tanah. */
function rhizomeLumps(g: number, accent: string): Part[] {
  const parts: Part[] = []
  const n = g >= 0.7 ? 3 : 2
  for (let i = 0; i < n; i++) {
    const off = (i - (n - 1) / 2) * (9 + 2 * g)
    const rx = 5 + 2.5 * g
    parts.push({
      kind: 'ellipse',
      cx: round(100 + off),
      cy: round(SOIL_Y - 3 - (i % 2) * 2),
      rx: round(rx),
      ry: round(rx * 0.6),
      fill: accent,
      stroke: '#8A6A4A',
      sw: 0.9,
      opacity: 0.92,
    })
  }
  return parts
}

/** Nanas: badan bermotif sisik + mahkota daun, di atas tangkai pendek. */
function pineapple(x: number, y: number, g: number, accent: string): Part[] {
  const rx = 7 + 4 * g
  const ry = 10 + 6 * g
  const parts: Part[] = [
    { kind: 'line', x1: round(x), y1: SOIL_Y - 4, x2: round(x), y2: round(y + ry * 0.9), stroke: ILLUSTRATION_PALETTE.stem, sw: 2.4 },
    { kind: 'ellipse', cx: round(x), cy: round(y), rx: round(rx), ry: round(ry), fill: accent, stroke: '#9A7B24', sw: 1, opacity: 0.95 },
    { kind: 'ellipse', cx: round(x - rx * 0.3), cy: round(y - ry * 0.3), rx: round(rx * 0.22), ry: round(ry * 0.2), fill: '#FFFFFF', opacity: 0.22 },
  ]
  // motif sisik (silang)
  for (const dir of [-1, 1]) {
    for (const f of [-0.45, 0.05, 0.55]) {
      parts.push({
        kind: 'path',
        d: `M${round(x - rx * 0.82)} ${round(y + f * ry)} `
          + `L${round(x + rx * 0.82)} ${round(y + f * ry + dir * ry * 0.5)}`,
        stroke: '#8F7322', sw: 0.8, fill: 'none', opacity: 0.5,
      })
    }
  }
  // mahkota daun di puncak buah
  for (const a of [-28, -10, 8, 26]) {
    parts.push(leafBlade({ x, y: round(y - ry * 0.9), len: 9 + 5 * g, angle: a, tone: 'mid', shape: 'needle' }))
  }
  return parts
}

/** Bunga majemuk kecil memanjang (lavender). */
function bloomSpike(x: number, yBase: number, h: number, fill: string, rng: () => number): Part[] {
  const parts: Part[] = []
  const n = count(4 + h / 7, 4)
  for (let i = 0; i < n; i++) {
    const t = n === 1 ? 0.5 : i / (n - 1)
    parts.push({
      kind: 'ellipse',
      cx: round(x + (i % 2 === 0 ? -1 : 1) * (1.6 + jitter(rng, 0.6))),
      cy: round(yBase - t * h),
      rx: 2.4,
      ry: 2,
      fill,
      stroke: ILLUSTRATION_PALETTE.outline,
      sw: 0.5,
      opacity: 0.9,
    })
  }
  return parts
}

/** Bunga mawar: kelopak bertumpuk + pusat kuncup. */
function bloomRose(x: number, y: number, r: number, fill: string): Part[] {
  const parts: Part[] = []
  for (let i = 0; i < 5; i++) {
    const a = ((i * 72 + 36) * Math.PI) / 180
    parts.push({
      kind: 'ellipse',
      cx: round(x + Math.cos(a) * r * 0.55),
      cy: round(y + Math.sin(a) * r * 0.55),
      rx: round(r * 0.55),
      ry: round(r * 0.45),
      fill,
      stroke: ILLUSTRATION_PALETTE.outline,
      sw: 0.6,
      opacity: 0.85,
    })
  }
  parts.push({ kind: 'circle', cx: round(x), cy: round(y), r: round(r * 0.42), fill, stroke: ILLUSTRATION_PALETTE.outline, sw: 0.6, opacity: 0.95 })
  parts.push({ kind: 'circle', cx: round(x), cy: round(y), r: round(r * 0.18), fill: '#FFFFFF', opacity: 0.28 })
  return parts
}

// =====================
// Perender per growth form
// =====================
interface Scene {
  /** 0..1 tingkat pertumbuhan */
  g: number
  /** tinggi tanaman (px) */
  h: number
  /** y ujung tanaman (perkiraan tinggi maksimum kanvas) */
  top: number
  /** warna aksen (buah/bunga) */
  accent: string
  /** karakteristik visual per tanaman (daun/buah/motif/bunga) */
  detail: PlantDetailSpec
  /** RNG deterministik per nama tanaman (bukan Math.random) */
  rng: () => number
}

function leafy(s: Scene): Part[] {
  const { g, accent, detail, rng } = s
  const parts: Part[] = []
  const leaves = count(2 + 7 * g + jitter(rng, 1.1), 2)
  const lenBase = (10 + 12 * g) * (1 + jitter(rng, 0.12))
  const stemH = Math.max(10, s.h * 0.55)
  const apex = SOIL_Y - stemH

  parts.push(...stemParts(100, apex, SOIL_Y + 2, jitter(rng, 3), 2.6 + 1.4 * g))

  for (let i = 0; i < leaves; i++) {
    const t = leaves === 1 ? 0.5 : i / (leaves - 1)
    const y = SOIL_Y - stemH * t
    const side = i % 2 === 0 ? -1 : 1
    const size = lenBase * lerp(0.7, 1.15, Math.sin(t * Math.PI))
    parts.push(leafBlade({
      x: 100 + side * 2,
      y,
      len: size,
      angle: side * lerp(58, 34, t) + jitter(rng, 6),
      tone: t > 0.6 ? 'dark' : 'mid',
      shape: detail.leaf,
    }))
    // sebaris daun kecil di pangkal supaya massa tanaman terasa
    if (i < 2 && g > 0.3) {
      parts.push(leafBlade({
        x: 100 - side * 6,
        y: SOIL_Y - 2 - i * 4,
        len: size * 0.7,
        angle: -side * lerp(74, 62, t),
        tone: 'light',
        shape: detail.leaf,
      }))
    }
  }

  // buah rendah khas strawberry: dekat tanah, BUKAN di pucuk
  if (detail.fruit === 'berry_low' && g >= 0.6) {
    const n = count(2 + (g - 0.6) * 6 + jitter(rng, 1), 2)
    for (let i = 0; i < n; i++) {
      const side = i % 2 === 0 ? -1 : 1
      parts.push(...berry(
        100 + side * (10 + (i % 3) * 4),
        SOIL_Y - 6 - (i % 2) * 5,
        3.2 + 1.6 * g,
        accent,
      ))
    }
  }

  // bunga kecil khas tumbuhan daun (basil/mint) - kecil, BUKAN buah;
  // ditempel di sekitar pucuk batang supaya tidak melayang
  if (g >= 0.7) {
    const n = count(1 + (g - 0.7) * 8 + jitter(rng, 1), 1)
    for (let i = 0; i < n; i++) {
      const t = n === 1 ? 0.5 : i / (n - 1)
      parts.push(...blossom(
        100 + (i % 2 === 0 ? -1 : 1) * (6 + 10 * t),
        apex + 6 + t * 18,
        2.6,
        accent,
      ))
    }
  }
  return parts
}

function rosette(s: Scene): Part[] {
  const { g, accent, detail, rng } = s
  const parts: Part[] = []
  const outer = count(6 + 8 * g + jitter(rng, 1), 5)
  const lenBase = (12 + 20 * g) * (1 + jitter(rng, 0.1))
  /** pusat rosette (tempat kuntum/buah) - bukan puncak kanvas */
  const centerY = SOIL_Y - 16 - 8 * g

  parts.push({
    kind: 'ellipse', cx: 100, cy: SOIL_Y - 2,
    rx: round(8 + 6 * g), ry: 3.5,
    fill: ILLUSTRATION_PALETTE.stemDark, opacity: 0.35,
  })

  // daun luar membentang hampir mendatar
  for (let i = 0; i < outer; i++) {
    const spread = outer === 1 ? 0.5 : i / (outer - 1)
    const side = i % 2 === 0 ? -1 : 1
    parts.push(leafBlade({
      x: 100 + side * 3,
      y: SOIL_Y - 6,
      len: lenBase * (i % 2 === 0 ? 1.15 : 0.85),
      angle: side * lerp(88, 74, spread) + jitter(rng, 5),
      tone: i % 3 === 0 ? 'light' : 'mid',
      shape: detail.leaf,
    }))
  }

  // daun dalam lebih kecil dan lebih tegak
  const inner = count(3 + 5 * g + jitter(rng, 1), 3)
  for (let i = 0; i < inner; i++) {
    const side = i % 2 === 0 ? -1 : 1
    parts.push(leafBlade({
      x: 100 + side * 2,
      y: SOIL_Y - 8,
      len: lenBase * 0.62,
      angle: side * 26 + jitter(rng, 5),
      tone: 'dark',
      shape: detail.leaf,
    }))
  }

  // kuntum / buah di pusat muncul sejak tahap berbunga
  if (g >= 0.55) {
    if (detail.marks === 'scales' && detail.fruit === 'round') {
      // nanas: buah bersisik di atas tangkai pendek dari pusat rosette
      parts.push(...pineapple(100, centerY + 4, g, accent))
    } else {
      const r = 6 + 4 * (g - 0.55)
      const clusters = count(2 + (g - 0.55) * 6 + jitter(rng, 1), 2)
      for (let i = 0; i < clusters; i++) {
        const a = (i * 360) / clusters + jitter(rng, 12)
        const rad = (a * Math.PI) / 180
        parts.push(...berry(
          100 + Math.cos(rad) * r * 0.7,
          centerY + Math.sin(rad) * r * 0.45,
          r * 0.34,
          i % 2 === 0 ? s.accent : ILLUSTRATION_PALETTE.leafLight,
        ))
      }
    }
  }
  return parts
}

function bushFruit(s: Scene): Part[] {
  const { g, top, accent, detail, rng } = s
  const parts: Part[] = []
  parts.push(...stemParts(100, SOIL_Y - s.h, SOIL_Y + 2, jitter(rng, 3), 2.6 + 2 * g))

  const branches = count(2 + 4 * g + jitter(rng, 1), 2)
  const tips: Array<{ x: number; y: number }> = []
  for (let i = 0; i < branches; i++) {
    const side = i % 2 === 0 ? -1 : 1
    const t = branches === 1 ? 0.5 : 0.25 + (i / (branches - 1)) * 0.6
    const y = SOIL_Y - s.h * t
    const len = 14 + 20 * g + jitter(rng, 4)
    const tipX = 100 + side * len
    const tipY = y - 6 - 10 * g
    parts.push({
      kind: 'path',
      d: `M100 ${round(y)} Q ${round(100 + side * len * 0.5)} ${round(y - 4)}, ${round(tipX)} ${round(tipY)}`,
      stroke: ILLUSTRATION_PALETTE.stem,
      sw: 2,
      fill: 'none',
    })
    tips.push({ x: tipX, y: tipY })
    parts.push(leafBlade({ x: tipX, y: tipY, len: 10 + 10 * g, angle: side * 62 + jitter(rng, 6), tone: 'mid', shape: detail.leaf }))
  }

  // daun di batang utama
  const mainLeaves = count(3 + 5 * g + jitter(rng, 1), 3)
  for (let i = 0; i < mainLeaves; i++) {
    const side = i % 2 === 0 ? -1 : 1
    const t = mainLeaves === 1 ? 0.5 : 0.15 + (i / (mainLeaves - 1)) * 0.7
    parts.push(leafBlade({
      x: 100 + side * 2,
      y: SOIL_Y - s.h * t,
      len: 9 + 13 * g,
      angle: side * lerp(64, 40, t) + jitter(rng, 6),
      tone: t > 0.5 ? 'dark' : 'mid',
      shape: detail.leaf,
    }))
  }

  // daun pucuk
  parts.push(leafBlade({ x: 102, y: top, len: 8 + 10 * g, angle: 8, tone: 'light', shape: detail.leaf }))

  // buah sejak tahap berbunga - wujud mengikuti karakteristik tanaman
  if (g >= 0.6) {
    const n = count(1 + (g - 0.6) * 9 + jitter(rng, 1), 1)
    for (let i = 0; i < n; i++) {
      const tip = tips[i % tips.length]
      const x = tip.x + (i % 2 === 0 ? -3 : 3)
      const y = tip.y + 4 + (i % 3) * 5
      if (detail.fruit === 'round') {
        // tomat: buah bulat menempel dekat ujung ranting
        parts.push({ kind: 'line', x1: round(tip.x), y1: round(tip.y), x2: round(x), y2: round(y - 2), stroke: ILLUSTRATION_PALETTE.stemDark, sw: 1.4 })
        parts.push(...fruitBody(x, y, 4.5 + 3.5 * g, accent, detail.marks, rng))
      } else if (detail.fruit === 'oval') {
        // terong: buah lonjong lebih besar menggantung
        parts.push(...hangingFruit(x, y, 16 + 14 * g, 5.5 + 3 * g, accent))
      } else {
        parts.push(...hangingFruit(x, y, 12 + 16 * g, 4 + 2.4 * g, accent))
      }
    }
  }
  return parts
}

function vine(s: Scene): Part[] {
  const { g, top, accent, detail, rng } = s
  const parts: Part[] = []
  const stakeH = Math.max(24, s.h * 0.92)
  // semangka/melon: buah besar bulat diletakkan di media tanam
  const groundFruit = detail.fruit === 'round'
    && (detail.marks === 'stripes' || detail.marks === 'net')

  // ajir (penyangga) muncul sejak fase vegetatif
  if (g > 0.3) {
    parts.push({ kind: 'line', x1: 100, y1: round(SOIL_Y - stakeH), x2: 100, y2: SOIL_Y + 2, stroke: '#A9814F', sw: 2.4 })
  }

  // batang melilit, makin panjang seiring pertumbuhan
  const turns = 1.6 + 1.8 * g + jitter(rng, 0.15)
  const steps = 26
  const amp = 9 + 9 * g
  let d = `M100 ${SOIL_Y + 2}`
  for (let i = 1; i <= steps; i++) {
    const t = i / steps
    const y = SOIL_Y + 2 - (s.h + 2) * t
    const x = 100 + Math.sin(t * Math.PI * 2 * turns) * amp
    d += ` L${round(x)} ${round(y)}`
  }
  parts.push({ kind: 'path', d, stroke: ILLUSTRATION_PALETTE.stem, sw: 2.6 + 1.4 * g, fill: 'none' })

  // daun besar menutupi batang
  const leaves = count(2 + 7 * g + jitter(rng, 1.1), 2)
  for (let i = 0; i < leaves; i++) {
    const t = (i + 0.6) / (leaves + 0.2)
    const y = SOIL_Y - s.h * t
    const side = Math.sin(t * Math.PI * 2 * turns) >= 0 ? 1 : -1
    parts.push(leafBlade({
      x: 100 + side * amp * 0.8,
      y,
      len: (12 + 16 * g) * (1 + jitter(rng, 0.1)),
      angle: side * lerp(72, 40, t) + jitter(rng, 6),
      tone: i % 3 === 0 ? 'light' : 'mid',
      shape: detail.leaf,
    }))
  }
  parts.push(leafBlade({ x: 100, y: top, len: 9 + 10 * g, angle: 4, tone: 'dark', shape: detail.leaf }))

  if (g >= 0.6) {
    if (groundFruit) {
      // buah besar setengah tertimbun di media + sulur menuju buah
      const r = 9 + 5 * g
      const x = 100 + 16 + jitter(rng, 2)
      const y = SOIL_Y - r * 0.6
      parts.push({
        kind: 'line',
        x1: 100, y1: SOIL_Y - 4,
        x2: round(x - r * 0.6), y2: round(y + r * 0.3),
        stroke: ILLUSTRATION_PALETTE.stem, sw: 1.6,
      })
      parts.push(...fruitBody(x, y, r, accent, detail.marks, rng))
    } else {
      const n = count(1 + (g - 0.6) * 7 + jitter(rng, 1), 1)
      for (let i = 0; i < n; i++) {
        const t = 0.3 + (i / Math.max(1, n)) * 0.6
        const side = i % 2 === 0 ? -1 : 1
        const oval = detail.fruit === 'oval'
        parts.push(...hangingFruit(
          100 + side * amp * 0.75,
          SOIL_Y - s.h * t,
          oval ? 16 + 15 * g : 13 + 15 * g,
          oval ? 5 + 3 * g : 6.5 + 3.5 * g,
          accent,
        ))
      }
    }
  }
  return parts
}

function rootForm(s: Scene): Part[] {
  const { g, accent, detail, rng } = s
  const parts: Part[] = []
  const isCarrot = detail.fruit === 'carrot'
  const isBulb = detail.fruit === 'bulb'
  const isRhizome = detail.fruit === 'rhizome'

  if (isCarrot) {
    // umbi wortel menonjol di atas garis tanah (bukan buah di pucuk)
    parts.push(...carrotCrown(g))
  } else {
    // rizom/bulb di pangkal - makin jelas saat pertumbuhan
    const bulbW = 7 + 9 * g
    const bulbH = 5 + 8 * g
    const moundFill = isBulb || isRhizome ? accent : '#D9BE8C'
    const moundStroke = isBulb || isRhizome ? '#8A6A4A' : '#A88B5C'
    parts.push({
      kind: 'path',
      d: `M${round(100 - bulbW)} ${SOIL_Y} Q100 ${round(SOIL_Y - bulbH * 1.5)}, ${round(100 + bulbW)} ${SOIL_Y} Z`,
      fill: moundFill,
      stroke: moundStroke,
      sw: 1,
    })
    if (g > 0.45) {
      for (let i = -1; i <= 1; i++) {
        parts.push({
          kind: 'path',
          d: `M${round(100 + i * 5)} ${SOIL_Y - 1} q${round(i * 2)} 6, ${round(i * 3)} 11`,
          stroke: isBulb || isRhizome ? '#FFFFFF' : '#C2A87C',
          sw: 1.1,
          fill: 'none',
          opacity: 0.45,
        })
      }
    }
    // gugusan rimpang (jahe/kunyit/dll) di permukaan tanah
    if (isRhizome && g >= 0.5) parts.push(...rhizomeLumps(g, accent))
  }

  // daun tegak dari pangkal (mulai dari puncak umbi bila wortel)
  const baseY = isCarrot ? SOIL_Y - 1 - (8 + 8 * g) : SOIL_Y - 4
  const blades = count(3 + 7 * g + jitter(rng, 1.2), 3)
  for (let i = 0; i < blades; i++) {
    const t = blades === 1 ? 0.5 : i / (blades - 1)
    const side = i % 2 === 0 ? -1 : 1
    const len = (14 + 30 * g) * lerp(0.7, 1.15, Math.sin(0.3 + t * 0.8)) * (1 + jitter(rng, 0.08))
    parts.push(leafBlade({
      x: 100 + side * (2 + 4 * t),
      y: baseY - t * 8 * g,
      len,
      angle: side * lerp(16, 6, t) + jitter(rng, 4),
      tone: i % 3 === 0 ? 'light' : 'mid',
      shape: detail.leaf,
    }))
  }
  const centerLen = 14 + 34 * g
  parts.push(leafBlade({ x: 100, y: baseY, len: centerLen, angle: 0, tone: 'dark', shape: detail.leaf }))
  /** puncak daun paling tinggi - bunga ditempel di sekitar sini */
  const apex = baseY - centerLen

  // bunga di tahap akhir, dekat puncak daun (bukan melayang di kanvas)
  if (g >= 0.7) {
    const n = count(1 + (g - 0.7) * 5 + jitter(rng, 1), 1)
    for (let i = 0; i < n; i++) {
      parts.push(...blossom(
        100 + (i % 2 === 0 ? -1 : 1) * (10 + i * 4),
        apex + 12 + i * 6,
        4.5,
        accent,
      ))
    }
  }
  return parts
}

function flowerForm(s: Scene): Part[] {
  const { g, top, accent, detail, rng } = s
  const parts: Part[] = []
  parts.push(...stemParts(100, SOIL_Y - s.h, SOIL_Y + 2, jitter(rng, 3), 2.4 + 1.6 * g))

  const branches = count(2 + 3 * g + jitter(rng, 1), 2)
  const tips: Array<{ x: number; y: number }> = []
  for (let i = 0; i < branches; i++) {
    const side = i % 2 === 0 ? -1 : 1
    const t = branches === 1 ? 0.6 : 0.35 + (i / (branches - 1)) * 0.5
    const y = SOIL_Y - s.h * t
    const len = 12 + 18 * g + jitter(rng, 4)
    const tipX = 100 + side * len
    const tipY = y - 8
    parts.push({
      kind: 'path',
      d: `M100 ${round(y)} Q ${round(100 + side * len * 0.6)} ${round(y - 6)}, ${round(tipX)} ${round(tipY)}`,
      stroke: ILLUSTRATION_PALETTE.stem,
      sw: 1.8,
      fill: 'none',
    })
    parts.push(leafBlade({ x: tipX, y: tipY + 4, len: 9 + 11 * g, angle: side * 70, tone: 'mid', shape: detail.leaf }))
    tips.push({ x: tipX, y: tipY })
  }

  // daun basal
  const basal = count(3 + 3 * g + jitter(rng, 1), 3)
  for (let i = 0; i < basal; i++) {
    const side = i % 2 === 0 ? -1 : 1
    parts.push(leafBlade({
      x: 100 + side * 2,
      y: SOIL_Y - 2 - (i % 2) * 3,
      len: 8 + 11 * g,
      angle: side * 78,
      tone: 'dark',
      shape: detail.leaf,
    }))
  }

  // bunga muncul sejak tahap berbunga - wujud sesuai jenis tanaman
  if (g >= 0.55) {
    const bloom = detail.bloom
    const n = count(1 + (g - 0.55) * 6 + jitter(rng, 1), 1)
    for (let i = 0; i < n; i++) {
      const tip = tips[i % tips.length]
      if (bloom === 'spike') {
        parts.push(...bloomSpike(tip.x, tip.y + 4, 12 + 12 * g, accent, rng))
      } else if (bloom === 'rose') {
        parts.push(...bloomRose(tip.x, tip.y - 4, 4.5 + 3.5 * g, accent))
      } else {
        parts.push(...blossom(tip.x, tip.y - 2, 5 + 4 * g, accent))
      }
    }
    // bunga utama di pucuk batang
    if (bloom === 'spike') {
      parts.push(...bloomSpike(102, top + 12, 20 + 10 * g, accent, rng))
    } else if (bloom === 'rose') {
      parts.push(...bloomRose(102, top - 2, 5.5 + 4 * g, accent))
    } else {
      parts.push(...blossom(102, top - 2, 5.5 + 5 * g, accent))
    }
  }
  return parts
}

function treeForm(s: Scene): Part[] {
  const { g, accent, detail, rng } = s
  const parts: Part[] = []
  const trunkH = Math.max(18, s.h * 0.42)

  parts.push({
    kind: 'path',
    d: `M${round(96 - 2 * g)} ${SOIL_Y + 2} L${round(104 + 2 * g)} ${SOIL_Y + 2} L${round(102 + g)} ${round(SOIL_Y - trunkH)} L${round(98 - g)} ${round(SOIL_Y - trunkH)} Z`,
    fill: '#8A6A4A',
    stroke: '#6B5039',
    sw: 1,
  })

  const canopyY = SOIL_Y - trunkH
  const spread = 22 + 26 * g
  for (const side of [-1, 1] as const) {
    parts.push({
      kind: 'path',
      d: `M100 ${round(canopyY + 4)} Q ${round(100 + side * spread * 0.5)} ${round(canopyY)}, ${round(100 + side * spread * 0.8)} ${round(canopyY - 8 - 6 * g)}`,
      stroke: '#8A6A4A',
      sw: 2,
      fill: 'none',
    })
  }

  // tajuk: gumpalan daun
  const blobs = count(3 + 5 * g + jitter(rng, 1), 3)
  for (let i = 0; i < blobs; i++) {
    const t = blobs === 1 ? 0.5 : i / (blobs - 1)
    const angle = -160 + t * 140 + jitter(rng, 10)
    const rad = (angle * Math.PI) / 180
    const dist = (16 + 22 * g) * lerp(0.4, 1, Math.sin(t * Math.PI))
    parts.push({
      kind: 'ellipse',
      cx: round(100 + Math.cos(rad) * dist),
      cy: round(canopyY - 6 - 8 * g + Math.sin(rad) * dist * 0.5),
      rx: round((11 + 10 * g) * (i % 2 ? 1.05 : 0.85)),
      ry: round((8 + 8 * g) * (i % 2 ? 0.9 : 1.05)),
      fill: i % 3 === 0 ? ILLUSTRATION_PALETTE.leafLight : i % 2 === 0 ? ILLUSTRATION_PALETTE.leaf : ILLUSTRATION_PALETTE.leafDark,
      stroke: ILLUSTRATION_PALETTE.outline,
      sw: 0.9,
      opacity: 0.7,
    })
  }
  // pucuk tajuk: ditempel tepat di atas gumpalan daun (bukan di puncak
  // kanvas) supaya tidak terpisah/melayang saat tanaman belum penuh
  const apexY = canopyY - 6 - 8 * g - (16 + 22 * g) * 0.55
  parts.push({
    kind: 'ellipse', cx: 100, cy: round(apexY),
    rx: round(9 + 8 * g), ry: round(7 + 6 * g),
    fill: ILLUSTRATION_PALETTE.leaf,
    stroke: ILLUSTRATION_PALETTE.outline, sw: 0.9, opacity: 0.7,
  })

  // buah sejak tahap berbunga - bulat bermotif atau dompet menjuntai
  if (g >= 0.6) {
    const n = count(2 + (g - 0.6) * 10 + jitter(rng, 1), 2)
    for (let i = 0; i < n; i++) {
      if (detail.fruit === 'bunch') {
        // pisang/pepaya: dompet buah menjuntai dekat pangkal tajuk
        const side = i % 2 === 0 ? -1 : 1
        const bx = 100 + side * (5 + (i % 3) * 4)
        const by = canopyY + 4 + (i % 3) * 4
        parts.push(...hangingFruit(bx, by, 9 + 7 * g, 3.2 + 1.6 * g, accent))
        continue
      }
      const t = (i + 0.5) / n
      const angle = -150 + t * 120 + jitter(rng, 8)
      const rad = (angle * Math.PI) / 180
      const dist = (16 + 22 * g) * 0.95
      parts.push(...fruitBody(
        100 + Math.cos(rad) * dist,
        canopyY - 4 + Math.sin(rad) * dist * 0.45,
        4 + 3.4 * g,
        accent,
        detail.marks,
        rng,
      ))
    }
  }
  return parts
}

function grassForm(s: Scene): Part[] {
  const { g, detail, rng } = s
  const parts: Part[] = []
  const blades = count(5 + 6 * g + jitter(rng, 1.5), 4)
  const lenScale = 1 + jitter(rng, 0.1)
  for (let i = 0; i < blades; i++) {
    const t = blades === 1 ? 0.5 : i / (blades - 1)
    const side = i % 2 === 0 ? -1 : 1
    const len = (16 + 44 * g) * lerp(0.7, 1.1, Math.sin(t * Math.PI)) * lenScale
    const sway = 16 + 16 * g + jitter(rng, 5)
    const x0 = 100 + side * (2 + t * 10)
    const x1 = x0 + side * sway
    const y1 = SOIL_Y - len
    parts.push({
      kind: 'path',
      d: `M${round(x0)} ${SOIL_Y + 2} Q ${round(x0 + side * sway * 0.25)} ${round(SOIL_Y - len * 0.55)}, ${round(x1)} ${round(y1)}`,
      stroke: i % 3 === 0 ? ILLUSTRATION_PALETTE.leafLight : i % 2 === 0 ? ILLUSTRATION_PALETTE.leaf : ILLUSTRATION_PALETTE.leafDark,
      sw: 2.4 + 1.6 * g,
      fill: 'none',
    })
  }
  // daun tengah: bentuk mengikuti spesies (lidi serai / bilah lebar daun bawang)
  parts.push(leafBlade({ x: 100, y: SOIL_Y + 2, len: (20 + 46 * g) * lenScale, angle: 0, tone: 'mid', shape: detail.leaf }))
  return parts
}

function succulentForm(s: Scene): Part[] {
  const { g, detail, rng } = s
  const parts: Part[] = []
  const layers = count(3 + 3 * g, 3)
  for (let i = 0; i < layers; i++) {
    const t = layers === 1 ? 0.5 : i / (layers - 1)
    const n = count(4 + i, 4)
    const len = (16 + 16 * g) * lerp(1, 0.45, t)
    for (let j = 0; j < n; j++) {
      const a = (j * 360) / n
      const rad = (a * Math.PI) / 180
      parts.push(leafBlade({
        x: 100 + Math.cos(rad) * (2 + t * 5),
        y: SOIL_Y - 4 - t * 12 * g,
        len: len * (1 + jitter(rng, 0.07)),
        angle: sideAngle(rad) + jitter(rng, 3),
        tone: t > 0.6 ? 'light' : 'mid',
        shape: detail.leaf,
      }))
    }
  }
  parts.push(leafBlade({ x: 100, y: SOIL_Y - 10, len: 18 + 22 * g, angle: 0, tone: 'dark', shape: detail.leaf }))

  // bercak khas lidah buaya di sekitar pangkal
  if (detail.marks === 'spots' && g >= 0.4) {
    parts.push(...speckles(100, SOIL_Y - 14 - 6 * g, 14 + 6 * g, 6, rng, '#3F7A3C'))
  }
  return parts
}

/** Sudut (derajat, 0 = ke atas) untuk arah radial dari titik tengah. */
function sideAngle(rad: number): number {
  return (rad * 180) / Math.PI + 90
}

function mushroomForm(s: Scene): Part[] {
  const { g, detail, rng } = s
  const parts: Part[] = []
  const caps = g < 0.5 ? 1 : 3
  // jamur tiram: tudung lebih pipih; jamur merang: tudung melengkung + bintik
  const capFlat = detail.marks === 'none'
  const capRatio = capFlat ? 0.95 : 1.25
  for (let i = 0; i < caps; i++) {
    const spread = caps === 1 ? 0 : (i - 1) * 18 + jitter(rng, 3)
    const capR = (12 + 20 * g) * (caps === 1 ? 1 : 0.72)
    const stemH = 10 + 20 * g
    const x = 100 + spread
    const capY = SOIL_Y - stemH
    parts.push({
      kind: 'path',
      d: `M${round(x - 4)} ${SOIL_Y} Q ${round(x - 3)} ${round(capY)}, ${round(x - 3)} ${round(capY)} L${round(x + 3)} ${round(capY)} Q ${round(x + 3)} ${round(SOIL_Y - stemH * 0.4)}, ${round(x + 4)} ${SOIL_Y} Z`,
      fill: '#EFE7D8',
      stroke: '#C9BCA4',
      sw: 1,
    })
    parts.push({
      kind: 'path',
      d: `M${round(x - capR)} ${round(capY)} Q ${round(x - capR)} ${round(capY - capR * capRatio)}, ${x} ${round(capY - capR * capRatio)} Q ${round(x + capR)} ${round(capY - capR * capRatio)}, ${round(x + capR)} ${round(capY)} Z`,
      fill: s.accent,
      stroke: '#A8967A',
      sw: 1.1,
    })
    // bintik tudung (jamur merang / spesies bermotif)
    if (detail.marks === 'spots' && g >= 0.5) {
      parts.push(...speckles(x, capY - capR * 0.5, capR * 0.7, 5, rng, '#FBF6EA'))
    }
    // rizom di pangkal - bukan buah, bagian tubuh jamur
    if (g > 0.55) {
      parts.push({ kind: 'line', x1: round(x - capR * 0.5), y1: SOIL_Y + 1, x2: round(x - capR * 1.1), y2: SOIL_Y + 9, stroke: '#E7DCC8', sw: 1.2 })
      parts.push({ kind: 'line', x1: round(x + capR * 0.4), y1: SOIL_Y + 1, x2: round(x + capR * 1.0), y2: SOIL_Y + 9, stroke: '#E7DCC8', sw: 1.2 })
    }
  }
  return parts
}

const RENDERERS: Record<GrowthForm, (s: Scene) => Part[]> = {
  leafy,
  rosette,
  bush_fruit: bushFruit,
  vine,
  root: rootForm,
  flower: flowerForm,
  tree: treeForm,
  grass: grassForm,
  succulent: succulentForm,
  mushroom: mushroomForm,
}

// =====================
// Entry point
// =====================
export interface SceneResult {
  parts: Part[]
  growth: number
  viewBox: string
}

/**
 * Membangun satu scene ilustrasi.
 * - `plantName` dipakai sebagai seed variasi deterministik: tanaman yang sama
 *   selalu identik di render ulang/refresh (aman untuk animasi <Transition>),
 *   sedangkan tanaman berbeda tidak tampak seperti salinan.
 * - `detail` = karakteristik visual per tanaman (daun/buah/motif/bunga);
 *   kalau tidak diberikan, dipakai default per growth form.
 * - Pot, sudut kamera, skala, dan palet SELALU sama -> pergantian tahap
 *   terasa sebagai "tanaman yang sama tumbuh".
 */
export function buildPlantScene(params: {
  form: GrowthForm
  stage: GrowthStage
  accent?: string
  plantName?: string | null
  detail?: PlantDetailSpec
}): SceneResult {
  const { form, stage, accent, plantName, detail } = params
  const g = STAGE_GROWTH[stage] ?? 0.5
  const h = Math.max(12, MAX_PLANT_H * g)
  const seed = hashSeed((plantName || '').trim() || form)
  const scene: Scene = {
    g,
    h,
    top: SOIL_Y - h,
    accent: accent || ILLUSTRATION_PALETTE.leaf,
    detail: detail || defaultPlantDetail(form),
    rng: makeRng(seed),
  }
  const render = RENDERERS[form] || RENDERERS.leafy
  return {
    parts: [...render(scene), ...potParts()],
    growth: g,
    viewBox: `0 0 ${VIEWBOX.w} ${VIEWBOX.h}`,
  }
}

export { SOIL_Y as ILLUSTRATION_SOIL_Y }

/**
 * [Tugas] Unit test util progres tugas harian - utils/taskProgress.ts
 * Jalankan:
 *   node --experimental-strip-types frontend/scripts/test_task_progress.ts
 *
 * Yang dijaga (keluhan: tugas yang di-skip hujan menahan progress di 33%
 * padahal tugas lain sudah 100% selesai):
 *   A. Tugas dilewati cuaca BUKAN kewajiban -> begitu tugas wajib yang
 *      tersisa dicentang, progres 100% dan allDone (celebration aktif).
 *   B. Tanpa skip: progres tetap dicentang/total seperti biasa.
 *   C. Semua tugas dilewati -> 100% + allDone (hari tanpa kewajiban).
 *   D. Data kosong/null aman -> 0%, allDone false (tidak pernah crash).
 *   E. Tugas tercentang sekaligus terskip (data lama) tidak dihitung dobel.
 *   F. Fungsi murni: panggil ulang dengan input sama -> hasil sama.
 */
import { summarizeDailyTasks } from '../utils/taskProgress.ts'

let pass = 0
let fail = 0

function check(name: string, ok: boolean, detail = ''): void {
  if (ok) pass++
  else fail++
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  [${detail}]` : ''}`)
}

// --- A. kasus screenshot: 3 tugas, 2 dilewati hujan, 1 tugas wajib selesai ---
const screenshotCase = [
  { is_completed: false, skipped_by_weather: true },
  { is_completed: false, skipped_by_weather: true },
  { is_completed: true, skipped_by_weather: false },
]
const afterDone = summarizeDailyTasks(screenshotCase)
check('A 2 dilewati + 1 selesai -> 100% & allDone',
  afterDone.percent === 100 && afterDone.allDone
  && afterDone.required === 1 && afterDone.done === 1 && afterDone.total === 3,
  JSON.stringify(afterDone))

const beforeDone = summarizeDailyTasks(screenshotCase.map(t =>
  t.skipped_by_weather ? t : { ...t, is_completed: false },
))
check('A2 tugas wajib belum dicentang -> 0% (bukan 33% menumpuk)',
  beforeDone.percent === 0 && !beforeDone.allDone && beforeDone.required === 1,
  JSON.stringify(beforeDone))

// --- B. tanpa skip: perilaku lama tetap sama ---
const noSkip = summarizeDailyTasks([
  { is_completed: true, skipped_by_weather: false },
  { is_completed: false, skipped_by_weather: false },
  { is_completed: false, skipped_by_weather: false },
])
check('B tanpa skip -> 1/3 = 33%, belum allDone',
  noSkip.percent === 33 && !noSkip.allDone && noSkip.required === 3 && noSkip.done === 1,
  JSON.stringify(noSkip))

const allDoneNoSkip = summarizeDailyTasks([
  { is_completed: true, skipped_by_weather: false },
  { is_completed: true, skipped_by_weather: false },
])
check('B2 semua tercentang tanpa skip -> 100%',
  allDoneNoSkip.percent === 100 && allDoneNoSkip.allDone, JSON.stringify(allDoneNoSkip))

// --- C. semua tugas dilewati (hari hujan total) ---
const allSkipped = summarizeDailyTasks([
  { is_completed: false, skipped_by_weather: true },
  { is_completed: false, skipped_by_weather: true },
])
check('C semua dilewati -> 100% & allDone (tidak ada kewajiban)',
  allSkipped.percent === 100 && allSkipped.allDone && allSkipped.required === 0,
  JSON.stringify(allSkipped))

// --- D. data kosong/null aman ---
const empty = summarizeDailyTasks([])
const nulled = summarizeDailyTasks(null)
check('D daftar kosong -> 0%, allDone false', empty.percent === 0 && !empty.allDone)
check('D null aman -> 0%, allDone false', nulled.percent === 0 && !nulled.allDone && nulled.total === 0)

// --- E. data lama: tercentang sekaligus terskip -> tidak dobel ---
const legacy = summarizeDailyTasks([
  { is_completed: true, skipped_by_weather: true },
  { is_completed: true, skipped_by_weather: false },
])
check('E tercentang+terskip tidak dihitung dobel -> 1/1 = 100%',
  legacy.required === 1 && legacy.done === 1 && legacy.percent === 100 && legacy.allDone,
  JSON.stringify(legacy))

// campuran: 1 skip, 2 wajib, 1 selesai -> 50%
const mixed = summarizeDailyTasks([
  { is_completed: false, skipped_by_weather: true },
  { is_completed: true, skipped_by_weather: false },
  { is_completed: false, skipped_by_weather: false },
])
check('E2 campuran (1 skip, 1/2 wajib selesai) -> 50%',
  mixed.percent === 50 && mixed.required === 2 && mixed.done === 1 && !mixed.allDone,
  JSON.stringify(mixed))

// --- F. fungsi murni: hasil identik pada input identik ---
const a = summarizeDailyTasks(screenshotCase)
const b = summarizeDailyTasks(screenshotCase)
check('F panggil ulang identik (tanpa state)', JSON.stringify(a) === JSON.stringify(b))

console.log(`\nRINGKASAN: ${pass} PASS, ${fail} FAIL`)
process.exit(fail ? 1 : 0)

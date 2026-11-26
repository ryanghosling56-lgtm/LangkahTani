/**
 * [T26 cuaca] Unit test frontend/utils/weatherCondition.ts
 * Jalankan: node --experimental-strip-types frontend/scripts/test_weather_condition.ts
 * Fixture tiruan — TIDAK bergantung cuaca nyata.
 *
 * Mencakup skenario [10] konsistensi label/ikon/background + pemetaan
 * grup visual yang menjadi dasar latar widget.
 */
import {
  wmoGroup,
  wmoLabel,
  isRainingNow,
  type SkyGroup,
} from '../utils/weatherCondition.ts'

let pass = 0
let fail = 0

function check(name: string, ok: boolean, detail = ''): void {
  if (ok) pass++
  else fail++
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  [${detail}]` : ''}`)
}

// --- Grup visual per kode WMO (dasar pemilihan background) ---
const groupCases: Array<[number[], SkyGroup]> = [
  [[0, 1], 'cerah'],
  [[2, 3], 'berawan'],
  [[45, 48], 'kabut'],
  [[51, 53, 55, 80], 'gerimis'],
  [[61, 63, 65, 66, 67, 81, 82], 'hujan'],
  [[95, 96, 99], 'petir'],
]
for (const [codes, group] of groupCases) {
  const bad = codes.filter(c => wmoGroup(c) !== group)
  check(`grup ${group} <- WMO [${codes.join(',')}]`, bad.length === 0,
    bad.length ? `gagal: ${bad.join(',')}` : '')
}

// --- Default aman: kode tak dikenal / null -> cerah, BUKAN hujan ---
check('kode tak dikenal (999) -> cerah (netral, bukan hujan)', wmoGroup(999) === 'cerah')
check('null -> cerah (netral)', wmoGroup(null) === 'cerah')

// --- Label (konsisten dengan ikon) ---
const labelCases: Array<[number, string]> = [
  [0, 'Cerah'],
  [2, 'Berawan'],
  [45, 'Berkabut'],
  [53, 'Gerimis'],
  [55, 'Gerimis Lebat'],
  [63, 'Hujan Sedang'],
  [65, 'Hujan Lebat'],
  [95, 'Petir'],
]
for (const [code, label] of labelCases) {
  check(`label ${code} = "${label}"`, wmoLabel(code) === label, `-> "${wmoLabel(code)}"`)
}
check('label tak dikenal -> "Tidak diketahui"', wmoLabel(999) === 'Tidak diketahui')
check('label null -> "Tidak diketahui"', wmoLabel(null) === 'Tidak diketahui')

// --- Badge "Hujan" = hujan SEKARANG (bukan probabilitas harian) ---
check('mm 0.1+ meski kode cerah -> hujan sekarang',
  isRainingNow({ weather_code: 0, precipitation: 0.1 }) === true)
check('gerimis (53) -> hujan sekarang',
  isRainingNow({ weather_code: 53, precipitation: 0.2 }) === true)
check('cerah, mm 0 -> TIDAK hujan sekarang',
  isRainingNow({ weather_code: 0, precipitation: 0 }) === false)
check('berawan, mm 0 -> TIDAK hujan sekarang',
  isRainingNow({ weather_code: 2, precipitation: 0 }) === false)
check('current null -> TIDAK hujan sekarang (tanpa tebakan)',
  isRainingNow(null) === false)

console.log(`\nHASIL: ${pass}/${pass + fail} PASS`)
process.exit(fail > 0 ? 1 : 0)

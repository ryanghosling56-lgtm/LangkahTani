/**
 * [T26 cuaca] Pemetaan kode cuaca WMO Open-Meteo -> grup visual & label.
 * ============================================================
 * FUNGSI MURNI (tanpa Vue/fetch) — dipakai WeatherWidget.vue dan diuji
 * langsung oleh Node (node --experimental-strip-types) dengan fixture
 * tiruan, tanpa bergantung pada cuaca nyata.
 *
 * Sumber pemetaan: dokumentasi kode cuaca WMO di Open-Meteo
 * (0 cerah; 1 cerah sebagian; 2-3 berawan; 45/48 berkabut;
 *  51-55 gerimis; 61-67 hujan; 80-82 gerimis/hujan showers;
 *  95-99 petir).
 *
 * PENTING: pemetaan ini dipakai dengan KONDISI SAAT INI (current —
 * slot jam berjalan), BUKAN daily weather_code (kondisi dominan
 * seharian). Memakai daily membuat latar hujan tampil pada pagi yang
 * cerah hanya karena hujan diperkirakan sore — itulah bug yang
 * diperbaiki revisi ini.
 */

/** Grup visual latar widget. */
export type SkyGroup = 'cerah' | 'berawan' | 'kabut' | 'gerimis' | 'hujan' | 'petir'

/** Label kondisi berbahasa Indonesia (konsisten dengan ikon widget). */
const WMO_LABELS: Record<number, string> = {
  0: 'Cerah',
  1: 'Cerah Sebagian',
  2: 'Berawan',
  3: 'Berawan Tebal',
  45: 'Berkabut',
  48: 'Berkabut Embun',
  51: 'Gerimis Ringan',
  53: 'Gerimis',
  55: 'Gerimis Lebat',
  61: 'Hujan Ringan',
  63: 'Hujan Sedang',
  65: 'Hujan Lebat',
  71: 'Salju Ringan',
  73: 'Salju Sedang',
  75: 'Salju Lebat',
  80: 'Hujan Ringan',
  81: 'Hujan Sedang',
  82: 'Hujan Lebat',
  95: 'Petir',
  96: 'Petir + Hujan',
  99: 'Petir + Hujan Hebat',
}

/**
 * Grup visual untuk satu kode WMO. Kode tak dikenal -> 'cerah'
 * (netral terang; BUKAN hujan — default aman saat data aneh).
 */
export function wmoGroup(code: number | null | undefined): SkyGroup {
  const c = typeof code === 'number' && Number.isFinite(code) ? code : -1
  // Petir dibatasi 95-99 (rentang WMO sah) — kode di luar rentang sah
  // (mis. 999) jatuh ke default netral, bukan salah terbaca sebagai petir.
  if (c >= 95 && c <= 99) return 'petir'
  if ((c >= 61 && c <= 67) || c === 81 || c === 82) return 'hujan'
  if ((c >= 51 && c <= 55) || c === 80) return 'gerimis'
  if (c === 45 || c === 48) return 'kabut'
  if (c === 2 || c === 3) return 'berawan'
  return 'cerah'
}

/** Label kondisi; kode tak dikenal -> 'Tidak diketahui'. */
export function wmoLabel(code: number | null | undefined): string {
  if (typeof code !== 'number' || !Number.isFinite(code)) return 'Tidak diketahui'
  return WMO_LABELS[code] || 'Tidak diketahui'
}

/**
 * Sedang hujan SEKARANG? Berdasar kode cuaca slot berjalan DAN curah
 * mm jam tersebut — bukan probabilitas/harian.
 */
export function isRainingNow(
  current: { weather_code: number; precipitation: number } | null | undefined,
): boolean {
  if (!current) return false
  const g = wmoGroup(current.weather_code)
  if (g === 'gerimis' || g === 'hujan' || g === 'petir') return true
  return current.precipitation >= 0.1
}

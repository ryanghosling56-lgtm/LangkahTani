/**
 * LangkahTani - Ringkasan Progres Tugas Harian
 * ==============================================
 * Satu sumber perhitungan progres untuk halaman Tugas dan widget
 * "Tugas Hari Ini" di Dashboard, supaya keduanya tidak berbeda angka.
 *
 * Aturan (sesuai perilaku skip cuaca di `useDashboard.recheckWateringSkips`):
 *   - Tugas yang dilewati karena cuaca (`skipped_by_weather`) TIDAK bisa
 *     dicentang user (checkbox dinonaktifkan) -> tugas itu BUKAN kewajiban
 *     hari ini dan tidak boleh menahan progres.
 *   - `required` = total - skipped  -> hanya tugas yang harus dikerjakan.
 *   - `done`      = tugas dicentang DAN tidak dilewati (mencegah double
 *     count pada data lama yang kebetulan tercentang sekaligus terskip).
 *   - Semua tugas wajib selesai (atau hari ini tidak ada tugas wajib
 *     karena hujan semua) -> 100% dan `allDone` = true (celebration aktif).
 *
 * Progres ini MURNI turunan dari state tugas yang sudah tersimpan; fungsi
 * ini tidak menyimpan state dan tidak menulis apa pun (refresh/re-render
 * tidak pernah mengubah angkanya).
 */

export interface DailyTaskProgressInput {
  is_completed: boolean
  skipped_by_weather?: boolean | null
}

export interface DailyTaskProgress {
  /** Semua tugas hari ini (termasuk yang dilewati cuaca). */
  total: number
  /** Tugas yang dilewati otomatis karena cuaca (mis. hujan). */
  skipped: number
  /** Tugas yang harus dikerjakan user hari ini = total - skipped. */
  required: number
  /** Tugas wajib yang sudah dicentang user. */
  done: number
  /** Progres 0..100 (dibulatkan; 100 bila tidak ada tugas wajib). */
  percent: number
  /** Semua tugas wajib selesai (atau tidak ada tugas wajib hari ini). */
  allDone: boolean
}

export function summarizeDailyTasks(
  tasks: DailyTaskProgressInput[] | null | undefined,
): DailyTaskProgress {
  const list = tasks ?? []
  const total = list.length
  const skipped = list.filter(t => t.skipped_by_weather).length
  const required = Math.max(0, total - skipped)
  const done = list.filter(t => t.is_completed && !t.skipped_by_weather).length

  let percent = 0
  if (total > 0) percent = required === 0 ? 100 : Math.round((Math.min(done, required) / required) * 100)

  return {
    total,
    skipped,
    required,
    done,
    percent,
    allDone: total > 0 && done >= required,
  }
}

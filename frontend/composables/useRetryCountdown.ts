/**
 * useRetryCountdown - Countdown otomatis dari header `Retry-After` (HTTP 429).
 *
 * Dipakai bersama rate limiter backend (endpoint OTP): saat request kena 429,
 * panggil `handleRateLimitError(e)` di catch — kalau benar 429, countdown
 * global dimulai dari detik header Retry-After dan UI bisa menampilkan
 * chip + menonaktifkan tombol sampai waktu tunggu habis.
 *
 * State GLOBAL (useState): hanya satu alur OTP aktif per tab, jadi countdown
 * yang sama dibaca siapa pun (halaman auth / modal admin) tanpa sinkronisasi.
 * Timer di level modul — banyak instance composable tidak akan
 * double-decrement.
 *
 * PENTING: useState WAJIB dipanggil di dalam fungsi composable (setup context),
 * BUKAN di level modul — useState di level modul dieksekusi di luar instance
 * Nuxt saat modul di-import dan melempar:
 *   "A composable that requires access to the Nuxt instance was called outside
 *    of a plugin, Nuxt hook, Nuxt middleware, or Vue setup function."
 */

let timer: ReturnType<typeof setInterval> | null = null

export function useRetryCountdown() {
  const retrySeconds = useState<number>('retry-after-seconds', () => 0)
  const isBlocked = computed(() => retrySeconds.value > 0)

  /** Teks countdown, mis. "Coba lagi dalam 4 menit 32 detik" / "...42 detik". */
  const retryMessage = computed(() => {
    const s = retrySeconds.value
    if (s <= 0) return ''
    const m = Math.floor(s / 60)
    const d = s % 60
    const dur = m > 0 ? `${m} menit ${d} detik` : `${d} detik`
    return `Terlalu banyak percobaan. Coba lagi dalam ${dur}.`
  })

  function start(seconds: number) {
    if (timer) clearInterval(timer)
    retrySeconds.value = Math.max(1, Math.round(seconds))
    timer = setInterval(() => {
      retrySeconds.value--
      if (retrySeconds.value <= 0) {
        if (timer) clearInterval(timer)
        timer = null
        retrySeconds.value = 0
      }
    }, 1000)
  }

  function reset() {
    if (timer) clearInterval(timer)
    timer = null
    retrySeconds.value = 0
  }

  /**
   * Cek error $fetch: apakah ini 429 dari RATE LIMITER KITA? Jika ya, mulai
   * countdown dari header Retry-After dan return true (pemanggil tinggal
   * menampilkan pesan + menonaktifkan tombol). Return false bila bukan —
   * lanjutkan penanganan error lain seperti biasa.
   *
   * PEMBEDA PENTING: 429 dari limiter kita SELALU membawa header Retry-After.
   * 429 dari upstream lain (mis. kuota Gemini yang di-relay backend) tidak —
   * itu harus ditangani pesan berbeda oleh pemanggil, bukan countdown lokal.
   */
  function handleRateLimitError(e: any): boolean {
    const status = e?.statusCode ?? e?.response?.status ?? e?.status ?? 0
    if (status !== 429) return false

    // ofetch: Response asli ada di e.response — Headers.get case-insensitive
    const raw: string | null | undefined =
      e?.response?.headers?.get?.('retry-after') ??
      e?.headers?.get?.('retry-after')
    const secs = Number.parseInt(String(raw ?? ''), 10)
    if (!Number.isFinite(secs) || secs <= 0) return false // bukan 429 milik limiter kita
    start(secs)
    return true
  }

  return {
    isBlocked,
    secondsLeft: computed(() => retrySeconds.value),
    retryMessage,
    handleRateLimitError,
    start,
    reset,
  }
}

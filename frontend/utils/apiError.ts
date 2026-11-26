/**
 * [T24 §17] Utilitas error API untuk debugging.
 *
 * Backend (FastAPI) menyimpan `x-request-id` di SETIAP response — dipakai
 * untuk menghubungkan error di browser dengan log server (`[RateLimit]`,
 * `request_end`, `unhandled_error`, dsb) tanpa menampilkan apa pun yang
 * bersifat internal.
 *
 * ATURAN PRIVASI:
 *  - Jangan pernah menampilkan stack trace / pesan error internal provider /
 *    database ke user — cukup pesan ramah dari backend + kode referensi.
 *  - `requestIdFrom` hanya membaca HEADER (tidak pernah isi body sensitif).
 */

export type ErrorLike = {
  status?: number
  statusCode?: number
  response?: { headers?: Headers | undefined }
  headers?: Headers | undefined
  message?: string
  data?: { detail?: string; request_id?: string } | undefined
}

/** Ambil request id dari response (header `x-request-id`, fallback body). */
export function requestIdFrom(source: unknown): string | null {
  if (!source || typeof source !== 'object') return null
  const s = source as ErrorLike
  const header =
    s?.response?.headers?.get?.('x-request-id') ??
    s?.headers?.get?.('x-request-id')
  if (header) return String(header)
  const bodyId = s?.data?.request_id
  return bodyId ? String(bodyId) : null
}

/**
 * Log error API ke console developer (bukan ke UI) dalam satu baris yang
 * memuat referensi request id — memudahkan mencocokkan dengan log backend.
 * Tidak pernah mencetak token/credential (hanya status + pesan + id).
 */
export function logApiError(scope: string, error: unknown, extra?: Record<string, unknown>): void {
  const e = (error ?? {}) as ErrorLike
  const reqId = requestIdFrom(e) ?? (extra?.requestId as string | undefined) ?? null
  const status = e.status ?? e.statusCode ?? null
  try {
    // eslint-disable-next-line no-console
    console.warn(`[LangkahTani][${scope}] request gagal`, {
      status,
      request_id: reqId,
      ...(extra ?? {}),
      // Pesan error memang untuk developer; jangan tambahkan data lain.
      message: e.message ?? undefined,
    })
  } catch {
    /* console tidak tersedia — abaikan */
  }
}

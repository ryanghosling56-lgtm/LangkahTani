/**
 * LangkahTani - Chat AI Composable
 * ===================================
 * Fitur CHAT AI (additive) — menggabungkan chat teks + analisis foto:
 * - Streaming SSE dari POST /api/v1/ai/chat (native fetch ReadableStream,
 *   tanpa dependency baru)
 * - Upload foto ke bucket 'plant-scans' (pola useHealthScan existing)
 * - Kompresi gambar sebelum kirim (pola useHealthScan existing)
 * - Riwayat percakapan (GET/DELETE /api/v1/ai/conversations)
 *
 * Endpoint Scan AI existing TIDAK disentuh — Scan AI tetap berfungsi.
 */
import { toRaw } from 'vue'
import { logApiError } from '~/utils/apiError'
import { useSupabaseClient, useSupabaseUser, useRuntimeConfig } from '#imports'

export interface ChatMessage {
  id?: string
  role: 'user' | 'assistant'
  content: string
  message_type: 'text' | 'image' | 'image_analysis'
  image_url?: string | null
  provider?: string | null
  metadata?: { sources?: KnowledgeSource[]; reason?: string; marked_ai_generated?: boolean; partial?: boolean } | null
  created_at?: string
  streaming?: boolean
}

export interface KnowledgeSource {
  id: string
  title: string | null
  category: string | null
  plant_id: string | null
}

export interface ConversationSummary {
  id: string
  title: string
  type: 'chat' | 'image_analysis' | string
  message_count: number
  thumbnail?: string | null
  created_at?: string
  updated_at?: string
}

export type ChatMode = 'otomatis' | 'super_cepat' | 'analisis'

const SESSION_EXPIRED_MSG = 'Sesi login Anda telah berakhir. Silakan login ulang untuk melanjutkan.'
const TOKEN_REFRESH_MARGIN_MS = 60_000
let refreshInFlight: Promise<string | null> | null = null

export function useChatAI() {
  const client = useSupabaseClient<any>()
  const user = useSupabaseUser()
  const config = useRuntimeConfig()

  function backendUrl(): string {
    return String((config.public as any).backendUrl || 'http://localhost:8000').replace(/\/+$/, '')
  }

  function isUnauthorizedError(err: any): boolean {
    const status = err?.status ?? err?.statusCode ?? err?.response?.status ?? err?.data?.statusCode
    return status === 401
  }

  /**
   * Sesi TERBUKTI masih valid (token ada / refresh berhasil): bersihkan state
   * "sesi berakhir" BESERTA banner error yang tertinggal dari kegagalan
   * sebelumnya. Tanpa ini, user yang sudah login ulang masih melihat banner
   * "Sesi login Anda telah berakhir" sampai ia mengirim pesan baru.
   * Catatan: banner error lain (mis. 429/500) TIDAK ikut dihapus.
   */
  function clearSessionExpiredState() {
    if (!sessionExpired.value) return
    sessionExpired.value = false
    if (error.value === SESSION_EXPIRED_MSG) error.value = null
    if (historyError.value === SESSION_EXPIRED_MSG) historyError.value = null
  }

  /**
   * Segarkan access token Supabase — DIDEDUPLIKASI.
   * Supabase memakai Refresh Token Rotation: dua `refreshSession()` paralel
   * dengan refresh token yang sama membuat salah satunya ditolak (token sudah
   * dirotasi) dan sesi bisa ikut terhapus. Karena itu SEMUA pemanggil berbagi
   * satu promise in-flight (`refreshInFlight`).
   */
  async function refreshAccessToken(): Promise<string | null> {
    if (refreshInFlight) return refreshInFlight
    const task = (async (): Promise<string | null> => {
      try {
        const { data, error: refreshErr } = await client.auth.refreshSession()
        const token = data?.session?.access_token
        if (refreshErr || !token) {
          sessionExpired.value = true
          return null
        }
        clearSessionExpiredState()
        return token
      } catch {
        sessionExpired.value = true
        return null
      }
    })()
    refreshInFlight = task
    // Bersihkan SETELAH promise benar-benar selesai (bukan di dalam body
    // async): bila body gagal secara sinkron, `finally` di dalamnya bisa jalan
    // SEBELUM assignment di atas sehingga `refreshInFlight` tertinggal
    // menunjuk promise yang sudah selesai (refresh berikutnya selalu
    // mengembalikan token basi). Guard identitas: jangan hapus refresh yang
    // lebih baru.
    const cleanup = () => {
      if (refreshInFlight === task) refreshInFlight = null
    }
    task.then(cleanup, cleanup)
    return task
  }

  async function authHeaders(forceRefresh = false): Promise<Record<string, string> | null> {
    if (forceRefresh) {
      const refreshed = await refreshAccessToken()
      return refreshed ? { Authorization: `Bearer ${refreshed}` } : null
    }
    const { data: { session } } = await client.auth.getSession()
    const token = session?.access_token
    const expiresAtMs = typeof session?.expires_at === 'number' ? session.expires_at * 1000 : null
    const isNearExpiry = expiresAtMs !== null && expiresAtMs <= Date.now() + TOKEN_REFRESH_MARGIN_MS
    if (token && isNearExpiry) {
      const refreshed = await refreshAccessToken()
      if (refreshed) return { Authorization: `Bearer ${refreshed}` }
      // Refresh proaktif gagal (mis. jaringan putus sesaat) padahal token lama
      // BELUM kedaluwarsa: tetap pakai token lama. Backend tetap memvalidasi;
      // bila ternyata ditolak, jalur 401 di fetchWithAuthRetry yang menangani.
      if (expiresAtMs !== null && expiresAtMs > Date.now()) {
        clearSessionExpiredState()
        return { Authorization: `Bearer ${token}` }
      }
      return null
    }
    if (!token) {
      const refreshed = await refreshAccessToken()
      return refreshed ? { Authorization: `Bearer ${refreshed}` } : null
    }
    clearSessionExpiredState()
    return { Authorization: `Bearer ${token}` }
  }

  async function fetchWithAuthRetry<T>(
    url: string,
    opts?: { method?: 'GET' | 'POST' | 'DELETE' | 'PATCH' | 'PUT'; headers?: Record<string, string> },
  ): Promise<T> {
    const headers = await authHeaders()
    if (!headers) {
      const err: any = new Error(SESSION_EXPIRED_MSG)
      err.status = 401
      throw err
    }
    try {
      return await $fetch<T>(url, {
        ...opts,
        headers: { ...headers, ...(opts?.headers || {}) },
      })
    } catch (e: any) {
      if (!isUnauthorizedError(e)) throw e
      const freshHeaders = await authHeaders(true)
      if (!freshHeaders) {
        const err: any = new Error(SESSION_EXPIRED_MSG)
        err.status = 401
        throw err
      }
      try {
        return await $fetch<T>(url, {
          ...opts,
          headers: { ...freshHeaders, ...(opts?.headers || {}) },
        })
      } catch (retryErr: any) {
        if (isUnauthorizedError(retryErr)) {
          sessionExpired.value = true
          const err: any = new Error(SESSION_EXPIRED_MSG)
          err.status = 401
          throw err
        }
        throw retryErr
      }
    }
  }

  /**
   * ID user yang benar untuk path storage.
   * [T20] @nuxtjs/supabase v2 menyimpan JWT CLAIMS di useSupabaseUser()
   * (field `sub`), BUKAN objek User — `user.value.id` bisa undefined dan
   * menghasilkan path "undefined/..." yang kini DITOLAK RLS (migrasi 046).
   * Fallback ke client.auth.getUser() seperti pola layouts/dashboard.vue.
   */
  async function currentUserId(): Promise<string | null> {
    const claims = user.value as any
    const fromState = claims?.id || claims?.sub
    if (fromState) return String(fromState)
    try {
      const { data } = await client.auth.getUser()
      return data.user?.id ?? null
    } catch {
      return null
    }
  }

  // ---- State global (dipakai lintas komponen halaman chat) ----
  const messages = useState<ChatMessage[]>('chat-ai-messages', () => [])
  const conversationId = useState<string | null>('chat-ai-conversation-id', () => null)
  const sending = useState<boolean>('chat-ai-sending', () => false)
  const error = useState<string | null>('chat-ai-error', () => null)
  const sessionExpired = useState<boolean>('chat-ai-session-expired', () => false)
  const meta = useState<{ provider: string; reason: string; marked_ai_generated: boolean } | null>('chat-ai-meta', () => null)
  const conversations = useState<ConversationSummary[]>('chat-ai-conversations', () => [])
  const loadingHistory = useState<boolean>('chat-ai-loading-history', () => false)
  // Error memuat daftar riwayat (§11) — dibedakan dari empty state agar
  // user TIDAK melihat "Belum ada percakapan" saat koneksi gagal.
  const historyError = useState<string | null>('chat-ai-history-error', () => null)
  // Paginasi pesan (§5): true = masih ada pesan lebih lama di server.
  const hasMoreMessages = useState<boolean>('chat-ai-has-more', () => false)
  const loadingOlder = useState<boolean>('chat-ai-loading-older', () => false)
  const historyFilter = useState<string>('chat-ai-history-filter', () => 'semua')
  const historySearch = useState<string>('chat-ai-history-search', () => '')
  const mode = useState<ChatMode>('chat-ai-mode', () => 'otomatis')
  // Kuota harian (dari GET /ai/info) — additive, opsional di UI
  const dailyUsed = useState<number>('chat-ai-daily-used', () => 0)
  const dailyLimit = useState<number>('chat-ai-daily-limit', () => 0)

  // Notifikasi "jawaban selesai di latar": stream yang berjalan lama sambil
  // user pindah ke percakapan lain. Agar user tahu jawabannya sudah siap
  // (dulu: diam-diam hanya muncul setelah buka ulang riwayat — membingungkan).
  const backgroundDone = useState<{ conversationId: string; title: string } | null>('chat-ai-bg-done', () => null)
  // GUARD STREAM AKTIF: id percakapan yang SEDANG di-stream. Membuka
  // percakapan yang SAMA saat stream berjalan TIDAK boleh me-replace
  // messages.value dari fetch DB — pesan streaming (aiMsg) akan terlepas
  // dari array dan finally-block memicu reload berulang (tampilan
  // "berputar terus"). useState global agar guard berlaku lintas instance
  // composable (sidebar + panel chat).
  const activeStreamConvId = useState<string | null>('chat-ai-active-stream-conv', () => null)
  // Kontrol streaming untuk tombol Stop
  let currentReader: ReadableStreamDefaultReader<Uint8Array> | null = null

  // ============================================================
  // Upload & kompresi gambar (pola useHealthScan existing)
  // ============================================================
  async function compressImage(file: File, maxDim = 1024, quality = 0.8): Promise<File> {
    try {
      if (!file.type.startsWith('image/') || file.type === 'image/gif') return file
      const bitmap = await createImageBitmap(file)
      if (bitmap.width <= maxDim && bitmap.height <= maxDim && file.size < 500_000) return file
      const scale = Math.min(maxDim / bitmap.width, maxDim / bitmap.height, 1)
      const w = Math.round(bitmap.width * scale)
      const h = Math.round(bitmap.height * scale)
      const canvas = document.createElement('canvas')
      canvas.width = w
      canvas.height = h
      const ctx = canvas.getContext('2d')
      if (!ctx) return file
      ctx.drawImage(bitmap, 0, 0, w, h)
      bitmap.close()
      const blob: Blob | null = await new Promise((resolve) =>
        canvas.toBlob(resolve, 'image/jpeg', quality),
      )
      if (!blob) return file
      return new File([blob], `chat-${Date.now()}.jpg`, { type: 'image/jpeg' })
    } catch {
      return file
    }
  }

  // ============================================================
  // [T20] Validasi gambar — backend tetap otoritas (signature juga dicek
  // di FastAPI), frontend hanya untuk UX cepat + mencegah file jelek
  // sampai ke storage.
  // ============================================================
  /** Batas upload — sinkron dengan limit bucket 'plant-scans' (5 MB). */
  const MAX_UPLOAD_BYTES = 5 * 1024 * 1024
  /** Batas file mentah sebelum kompresi (foto kamera HP bisa besar). */
  const MAX_RAW_BYTES = 12 * 1024 * 1024
  const ALLOWED_IMAGE_MIME = ['image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif']
  const EXT_BY_MIME: Record<string, string> = {
    'image/jpeg': 'jpg',
    'image/png': 'png',
    'image/webp': 'webp',
    'image/heic': 'heic',
  }
  const HEIC_BRANDS = ['heic', 'heix', 'hevc', 'hevx', 'heim', 'heis', 'mif1', 'msf1']

  /**
   * Deteksi tipe asli dari file signature (magic bytes).
   * `file.type` dan nama berkas TIDAK dipercaya — file executable / HTML /
   * SVG yang diganti nama jadi "foto.jpg" tetap terdeteksi (→ null).
   */
  async function sniffImageMime(file: File): Promise<string | null> {
    try {
      const head = new Uint8Array(await file.slice(0, 16).arrayBuffer())
      if (head[0] === 0xff && head[1] === 0xd8 && head[2] === 0xff) return 'image/jpeg'
      const png = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]
      if (png.every((b, i) => head[i] === b)) return 'image/png'
      const at = (s: string, off: number) =>
        [...s].every((c, i) => head[off + i] === c.charCodeAt(0))
      if (at('RIFF', 0) && at('WEBP', 8)) return 'image/webp'
      if (at('ftyp', 4)) {
        const brand = String.fromCharCode(head[8] ?? 0, head[9] ?? 0, head[10] ?? 0, head[11] ?? 0)
        // AVIF/MP4 punya 'ftyp' juga — hanya brand HEIC/HEIF yang diizinkan.
        return HEIC_BRANDS.includes(brand) ? 'image/heic' : null
      }
      return null
    } catch {
      return null
    }
  }

  /**
   * Validasi pilih-berkas (§2/§3/§4): ukuran → signature → decoding.
   * Mengembalikan pesan error aman untuk user, atau null bila valid.
   */
  async function validateImageFile(file: File): Promise<string | null> {
    if (file.size > MAX_RAW_BYTES) return 'Ukuran foto terlalu besar. Maksimal 12 MB.'
    const sniffed = await sniffImageMime(file)
    if (!sniffed || !ALLOWED_IMAGE_MIME.includes(sniffed)) {
      return 'Format file tidak didukung. Gunakan JPG, PNG, atau WebP.'
    }
    try {
      const bmp = await createImageBitmap(file)
      bmp.close?.()
    } catch {
      return 'Foto rusak atau tidak dapat dibaca. Coba pilih foto lain.'
    }
    return null
  }

  async function uploadImage(file: File, userId: string): Promise<string> {
    // [T20 §2] Otoritas terakhir sebelum storage: signature asli wajib
    // gambar yang didukung — tolak GIF/SVG/executable yang menyamar.
    const sniffed = await sniffImageMime(file)
    if (!sniffed || !ALLOWED_IMAGE_MIME.includes(sniffed)) {
      throw new Error('Format file tidak didukung. Gunakan JPG, PNG, atau WebP.')
    }
    // [T20 §3] Batas sinkron dengan limit bucket (5 MB) — jangan andalkan
    // pesan error mentah dari storage.
    if (file.size > MAX_UPLOAD_BYTES) {
      throw new Error('Ukuran foto terlalu besar. Maksimal 5 MB.')
    }
    // [T20 §4] File corrupt yang gagal didecode di browser → tolak.
    try {
      const bmp = await createImageBitmap(file)
      bmp.close?.()
    } catch {
      throw new Error('Foto rusak atau tidak dapat dibaca. Coba pilih foto lain.')
    }
    // [T20 §5] Path HANYA uid + timestamp + ekstensi hasil sniff —
    // nama berkas user tidak pernah menyentuh path storage.
    const ext = EXT_BY_MIME[sniffed] || 'jpg'
    const fileName = `${userId}/${Date.now()}.${ext}`
    const { data, error: uploadError } = await client.storage
      .from('plant-scans')
      .upload(fileName, file, { contentType: sniffed, upsert: false })
    if (uploadError) {
      // [T20 §16] terjemahkan ke kategori aman — jangan bocorkan detail
      // internal storage (pesan mentah Supabase bisa memuat konfigurasi).
      const m = uploadError.message || ''
      if (/size|large|bigger/i.test(m)) throw new Error('Ukuran foto terlalu besar. Maksimal 5 MB.')
      if (/mime|type|content/i.test(m)) throw new Error('Format file tidak didukung. Gunakan JPG, PNG, atau WebP.')
      throw new Error('Gagal upload foto. Coba lagi.')
    }
    const { data: urlData } = client.storage.from('plant-scans').getPublicUrl(data.path)
    return urlData.publicUrl
  }

  // ============================================================
  // Kirim pesan + streaming SSE
  // ============================================================
  async function sendMessage(opts: { text: string; file?: File | null }) {
    if (sending.value) return
    const text = opts.text.trim()
    if (!text && !opts.file) return

    error.value = null
    sending.value = true
    // Percakapan yang di-stream (bisa berubah dari null -> id saat meta
    // tiba untuk chat baru). Dipakai untuk deteksi pindah tampilan di akhir.
    let streamConvId: string | null = conversationId.value
    // Stream aktif pada percakapan ini (guard openConversation);
    // percakapan BARU di-update saat meta tiba.
    activeStreamConvId.value = conversationId.value
    // Watchdog stream (dibersihkan di finally)
    let watchdog: ReturnType<typeof setTimeout> | null = null
    // Stream GAGAL (error/timeout — bukan stop user): jangan tampilkan toast
    // "jawaban siap" / auto-reload percakapan untuk stream yang gagal.
    let streamFailed = false
    // [T24 §17] request id dari backend — dipakai untuk debugging (dicocokkan
    // dengan log server) dan ditampilkan singkat di pesan error user.
    let lastRequestId: string | null = null

    // Helper KRITIS: ambil objek pesan REAKTIF (proxy) dari array state.
    // Pesan yang sudah di-push WAJIB dimutasi lewat objek dari array —
    // BUKAN lewat variabel lokalnya (referensi mentah). Menulis ke referensi
    // mentah tidak memicu reaktivitas Vue, sehingga teks jawaban streaming
    // tidak pernah muncul di layar walau datanya sudah diterima dari server
    // (gejala: titik-3 berputar terus; jawaban baru terlihat setelah user
    // membuka ulang percakapan/refresh).
    // Pencarian pakai toRaw(): isi array bisa berupa objek mentah ATAU proxy
    // (mis. sesudah `messages.value = [...messages.value]`) sehingga
    // indexOf(target) bisa gagal walau objeknya ada.
    const liveMsg = (target: ChatMessage | null): ChatMessage => {
      if (!target) return { role: 'assistant', content: '', message_type: 'text', streaming: false } // tidak terjadi saat stream aktif
      const raw = toRaw(target)
      const i = messages.value.findIndex((x) => toRaw(x) === raw)
      return i >= 0 ? (messages.value[i] as ChatMessage) : target
    }

    // Optimistic user message
    const userMsg: ChatMessage = {
      role: 'user',
      content: text || 'Mohon analisis foto tanaman saya.',
      message_type: opts.file ? 'image' : 'text',
      image_url: null,
    }
    messages.value.push(userMsg)

    let imageUrl: string | null = null
    let imageBase64: string | null = null
    let mime = 'image/jpeg'
    let aiMsg: ChatMessage | null = null

    try {
      let headers = await authHeaders()
      if (!headers) {
        throw new Error(SESSION_EXPIRED_MSG)
      }

      if (opts.file) {
        const compressed = await compressImage(opts.file)
        // [T20 §2] MIME yang DIKIRIM = hasil sniff (bukan file.type yang
        // bisa kosong/salah) — backend memverifikasi keduanya cocok.
        mime = (await sniffImageMime(compressed)) || compressed.type || 'image/jpeg'
        const uid = await currentUserId()
        if (!uid) throw new Error(SESSION_EXPIRED_MSG)
        imageUrl = await uploadImage(compressed, uid)
        liveMsg(userMsg).image_url = imageUrl
        imageBase64 = await fileToBase64(compressed)
      }

      // Placeholder AI message untuk streaming.
      // Ada foto → pesan ini adalah HASIL ANALISIS TANAMAN (header khusus
      // di ChatMessage + label "Menganalisis tanaman…" saat menunggu).
      const aiMsgLocal: ChatMessage = {
        role: 'assistant',
        content: '',
        message_type: opts.file ? 'image_analysis' : 'text',
        streaming: true,
      }
      aiMsg = aiMsgLocal
      messages.value.push(aiMsgLocal)

      const body = {
        message: text,
        conversation_id: conversationId.value,
        mode: mode.value,
        image_base64: imageBase64,
        image_mime: opts.file ? mime : null,
        image_path: imageUrl,
      }

      let res = await fetch(`${backendUrl()}/api/v1/ai/chat`, {
        method: 'POST',
        headers: { ...headers, 'Content-Type': 'application/json', Accept: 'text/event-stream' },
        body: JSON.stringify(body),
      })

      if (res.status === 401) {
        const freshHeaders = await authHeaders(true)
        if (!freshHeaders) {
          throw new Error(SESSION_EXPIRED_MSG)
        }
        headers = freshHeaders
        res = await fetch(`${backendUrl()}/api/v1/ai/chat`, {
          method: 'POST',
          headers: { ...headers, 'Content-Type': 'application/json', Accept: 'text/event-stream' },
          body: JSON.stringify(body),
        })
      }

      lastRequestId = res.headers?.get?.('x-request-id') || null

      if (!res.ok || !res.body) {
        if (res.status === 401) {
          sessionExpired.value = true
          throw new Error(SESSION_EXPIRED_MSG)
        }
        let detail = 'AI sedang mengalami keterbatasan sementara.'
        try {
          const j = await res.json()
          if (j?.detail) detail = typeof j.detail === 'string' ? j.detail : detail
          if (res.status === 429 && j?.detail) detail = j.detail
        } catch { /* ignore */ }
        // [T24 §17] kode referensi singkat — user bisa melaporkannya, dev bisa
        // mencocokkan dengan log backend. Tanpa stack trace / info internal.
        if (lastRequestId) detail = `${detail} (ref: ${lastRequestId.slice(0, 8)})`
        throw new Error(detail)
      }

      // Baca SSE stream: baris "data: {...}"
      const reader = res.body.getReader()
      currentReader = reader
      const decoder = new TextDecoder()
      let buffer = ''
      // Watchdog: bila DELTA PERTAMA tidak kunjung datang dalam 75 detik
      // (provider down/rotasi menggantung), batalkan + tampilkan error —
      // JANGAN biarkan user menatap titik-3 tanpa akhir. Setelah delta
      // pertama mengalir, streaming dianggap sehat (timeout per-chunk ada
      // di backend).
      let gotFirstDelta = false
      let watchdogFired = false
      watchdog = setTimeout(() => {
        if (!gotFirstDelta) {
          watchdogFired = true
          try { reader.cancel('watchdog-timeout') } catch { /* reader sudah lepas */ }
        }
      }, 75_000)

      // [T22 §10] Salin array saat streaming DIBATASI maksimal ~20x/detik.
      // Sebelumnya setiap token delta menyalin seluruh array pesan (O(n) per
      // token) -> re-render daftar penuh. Mutasi `content` tetap terjadi per
      // delta (realtime), hanya array-replace yang dijadwalkan; flush terakhir
      // selalu dilakukan saat stream selesai/gagal supaya tidak ada potongan
      // yang tertinggal.
      const STREAM_COPY_MS = 50
      let lastCopyAt = 0
      let copyTimer: ReturnType<typeof setTimeout> | null = null
      const copyMessages = () => {
        lastCopyAt = Date.now()
        messages.value = [...messages.value]
      }
      const scheduleCopy = () => {
        const wait = STREAM_COPY_MS - (Date.now() - lastCopyAt)
        if (wait <= 0) {
          if (copyTimer) {
            clearTimeout(copyTimer)
            copyTimer = null
          }
          copyMessages()
          return
        }
        if (copyTimer) return
        copyTimer = setTimeout(() => {
          copyTimer = null
          copyMessages()
        }, wait)
      }
      const flushCopy = () => {
        if (copyTimer) {
          clearTimeout(copyTimer)
          copyTimer = null
          copyMessages()
        }
      }

      const handleEvent = (raw: string) => {
        let evt: any
        try {
          evt = JSON.parse(raw)
        } catch {
          return
        }
        if (evt.type === 'meta') {
          conversationId.value = evt.conversation_id || conversationId.value
          streamConvId = evt.conversation_id || streamConvId
          activeStreamConvId.value = streamConvId
          meta.value = {
            provider: evt.provider,
            reason: evt.reason,
            marked_ai_generated: !!evt.marked_ai_generated,
          }
          if (evt.sources?.length) {
            liveMsg(aiMsg).metadata = { sources: evt.sources }
          }
        } else if (evt.type === 'delta') {
          gotFirstDelta = true
          // Mutasi lewat proxy array -> re-render tiap delta (realtime).
          liveMsg(aiMsg).content += evt.text || ''
          scheduleCopy()
        } else if (evt.type === 'done') {
          const m = liveMsg(aiMsg)
          m.streaming = false
          m.provider = evt.provider || meta.value?.provider || null
          flushCopy()
        } else if (evt.type === 'error') {
          const m = liveMsg(aiMsg)
          m.streaming = false
          if (!m.content) {
            // hapus placeholder kosong, tampilkan error
            messages.value = messages.value.filter((x) => toRaw(x) !== toRaw(m))
          }
          error.value = evt.message || 'Terjadi kesalahan pada AI.'
          flushCopy()
          messages.value = [...messages.value]
        }
      }

      try {
        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          let idx
          while ((idx = buffer.indexOf('\n\n')) >= 0) {
            const rawEvent = buffer.slice(0, idx).trim()
            buffer = buffer.slice(idx + 2)
            if (rawEvent.startsWith('data: ')) {
              handleEvent(rawEvent.slice(6))
            }
          }
        }
        // sisa buffer tanpa \n\n penutup
        const rest = buffer.trim()
        if (rest.startsWith('data: ')) handleEvent(rest.slice(6))
      } catch (streamErr) {
        // Abort oleh user (tombol Stop) → bukan error, tandai selesai biasa
        if ((streamErr as any)?.name !== 'AbortError') throw streamErr
        const m = liveMsg(aiMsg)
        m.streaming = false
        if (!m.content) messages.value = messages.value.filter((x) => toRaw(x) !== toRaw(m))
      }

      clearTimeout(watchdog)
      watchdog = null
      if (watchdogFired) {
        throw new Error('AI tidak merespons dalam waktu yang wajar. Silakan kirim ulang pesan Anda.')
      }

      // Stream tertutup normal — pastikan indikator berhenti walau event
      // "done" tidak sempat diterima (server menutup koneksi).
      liveMsg(aiMsg).streaming = false
      messages.value = [...messages.value]
    } catch (e: any) {
      streamFailed = true
      // PENTING: hentikan SEMUA placeholder yang masih "streaming". Tanpa ini
      // titik-3 berputar selamanya bila stream gagal/timeout.
      messages.value = messages.value.map((m) => (m.streaming ? { ...m, streaming: false } : m))
      if ((e as any)?.name === 'AbortError') {
        // Stop oleh user — bukan error. Buang placeholder kosong bila ada.
        messages.value = messages.value.filter((m) => m.content || m.image_url)
      } else {
        logApiError('chat-ai', e, { requestId: lastRequestId })
        error.value = e?.message || 'Gagal mengirim pesan. Coba lagi.'
        // buang placeholder AI kosong agar tidak menyisakan gelembung hampa
        messages.value = messages.value.filter((m) => m.content || m.image_url)
      }
      messages.value = [...messages.value]
    } finally {
      currentReader = null
      if (watchdog) clearTimeout(watchdog)
      // Stream usai -> lepaskan guard DULU agar auto-reload di bawah tetap
      // bisa mengambil jawaban final dari DB via openConversation.
      activeStreamConvId.value = null
      // --- Deteksi pindah tampilan selama stream berjalan ---
      // aiMsg tidak lagi ada di messages.value = user membuka percakapan
      // lain (array pesan sudah diganti hasil fetch DB).
      try {
        const stillOnScreen = aiMsg ? messages.value.some((x) => toRaw(x) === toRaw(aiMsg)) : false
        if (streamConvId && !stillOnScreen && !streamFailed) {
          if (conversationId.value === streamConvId) {
            // User sudah KEMBALI sendiri ke percakapan ini sebelum stream
            // usai -> tampilannya stale (tanpa jawaban). Muat ulang otomatis
            // supaya jawaban langsung terlihat tanpa buka-tutup manual.
            openConversation(streamConvId)
          } else {
            // User masih di percakapan lain -> beri notifikasi + pintasan.
            backgroundDone.value = {
              conversationId: streamConvId,
              title: (text || 'Analisis foto tanaman').slice(0, 60),
            }
          }
        }
        // Segarkan urutan sidebar (updated_at percakapan berubah di server)
        fetchConversations()
      } catch { /* non-kritis */ }
      sending.value = false
    }
  }

  /** Stop generasi streaming yang sedang berjalan (parsel tetap tampil). */
  function stopGeneration() {
    try {
      currentReader?.cancel('user-stop')
    } catch {
      /* reader sudah lepas — abaikan */
    }
  }

  function fileToBase64(file: File): Promise<string> {
    return new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => {
        const s = String(reader.result || '')
        resolve(s.includes(',') ? s.split(',')[1] : s)
      }
      reader.onerror = reject
      reader.readAsDataURL(file)
    })
  }

  // ============================================================
  // Riwayat percakapan
  // ============================================================
  async function fetchConversations(): Promise<ConversationSummary[]> {
    loadingHistory.value = true
    historyError.value = null
    try {
      const params = new URLSearchParams()
      const t = historyFilter.value
      if (t === 'chat' || t === 'analisis') params.set('type', t === 'analisis' ? 'image_analysis' : 'chat')
      if (historySearch.value.trim()) params.set('search', historySearch.value.trim())
      const res = await fetchWithAuthRetry<any>(`${backendUrl()}/api/v1/ai/conversations?${params}`)
      conversations.value = res?.data ?? []
      historyError.value = null
      return conversations.value
    } catch (e: any) {
      console.error('[LangkahTani] fetchConversations error:', e?.message)
      // §11: gagal memuat riwayat ≠ riwayat kosong — tampilkan error + retry
      historyError.value = (sessionExpired.value || isUnauthorizedError(e))
        ? SESSION_EXPIRED_MSG
        : 'Gagal memuat riwayat percakapan. Periksa koneksi lalu coba lagi.'
      return []
    } finally {
      loadingHistory.value = false
    }
  }

  async function openConversation(id: string): Promise<boolean> {
    // GUARD: percakapan ini sedang DI-STREAM -> jangan fetch/replace
    // messages.value (pesan streaming terlepas dari array = tampilan
    // terputus). Stream berjalan tetap menulis ke layar seperti biasa.
    if (activeStreamConvId.value && activeStreamConvId.value === id) return true
    loadingHistory.value = true
    try {
      const res = await fetchWithAuthRetry<any>(`${backendUrl()}/api/v1/ai/conversations/${id}?limit=200`)
      const data = res?.data
      if (!data) return false
      conversationId.value = data.id
      hasMoreMessages.value = !!res?.has_more
      // User membuka percakapan yang barusan selesai di latar -> toast-nya
      // tidak relevan lagi (jawabannya sudah tampil di layar).
      if (backgroundDone.value?.conversationId === id) backgroundDone.value = null
      messages.value = (res?.messages ?? []).map((m: any) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        message_type: m.message_type || 'text',
        image_url: m.image_url || null,
        provider: m.provider || null,
        metadata: m.metadata || null,
        created_at: m.created_at,
      }))
      return true
    } catch (e: any) {
      console.error('[LangkahTani] openConversation error:', e?.message)
      // §11: 404 = percakapan tidak ditemukan/dihapus — pesan spesifik,
      // error lain = gagal memuat (konekasi/server).
      const status = (e as any)?.status ?? (e as any)?.response?.status
      if (sessionExpired.value || status === 401) {
        error.value = SESSION_EXPIRED_MSG
      } else {
        error.value = status === 404
          ? 'Percakapan tidak ditemukan atau sudah dihapus.'
          : 'Gagal membuka percakapan. Periksa koneksi lalu coba lagi.'
      }
      return false
    } finally {
      loadingHistory.value = false
    }
  }

  /** §5: muat halaman pesan LEBIH LAMA (kursor `before` = created_at
   * pesan paling lama yang sedang tampil). Prepend — urutan kronologis
   * tetap terjaga. Guard: hanya saat tidak sedang streaming. */
  async function loadOlderMessages(): Promise<boolean> {
    const id = conversationId.value
    const oldest = messages.value[0]?.created_at
    if (!id || !oldest || loadingOlder.value || sending.value) return false
    loadingOlder.value = true
    try {
      const params = new URLSearchParams({ limit: '200', before: oldest })
      const res = await fetchWithAuthRetry<any>(`${backendUrl()}/api/v1/ai/conversations/${id}?${params}`)
      const older = (res?.messages ?? [])
        .filter((m: any) => m.id && !messages.value.some((x) => x.id === m.id))
        .map((m: any) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          message_type: m.message_type || 'text',
          image_url: m.image_url || null,
          provider: m.provider || null,
          metadata: m.metadata || null,
          created_at: m.created_at,
        }))
      if (older.length) messages.value = [...older, ...messages.value]
      hasMoreMessages.value = !!res?.has_more
      return older.length > 0
    } catch (e: any) {
      console.error('[LangkahTani] loadOlderMessages error:', e?.message)
      return false
    } finally {
      loadingOlder.value = false
    }
  }

  async function deleteConversation(id: string): Promise<boolean> {
    try {
      const res = await fetchWithAuthRetry<any>(`${backendUrl()}/api/v1/ai/conversations/${id}`, {
        method: 'DELETE',
      })
      if (res?.success) {
        conversations.value = conversations.value.filter((c) => c.id !== id)
        if (conversationId.value === id) startNewChat()
        return true
      }
      return false
    } catch (e: any) {
      console.error('[LangkahTani] deleteConversation error:', e?.message)
      if (sessionExpired.value || isUnauthorizedError(e)) {
        error.value = SESSION_EXPIRED_MSG
      }
      return false
    }
  }

  function startNewChat() {
    conversationId.value = null
    backgroundDone.value = null
    messages.value = []
    meta.value = null
    error.value = null
    hasMoreMessages.value = false
    // Keluar EKSPLISIT dari percakapan yang di-stream: lepaskan guard agar
    // klik kembali ke percakapan itu tetap bisa fetch (stream berjalan di
    // latar; jawaban final di-auto-reload saat usai via finally-block).
    activeStreamConvId.value = null
  }

  /** Info provider + kuota harian (additive; gagal = diam saja). */
  async function fetchAIInfo() {
    try {
      const res = await fetchWithAuthRetry<any>(`${backendUrl()}/api/v1/ai/info`)
      dailyUsed.value = res?.daily_used ?? 0
      dailyLimit.value = res?.daily_limit ?? 0
    } catch {
      /* indikator kuota opsional — kegagalan diabaikan */
    }
  }

  return {
    // state
    messages,
    conversationId,
    sending,
    error,
    sessionExpired,
    meta,
    conversations,
    loadingHistory,
    historyError,
    hasMoreMessages,
    loadingOlder,
    historyFilter,
    historySearch,
    mode,
    dailyUsed,
    dailyLimit,
    backgroundDone,
    // aksi
    sendMessage,
    stopGeneration,
    fetchAIInfo,
    fetchConversations,
    openConversation,
    loadOlderMessages,
    deleteConversation,
    startNewChat,
    compressImage,
    uploadImage,
    validateImageFile,
  }
}

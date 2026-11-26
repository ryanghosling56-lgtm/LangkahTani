/**
 * LangkahTani - Admin Chat AI Composable
 * =======================================
 * Fitur ADMIN KELOLA CHAT AI (additive). Endpoint /api/v1/admin/ai/*:
 *   1. Overview        — statistik ringkas
 *   2. Percakapan      — monitoring read-only
 *   3. Model & Provider— CRUD provider/model (registry router AI)
 *   4. Knowledge & Prompt — prompt + sumber knowledge
 *   5. Penggunaan & Limit — usage events + limit dinamis
 * Semua call memakai Bearer token; backend memverifikasi role admin.
 */
export interface BreakerStatusEntry {
  state: 'closed' | 'open' | 'half_open'
  reason: string
  failures: number
  remaining_seconds: number
}

export interface AdminAIOverview {
  totals: {
    conversations: number
    requests: number
    image_analysis: number
    users: number
    success: number
    error: number
    rate_limited: number
    input_tokens: number
    output_tokens: number
  }
  by_provider: { provider: string; requests: number; errors: number; input_tokens: number; output_tokens: number }[]
  daily: { date: string; requests: number; errors: number; image_analysis: number }[]
  models_in_use: { provider: string; name: string; label?: string; supports_text: boolean; supports_image: boolean }[]
  breaker_status?: Record<string, BreakerStatusEntry>
}

export interface AdminAIProvider {
  id: string
  name: string
  slug: string
  /** NAMA environment variable yang menyimpan API key (bukan nilainya) */
  api_key_env: string
  priority: number
  is_active: boolean
  env_key_available: boolean | null
  /** Jumlah credential AKTIF (Tahap 4) — hanya hitungan, tanpa nilai key */
  credentials_active?: number
  models: AdminAIModel[]
}

export interface AdminAIModel {
  id: string
  provider_id: string
  name: string
  label: string
  supports_text: boolean
  supports_image: boolean
  supports_streaming: boolean
  notes: string | null
  priority: number
  is_active: boolean
  /** T29 — klasifikasi 3 kategori eksklusif (dihitung backend dari capability) */
  category?: 'chat_teks' | 'analisis_foto' | 'keduanya' | null
}

/** Ringkasan hasil POST /providers/{id}/sync-models (T29) — hanya angka,
 * tanpa nilai API key apa pun. */
export interface ModelSyncSummary {
  provider: string
  /** jumlah model yang dipilih & diproses pada sinkronisasi ini */
  selected?: number
  /** model baru ditambahkan (is_active=false — admin aktifkan manual) */
  added: number
  /** model ada yang capability/label-nya diperbarui */
  updated: number
  unchanged: number
  /** nama yang dikirim klien tapi tidak ada di katalog hidup provider */
  ignored?: string[]
  /** nama model di DB yang tak lagi ada di katalog provider (TIDAK dihapus) */
  missing: string[]
  total_catalog: number
  categories: { chat_teks: number; analisis_foto: number; keduanya: number }
}

/**
 * Credential / API key (Tahap 4 — registry terpusat, terenkripsi backend).
 * PENTING: `key_masked` SATU-SATUNYA bentuk key yang sampai ke browser
 * (mis. "AIzaS…abcd") — nilai asli tidak pernah dikirim ke frontend.
 * source: 'environment' = baris bootstrap dari .env (key dikelola di .env,
 * tidak dapat dirotasi/dihapus via Admin); 'admin' = tambahan dari UI.
 */
export interface AdminAICredential {
  id: string
  provider_id: string
  provider_slug: string | null
  name: string
  key_masked: string
  source?: 'environment' | 'admin'
  api_key_env?: string
  editable?: boolean
  deletable?: boolean
  project_id: string
  is_active: boolean
  priority: number
  last_used_at: string | null
  last_error: string | null
  status?: 'healthy' | 'cooldown'
  cooldown_kind?: 'quota' | 'auth' | null
  cooldown_remaining_s?: number
  created_at: string | null
}

export interface ProviderTestResult {
  ok: boolean
  model?: string | null
  latency_ms?: number
  sample?: string
  error?: string
}

export interface AdminAIConversationRow {
  id: string
  user_id: string
  user_email: string
  title: string
  type: string
  messages: number
  created_at: string
  updated_at: string
}

export interface AdminAISettings {
  system_prompt: string
  image_analysis_prompt: string
  knowledge_sources: Record<string, boolean>
  limits: { rpm: number; daily: number; image_daily: number }
  custom: boolean
  is_default_prompt: boolean
}

export interface AdminAIUsage {
  totals: {
    requests: number
    input_tokens: number
    output_tokens: number
    success: number
    error: number
    rate_limited: number
  }
  limits: { rpm: number; daily: number; image_daily: number }
  by_model: { model: string; requests: number; errors: number; input_tokens: number; output_tokens: number }[]
  top_users: { user_id: string; email?: string; requests: number; input_tokens: number; output_tokens: number }[]
  recent_errors: { provider: string | null; model: string | null; status: string; request_type: string; created_at: string }[]
  period_days: number
  breaker_status?: Record<string, BreakerStatusEntry>
}

export interface AvailableModel {
  name: string
  label: string
  supports_text: boolean
  supports_image: boolean
  supports_streaming: boolean
  /** T29 — kategori hasil filter backend (chat_teks / analisis_foto / keduanya) */
  category?: 'chat_teks' | 'analisis_foto' | 'keduanya' | null
}

export function useAdminAI() {
  const config = useRuntimeConfig()
  const base = (config.public as any).backendUrl || 'http://localhost:8000'

  async function _authHeaders(): Promise<Record<string, string>> {
    const client = useSupabaseClient<any>()
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) throw new Error('Sesi berakhir, silakan login ulang')
    return { Authorization: `Bearer ${session.access_token}` }
  }

  async function _get<T>(path: string): Promise<T> {
    return await $fetch<T>(`${base}${path}`, { headers: await _authHeaders() })
  }

  async function _send<T>(method: string, path: string, body?: unknown): Promise<T> {
    // ($fetch as any): URL dinamis base+path memicu route-matching typed routes
    // yang berlebihan (TS2321) — pakai fetch polos bertipe manual.
    return await ($fetch as any)(`${base}${path}`, {
      method,
      headers: await _authHeaders(),
      body: body ?? undefined,
    }) as T
  }

  // ---------- 1. Overview ----------
  async function fetchOverview(): Promise<AdminAIOverview | null> {
    try { return await _get<AdminAIOverview>('/api/v1/admin/ai/overview') } catch { return null }
  }

  // ---------- 2. Percakapan ----------
  async function fetchConversations(opts: {
    type?: string; search?: string; limit?: number; offset?: number
  } = {}): Promise<{ data: AdminAIConversationRow[]; limit: number; offset: number } | null> {
    const p = new URLSearchParams()
    if (opts.type) p.set('type', opts.type)
    if (opts.search) p.set('search', opts.search)
    p.set('limit', String(opts.limit ?? 30))
    p.set('offset', String(opts.offset ?? 0))
    try { return await _get(`/api/v1/admin/ai/conversations?${p.toString()}`) } catch { return null }
  }

  async function fetchConversationDetail(id: string): Promise<any | null> {
    try { return await _get(`/api/v1/admin/ai/conversations/${id}`) } catch { return null }
  }

  // ---------- 3. Model & Provider ----------
  async function fetchProviders(): Promise<{
    data: AdminAIProvider[]
    env_fallback: any[]
    credentials_migrasi_pending?: boolean
  } | null> {
    try { return await _get('/api/v1/admin/ai/models') } catch { return null }
  }

  async function fetchAvailableModels(providerId: string): Promise<AvailableModel[]> {
    try {
      const res = await _get<{ provider: string; models: AvailableModel[] }>(
        `/api/v1/admin/ai/providers/${providerId}/available-models`,
      )
      return res.models
    } catch {
      return []
    }
  }

  async function createProvider(payload: Partial<AdminAIProvider>) {
    return await _send<{ data: AdminAIProvider }>('POST', '/api/v1/admin/ai/providers', payload)
  }

  async function updateProvider(id: string, payload: Partial<AdminAIProvider>) {
    return await _send<{ data: AdminAIProvider }>('PATCH', `/api/v1/admin/ai/providers/${id}`, payload)
  }

  async function deleteProvider(id: string) {
    return await _send<{ success: boolean }>('DELETE', `/api/v1/admin/ai/providers/${id}`)
  }

  async function testProvider(id: string): Promise<ProviderTestResult> {
    try {
      return await _send<ProviderTestResult>('POST', `/api/v1/admin/ai/providers/${id}/test`)
    } catch (e: any) {
      return { ok: false, error: e?.data?.detail || e?.message || 'Gagal menjalankan tes' }
    }
  }

  /** T29 — impor/PERBARUI model TERPILIH dari katalog hidup provider.
   * Wajib mengirim nama model: backend menolak sinkronisasi massal agar
   * registry tidak dipenuhi model yang tidak dipakai (hemat token).
   * Melempar error (tanpa nilai key) agar pemanggil bisa menampilkan
   * pesan gagal yang aman. */
  async function syncModels(id: string, modelNames: string[]): Promise<ModelSyncSummary> {
    return await _send<ModelSyncSummary>(
      'POST',
      `/api/v1/admin/ai/providers/${id}/sync-models`,
      { model_names: modelNames },
    )
  }

  /** Bersihkan sisa impor massal lama: hapus SEMUA model nonaktif provider
   * (model aktif tidak disentuh). */
  async function pruneModels(id: string): Promise<{ success: boolean; deleted: number }> {
    return await _send<{ success: boolean; deleted: number }>(
      'POST',
      `/api/v1/admin/ai/providers/${id}/prune-models`,
    )
  }

  async function createModel(payload: Partial<AdminAIModel>) {
    return await _send<{ data: AdminAIModel }>('POST', '/api/v1/admin/ai/models', payload)
  }

  async function updateModel(id: string, payload: Partial<AdminAIModel>) {
    return await _send<{ data: AdminAIModel }>('PATCH', `/api/v1/admin/ai/models/${id}`, payload)
  }

  async function deleteModel(id: string) {
    return await _send<{ success: boolean }>('DELETE', `/api/v1/admin/ai/models/${id}`)
  }

  // ---------- 3b. API Keys / Credentials (Tahap 4 — masked terus) ----------
  async function fetchCredentials(providerId?: string): Promise<{
    data: AdminAICredential[]
    migrasi_pending: boolean
  } | null> {
    try {
      const q = providerId ? `?provider_id=${encodeURIComponent(providerId)}` : ''
      return await _get(`/api/v1/admin/ai/credentials${q}`)
    } catch { return null }
  }

  async function createCredential(payload: {
    provider_id: string
    name: string
    api_key: string
    project_id?: string
    priority?: number
    is_active?: boolean
  }) {
    // api_key hanya dikirim SEKALI saat dibuat — backend enkripsi, response
    // kembali dalam bentuk masked (nilai tak pernah disimpan di frontend).
    return await _send<{ data: AdminAICredential }>('POST', '/api/v1/admin/ai/credentials', payload)
  }

  async function updateCredential(id: string, payload: {
    name?: string
    /** diisi = ROTASI key; dihapus/None = key tidak diubah */
    api_key?: string
    project_id?: string
    priority?: number
    is_active?: boolean
  }) {
    return await _send<{ data: AdminAICredential }>('PATCH', `/api/v1/admin/ai/credentials/${id}`, payload)
  }

  async function deleteCredential(id: string) {
    return await _send<{ success: boolean }>('DELETE', `/api/v1/admin/ai/credentials/${id}`)
  }

  /** Sinkronkan credential .env ke registry (idempotent, tanpa nilai key). */
  async function bootstrapEnvCredentials() {
    return await _send<{ success: boolean; summary: { registered: string[]; skipped: string[]; errors: string[] } }>(
      'POST', '/api/v1/admin/ai/credentials/bootstrap-env',
    )
  }

  // ---------- 4. Knowledge & Prompt ----------
  async function fetchAISettings(): Promise<AdminAISettings | null> {
    try { return await _get<AdminAISettings>('/api/v1/admin/ai/settings') } catch { return null }
  }

  async function updateAISettings(payload: {
    system_prompt?: string | null
    image_analysis_prompt?: string | null
    knowledge_sources?: Record<string, boolean>
    limits?: { rpm: number; daily: number; image_daily: number }
  }) {
    return await _send<{ success: boolean }>('PUT', '/api/v1/admin/ai/settings', payload)
  }

  // ---------- 5. Penggunaan & Limit ----------
  async function fetchUsage(days = 14): Promise<AdminAIUsage | null> {
    try { return await _get<AdminAIUsage>(`/api/v1/admin/ai/usage?days=${days}`) } catch { return null }
  }

  return {
    fetchOverview,
    fetchConversations,
    fetchConversationDetail,
    fetchProviders,
    fetchAvailableModels,
    testProvider,
    syncModels,
    pruneModels,
    createProvider,
    updateProvider,
    deleteProvider,
    createModel,
    updateModel,
    deleteModel,
    fetchCredentials,
    createCredential,
    updateCredential,
    deleteCredential,
    bootstrapEnvCredentials,
    fetchAISettings,
    updateAISettings,
    fetchUsage,
  }
}

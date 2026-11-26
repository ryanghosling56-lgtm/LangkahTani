/**
 * LangkahTani - Pelacakan Baca Artikel (composable)
 * ============================================================
 * Fitur ADDITIVE untuk achievement "Rajin Belajar" (read_10,
 * condition_type 'articles_read', target 10).
 *
 * Prinsip (anti-gaming, konsisten dgn keputusan desain Harvest):
 *   - Satu artikel dihitung SEKALI per user (unique PK (user_id, article_id))
 *     — buka ulang tidak menaikkan counter.
 *   - Hanya artikel PUBLISHED yang tercatat (draft tidak dihitung).
 *   - Counter dihitung via COUNT backend dari tabel read-log — bukan
 *     angka yang bisa ditulis klien.
 *   - Upsert langsung ke Supabase (RLS: user hanya bisa menulis
 *     baris miliknya) — tanpa round-trip ekstra, dedupe di PK.
 */

export interface ArticleReadSummary {
  total: number
  next_target: number
  next_achievement_name: string
  unlocked: boolean
}

export function useArticleReads() {
  const client = useSupabaseClient<any>()
  const config = useRuntimeConfig()

  function backendUrl(): string {
    return config.public.backendUrl || 'http://localhost:8000'
  }

  async function authHeaders(): Promise<Record<string, string> | null> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) return null
    return {
      Authorization: `Bearer ${session.access_token}`,
      'Content-Type': 'application/json',
    }
  }

  /**
   * Catat artikel sebagai dibaca. Idempotent per (user, artikel).
   * Gagal tidak pernah mengganggu pembaca: error ditelan dan dikembalikan
   * sebagai false (pembaca tetap bisa membaca artikelnya).
   */
  async function trackRead(articleId: string): Promise<boolean> {
    if (!articleId) return false
    try {
      const { data: { user } } = await client.auth.getUser()
      if (!user) return false

      const { error } = await client
        .from('article_reads')
        .upsert(
          { user_id: user.id, article_id: articleId },
          { onConflict: 'user_id,article_id', ignoreDuplicates: true },
        )
      if (error) {
        console.error('[LangkahTani] trackRead error:', error.message)
        return false
      }
      return true
    } catch (e: any) {
      console.error('[LangkahTani] trackRead error:', e?.message)
      return false
    }
  }

  /**
   * Ringkasan progress baca untuk tab Prestasi (Panen & Prestasi).
   * NULL => tabel belum ada (migrasi 037 belum dijalankan) => UI sembunyikan panel.
   */
  async function fetchReadSummary(): Promise<ArticleReadSummary | null> {
    try {
      const headers = await authHeaders()
      if (!headers) return null
      return await $fetch<ArticleReadSummary | null>(
        `${backendUrl()}/api/v1/achievements/read-summary`,
        { headers },
      )
    } catch (e: any) {
      // 404 = backend lama (belum restart) / tabel belum ada -> sembunyikan panel
      if (e?.status !== 404) {
        console.error('[LangkahTani] fetchReadSummary error:', e?.data?.detail || e?.message)
      }
      return null
    }
  }

  /**
   * Catat artikel sebagai dibaca LALU evaluasi achievement.
   * Returns daftar achievement yang BARU terbuka (untuk toast celebrasi).
   * Gagal tidak pernah mengganggu pembaca: error ditelan, returns [].
   */
  async function trackReadAndEvaluate(articleId: string): Promise<UnlockedAchievement[]> {
    const ok = await trackRead(articleId)
    if (!ok) return []
    try {
      const headers = await authHeaders()
      if (!headers) return []
      const res = await $fetch<{ unlocked_achievements?: UnlockedAchievement[] }>(
        `${backendUrl()}/api/v1/achievements/evaluate`,
        { method: 'POST', headers },
      )
      return res?.unlocked_achievements ?? []
    } catch (e: any) {
      console.error('[LangkahTani] evaluate after read error:', e?.data?.detail || e?.message)
      return []
    }
  }

  return { trackRead, trackReadAndEvaluate, fetchReadSummary }
}

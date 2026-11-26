/**
 * LangkahTani - Knowledge Engine Composable
 * Manages knowledge articles, search, filters, and contextual insights.
 */
import type {
  KnowledgeArticle,
  KnowledgeCategory,
  DailyKnowledgeInsight,
  TaskKnowledgeLink,
} from '~/types/database.types'

// Category configuration
export const KNOWLEDGE_CATEGORIES: Record<KnowledgeCategory, { label: string; icon: string; color: string; bgColor: string }> = {
  penanaman: { label: 'Penanaman', icon: 'Sprout', color: 'text-emerald-600', bgColor: 'bg-emerald-50 border-emerald-100' },
  perawatan: { label: 'Perawatan', icon: 'Droplets', color: 'text-blue-600', bgColor: 'bg-blue-50 border-blue-100' },
  hama_penyakit: { label: 'Hama & Penyakit', icon: 'Bug', color: 'text-red-600', bgColor: 'bg-red-50 border-red-100' },
  pemupukan: { label: 'Pemupukan', icon: 'FlaskConical', color: 'text-amber-600', bgColor: 'bg-amber-50 border-amber-100' },
  panen: { label: 'Panen', icon: 'Package', color: 'text-purple-600', bgColor: 'bg-purple-50 border-purple-100' },
  tips: { label: 'Tips & FAQ', icon: 'Lightbulb', color: 'text-cyan-600', bgColor: 'bg-cyan-50 border-cyan-100' },
}

// Task keyword to category mapping
const TASK_CATEGORY_MAP: Record<string, KnowledgeCategory[]> = {
  siram: ['perawatan'],
  penyiraman: ['perawatan'],
  air: ['perawatan'],
  pupuk: ['pemupukan'],
  pemupukan: ['pemupukan'],
  NPK: ['pemupukan'],
  pangkas: ['perawatan'],
  pemangkasan: ['perawatan'],
  tanam: ['penanaman'],
  benih: ['penanaman'],
  semai: ['penanaman'],
  panen: ['panen'],
  hama: ['hama_penyakit'],
  penyakit: ['hama_penyakit'],
  kutu: ['hama_penyakit'],
  ulat: ['hama_penyakit'],
  jamur: ['hama_penyakit'],
  daun: ['perawatan', 'hama_penyakit'],
  bunga: ['perawatan'],
  buah: ['perawatan', 'panen'],
  cahaya: ['perawatan'],
  mulsa: ['perawatan'],
}

// Phase to knowledge mapping
const PHASE_KNOWLEDGE_MAP: Record<string, string[]> = {
  persiapan: ['media tanam', 'persiapan', 'benih'],
  penanaman: ['penanaman', 'semai', 'tanam'],
  vegetatif: ['vegetatif', 'penyiraman', 'pemupukan', 'pemangkasan'],
  generatif: ['generatif', 'berbunga', 'berbuah'],
  panen: ['panen'],
}

export function useKnowledge() {
  const client = useSupabaseClient<any>()

  // State
  const articles = useState<KnowledgeArticle[]>('knowledge-articles', () => [])
  const featuredArticles = useState<KnowledgeArticle[]>('knowledge-featured', () => [])
  const currentArticle = useState<KnowledgeArticle | null>('knowledge-current', () => null)
  const loading = useState<boolean>('knowledge-loading', () => false)
  const searchQuery = useState<string>('knowledge-search', () => '')
  const selectedCategory = useState<KnowledgeCategory | null>('knowledge-category', () => null)
  const selectedPlant = useState<string | null>('knowledge-plant', () => null)

  /**
   * Fetch all articles with optional filters
   */
  async function fetchArticles(options?: {
    category?: KnowledgeCategory
    plantId?: string
    search?: string
    limit?: number
    featured?: boolean
  }): Promise<KnowledgeArticle[]> {
    loading.value = true
    try {
      let query = client
        .from('knowledge_articles')
        // Kolom list RINGAN (§3): tanpa `content` (HTML besar) — konsumen
        // list hanya butuh meta (judul/summary/gambar/kategori/read_time).
        // Halaman detail tetap ambil content penuh via fetchArticle().
        // (literal tunggal — parser select type supabase butuh literal)
        .select('id,title,summary,image_url,category,tags,plant_id,related_phase,read_time_minutes,difficulty,is_featured,status,created_at,updated_at')
        .eq('status', 'published')
        .order('is_featured', { ascending: false })
        .order('created_at', { ascending: false })

      if (options?.category) {
        query = query.eq('category', options.category)
      }
      if (options?.plantId) {
        query = query.eq('plant_id', options.plantId)
      }
      if (options?.featured) {
        query = query.eq('is_featured', true)
      }
      if (options?.search) {
        query = query.or(`title.ilike.%${options.search}%,summary.ilike.%${options.search}%,tags.cs.{${options.search}}`)
      }
      if (options?.limit) {
        query = query.limit(options.limit)
      }

      const { data, error } = await query

      if (error) {
        console.error('[LangkahTani] Fetch knowledge error:', error)
        return []
      }

      const result = (data || []) as KnowledgeArticle[]

      if (!options) {
        articles.value = result
      }

      return result
    } catch (e) {
      console.error('[LangkahTani] Knowledge fetch error:', e)
      return []
    } finally {
      loading.value = false
    }
  }

  /**
   * Fetch a single article by ID
   */
  async function fetchArticle(id: string): Promise<KnowledgeArticle | null> {
    try {
      const { data, error } = await client
        .from('knowledge_articles')
        .select('*')
        .eq('id', id)
        .eq('status', 'published')
        .single()

      if (error) {
        console.error('[LangkahTani] Fetch article error:', error)
        return null
      }

      currentArticle.value = data as KnowledgeArticle
      return currentArticle.value
    } catch (e) {
      console.error('[LangkahTani] Article fetch error:', e)
      return null
    }
  }

  /**
   * Fetch related articles based on category, plant, or tags
   */
  async function fetchRelatedArticles(article: KnowledgeArticle, limit = 3): Promise<KnowledgeArticle[]> {
    try {
      let query = client
        .from('knowledge_articles')
        .select('*')
        .eq('status', 'published')
        .neq('id', article.id)
        .limit(limit)

      // Prioritize same category
      query = query.eq('category', article.category)

      const { data, error } = await query

      if (error) {
        console.error('[LangkahTani] Fetch related error:', error)
        return []
      }

      return (data || []) as KnowledgeArticle[]
    } catch (e) {
      console.error('[LangkahTani] Related fetch error:', e)
      return []
    }
  }

  /**
   * Get contextual knowledge insight based on crop, phase, and weather
   */
  async function getDailyInsight(
    cropName: string,
    phaseName: string,
    dayNumber: number,
    weatherCondition?: string,
  ): Promise<DailyKnowledgeInsight | null> {
    try {
      // Build search terms based on context
      const searchTerms: string[] = []

      // Add phase-related terms
      const phaseKey = phaseName.toLowerCase()
      if (PHASE_KNOWLEDGE_MAP[phaseKey]) {
        searchTerms.push(...PHASE_KNOWLEDGE_MAP[phaseKey])
      }

      // Add weather-related terms
      if (weatherCondition?.includes('hujan') || weatherCondition?.includes('rain')) {
        searchTerms.push('penyiraman', 'kelembapan')
      }

      // Add crop-specific terms
      if (cropName.toLowerCase().includes('cabai')) {
        searchTerms.push('cabai', 'hama', 'ulat')
      }

      // Fetch relevant articles
      const { data } = await client
        .from('knowledge_articles')
        .select('*')
        .eq('status', 'published')
        .or(`tags.cs.{${searchTerms.join(',')}},title.ilike.%${cropName}%`)
        .eq('is_featured', true)
        .limit(5)

      if (!data || data.length === 0) {
        // Fallback: get any featured article
        const { data: fallback } = await client
          .from('knowledge_articles')
          .select('*')
          .eq('status', 'published')
          .eq('is_featured', true)
          .limit(1)

        if (fallback && fallback.length > 0) {
          return {
            article: fallback[0] as KnowledgeArticle,
            reason: `Tips untuk hari ke-${dayNumber} tanaman ${cropName}`,
            relevance: 'low',
          }
        }
        return null
      }

      // Pick the most relevant article
      const article = data[Math.floor(Math.random() * data.length)] as KnowledgeArticle

      // Build contextual reason
      let reason = ''
      if (phaseKey.includes('vegetatif')) {
        reason = `Tanaman ${cropName} sedang dalam fase vegetatif. Pelajari tips perawatan untuk fase ini.`
      } else if (phaseKey.includes('generatif')) {
        reason = `Tanaman ${cropName} memasuki fase pembuahan. Kenali tanda-tanda yang perlu diperhatikan.`
      } else if (phaseKey.includes('persiapan')) {
        reason = `Persiapkan segala kebutuhan untuk menanam ${cropName} dengan benar.`
      } else {
        reason = `Pelajari panduan untuk hari ke-${dayNumber} tanaman ${cropName}.`
      }

      return {
        article,
        reason,
        relevance: 'high',
      }
    } catch (e) {
      console.error('[LangkahTani] Daily insight error:', e)
      return null
    }
  }

  /**
   * Find knowledge links for a specific task
   */
  async function getTaskKnowledgeLinks(
    taskText: string,
    plantId?: string,
  ): Promise<TaskKnowledgeLink[]> {
    try {
      const taskLower = taskText.toLowerCase()
      const links: TaskKnowledgeLink[] = []

      // Find matching categories based on task keywords
      const matchingCategories = new Set<KnowledgeCategory>()
      for (const [keyword, categories] of Object.entries(TASK_CATEGORY_MAP)) {
        if (taskLower.includes(keyword)) {
          categories.forEach(c => matchingCategories.add(c))
        }
      }

      if (matchingCategories.size === 0) {
        // Fallback to tips category
        matchingCategories.add('tips')
      }

      // Fetch articles for matching categories
      const { data } = await client
        .from('knowledge_articles')
        .select('*')
        .eq('status', 'published')
        .in('category', Array.from(matchingCategories))
        .order('is_featured', { ascending: false })
        .limit(3)

      if (!data) return links

      for (const article of data) {
        // Create context-appropriate label
        let label = 'Pelajari cara melakukannya'
        if (taskLower.includes('siram')) label = 'Panduan penyiraman yang benar'
        else if (taskLower.includes('pupuk')) label = 'Tips pemupukan optimal'
        else if (taskLower.includes('pangkas')) label = 'Teknik pemangkasan'
        else if (taskLower.includes('hama') || taskLower.includes('kutu')) label = 'Pengendalian hama'
        else if (taskLower.includes('tanam')) label = 'Cara menanam dengan benar'

        links.push({
          taskText,
          article: article as KnowledgeArticle,
          linkLabel: label,
        })
      }

      return links
    } catch (e) {
      console.error('[LangkahTani] Task knowledge error:', e)
      return []
    }
  }

  /**
   * Find knowledge related to health scan diagnosis
   */
  async function getScanKnowledgeLinks(
    diagnosis: string,
    detectedIssues: Array<{ issue: string; severity: string }>,
  ): Promise<KnowledgeArticle[]> {
    try {
      const keywords = new Set<string>()

      // Extract keywords from diagnosis
      const diagLower = diagnosis.toLowerCase()
      if (diagLower.includes('kutu')) keywords.add('kutu')
      if (diagLower.includes('ulat')) keywords.add('ulat')
      if (diagLower.includes('jamur')) keywords.add('jamur')
      if (diagLower.includes('busuk')) keywords.add('busuk akar')
      if (diagLower.includes('hama')) keywords.add('hama')
      if (diagLower.includes('sehat')) keywords.add('perawatan')

      // Extract from issues
      for (const issue of detectedIssues) {
        const issueLower = issue.issue.toLowerCase()
        if (issueLower.includes('kutu')) keywords.add('kutu')
        if (issueLower.includes('ulat')) keywords.add('ulat')
        if (issueLower.includes('jamur')) keywords.add('jamur')
        if (issueLower.includes('daun')) keywords.add('daun')
        if (issueLower.includes('akar')) keywords.add('busuk akar')
      }

      if (keywords.size === 0) {
        keywords.add('tips')
      }

      const { data } = await client
        .from('knowledge_articles')
        .select('*')
        .eq('status', 'published')
        .or(`tags.cs.{${Array.from(keywords).join(',')}},category.eq.hama_penyakit`)
        .limit(3)

      return (data || []) as KnowledgeArticle[]
    } catch (e) {
      console.error('[LangkahTani] Scan knowledge error:', e)
      return []
    }
  }

  /**
   * Search articles by full-text
   */
  async function searchArticles(query: string): Promise<KnowledgeArticle[]> {
    if (!query.trim()) return []

    try {
      const { data } = await client
        .from('knowledge_articles')
        .select('*')
        .eq('status', 'published')
        .or(`title.ilike.%${query}%,summary.ilike.%${query}%,tags.cs.{${query}}`)
        .order('is_featured', { ascending: false })
        .limit(20)

      return (data || []) as KnowledgeArticle[]
    } catch (e) {
      console.error('[LangkahTani] Search error:', e)
      return []
    }
  }

  return {
    // State
    articles: computed(() => articles.value),
    featuredArticles: computed(() => featuredArticles.value),
    currentArticle: computed(() => currentArticle.value),
    loading: computed(() => loading.value),
    searchQuery,
    selectedCategory,
    selectedPlant,

    // Actions
    fetchArticles,
    fetchArticle,
    fetchRelatedArticles,
    getDailyInsight,
    getTaskKnowledgeLinks,
    getScanKnowledgeLinks,
    searchArticles,
  }
}

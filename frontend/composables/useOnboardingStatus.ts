/**
 * LangkahTani - Onboarding Status Composable
 * Checks if user has completed onboarding (has crops in user_crops table)
 */

export function useOnboardingStatus() {
  const client = useSupabaseClient<any>()
  const user = useSupabaseUser()

  const isOnboarded = useState<boolean>('user-onboarded', () => false)
  const checking = useState<boolean>('onboarded-checking', () => false)
  // Revisi gerbang onboarding: perlu state "sudah pernah dicek atau belum".
  // Tanpa ini, halaman yang TERKUNCI akan berkedip menampilkan gerbang
  // sesaat pada user yang SUDAH onboarding (isOnboarded default false
  // sebelum query pertama selesai).
  const checked = useState<boolean>('onboarded-checked', () => false)

  /**
   * Check if user has completed onboarding
   * Returns true if user has at least one crop in user_crops table
   */
  async function checkOnboardingStatus(): Promise<boolean> {
    // Get user from session (useSupabaseUser may not be hydrated yet)
    const { data: { session } } = await client.auth.getSession()
    const userId = session?.user?.id

    if (!userId) {
      isOnboarded.value = false
      checked.value = true
      return false
    }

    checking.value = true
    try {
      const { count, error } = await client
        .from('user_crops')
        .select('id', { count: 'exact', head: true })
        .eq('user_id', userId)

      if (error) {
        // Table might not exist yet - assume not onboarded
        console.warn('[LangkahTani] checkOnboardingStatus error:', error.message)
        isOnboarded.value = false
        return false
      }

      isOnboarded.value = (count || 0) > 0
      return isOnboarded.value
    } catch (e) {
      console.warn('[LangkahTani] checkOnboardingStatus exception:', e)
      isOnboarded.value = false
      return false
    } finally {
      checking.value = false
      checked.value = true
    }
  }

  /**
   * Mark onboarding as completed (call after saving first crop)
   */
  function markOnboarded() {
    isOnboarded.value = true
    checked.value = true
  }

  return {
    isOnboarded: computed(() => isOnboarded.value),
    checking: computed(() => checking.value),
    checked: computed(() => checked.value),
    checkOnboardingStatus,
    markOnboarded,
  }
}

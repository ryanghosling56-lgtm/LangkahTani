/**
 * LangkahTani - Admin Middleware
 * Protects /admin routes. Redirects users without role='admin' to /dashboard.
 */
export default defineNuxtRouteMiddleware(async (to) => {
  const user = useSupabaseUser()

  // Not authenticated at all → auth page
  if (!user.value) {
    return navigateTo('/auth')
  }

  const { checkAdmin } = useAdmin()
  const isAdminUser = await checkAdmin()

  if (!isAdminUser) {
    return navigateTo('/dashboard')
  }
})
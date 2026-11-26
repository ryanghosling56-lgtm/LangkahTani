/**
 * LangkahTani - Auth Middleware
 * Protects private routes. Redirects unauthenticated users to /auth,
 * preserving the originally requested path via ?redirect= so the user
 * is brought back after logging in.
 */
export default defineNuxtRouteMiddleware((to) => {
  const user = useSupabaseUser()

  // If user is not authenticated, redirect to auth page (keep original target)
  if (!user.value) {
    const target = to.fullPath && to.fullPath !== '/' ? to.fullPath : ''
    return navigateTo(target ? `/auth?redirect=${encodeURIComponent(target)}` : '/auth')
  }
})

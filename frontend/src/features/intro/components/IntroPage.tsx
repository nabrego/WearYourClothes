import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/hooks/useAuth'

export function IntroPage() {
  const { user } = useAuth()
  const location = useLocation()

  // Signed-in people opening the site (or returning from Google sign-in) go straight to their
  // calendar. Clicking the logo is in-app navigation, so it still shows this page.
  if (user && location.key === 'default') return <Navigate to="/calendar" replace />

  return (
    <section className="mx-auto grid min-h-[60dvh] max-w-[640px] content-center justify-items-center py-12 text-center">
      <h1 className="text-[clamp(2.25rem,6vw,3.6rem)] leading-[1.05] tracking-[-0.02em]">Wear<wbr />Your<wbr />Clothes</h1>
      <p className="mx-auto mt-4 max-w-[34ch] text-[1.15rem] leading-normal text-mid">Log what you wear, see what you actually use, and pack from clothes you own.</p>
    </section>
  )
}

import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { useSignOut } from '../features/auth/hooks/useSignOut'
import { buttonQuiet } from './ui'
import { cn } from '../lib/cn'
import { ErrorBoundary } from './ErrorScreen'

const LINKS = [
  { to: '/', label: 'Calendar' },
  { to: '/wardrobe', label: 'Wardrobe' },
  { to: '/packing', label: 'Packing' },
  { to: '/dashboard', label: 'Dashboard' },
]

export function AppShell() {
  const signOut = useSignOut()
  const { pathname } = useLocation()

  return (
    <div className="mx-auto max-w-[1120px] px-6 pb-20 max-sm:px-4">
      <header className="mb-8 flex flex-wrap items-center gap-x-8 gap-y-2 border-b border-dark py-5 max-sm:justify-between">
        <NavLink to="/" className="text-[1.15rem] font-semibold no-underline">WearYourClothes</NavLink>
        <nav aria-label="Main" className="flex flex-1 flex-wrap gap-x-5 gap-y-1 max-sm:order-3 max-sm:basis-full">
          {LINKS.map(({ to, label }) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => cn('py-1 text-mid no-underline', isActive && 'text-light underline underline-offset-5')}>{label}</NavLink>
          ))}
        </nav>
        <button type="button" className={buttonQuiet} disabled={signOut.isPending} onClick={() => signOut.mutate()}>
          Sign out
        </button>
      </header>
      <main>
        {/* Keyed by page, so leaving a crashed page clears the error. */}
        <ErrorBoundary key={pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>
    </div>
  )
}

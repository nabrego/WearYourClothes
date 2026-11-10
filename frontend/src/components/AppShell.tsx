import { NavLink, Outlet } from 'react-router-dom'
import { useSignOut } from '../features/auth/hooks/useSignOut'

const LINKS = [
  { to: '/', label: 'Calendar' },
  { to: '/wardrobe', label: 'Wardrobe' },
  { to: '/packing', label: 'Packing' },
  { to: '/dashboard', label: 'Dashboard' },
]

export function AppShell() {
  const signOut = useSignOut()

  return (
    <div className="shell">
      <header className="shell-header">
        <NavLink to="/" className="wordmark">WearYourClothes</NavLink>
        <nav aria-label="Main">
          {LINKS.map(({ to, label }) => (
            <NavLink key={to} to={to} end={to === '/'} className="nav-link">{label}</NavLink>
          ))}
        </nav>
        <button type="button" className="button-quiet" disabled={signOut.isPending} onClick={() => signOut.mutate()}>
          Sign out
        </button>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  )
}

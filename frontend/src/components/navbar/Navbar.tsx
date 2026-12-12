import { NavLink } from 'react-router-dom'
import { useAuth } from '../../features/auth/hooks/useAuth'
import { useSignOut } from '../../features/auth/hooks/useSignOut'
import { cn } from '../../lib/cn'
import { buttonQuiet } from '../ui'
import { GarmentIcon } from './GarmentIcon'
import type { GarmentId } from './GarmentIcon'

const LINKS: { to: string; label: string; garment: GarmentId }[] = [
  { to: '/calendar', label: 'Calendar', garment: 'tee' },
  { to: '/wardrobe', label: 'Wardrobe', garment: 'coat' },
  { to: '/packing', label: 'Packing', garment: 'jeans' },
  { to: '/dashboard', label: 'Dashboard', garment: 'dress' },
]

/** The header as a clothes rail: each page hangs from it as a garment, and hovering one sets it swinging. */
export function Navbar() {
  const { user, openSignIn } = useAuth()
  const signOut = useSignOut()

  return (
    <header className="mb-8 flex flex-wrap items-end gap-x-8 gap-y-3 border-b border-dark pt-3 pb-3 max-sm:justify-between">
      <NavLink to="/" className="mb-0.5 text-[1.15rem] font-semibold no-underline">WearYourClothes</NavLink>
      <nav aria-label="Main" className="relative flex flex-1 flex-wrap gap-x-7 max-sm:order-3 max-sm:basis-full max-sm:justify-between max-sm:gap-x-2">
        {/* The rail the hangers hook onto. */}
        <span
          aria-hidden="true"
          className="absolute inset-x-0 top-0 h-px bg-dark before:absolute before:-top-0.75 before:left-0 before:size-1.75 before:rounded-full before:bg-dark after:absolute after:-top-0.75 after:right-0 after:size-1.75 after:rounded-full after:bg-dark"
        />
        {LINKS.map(({ to, label, garment }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) => cn('group flex flex-col items-center text-mid no-underline transition-colors hover:text-light', isActive && 'text-light')}
          >
            {({ isActive }) => (
              <>
                <span
                  aria-hidden="true"
                  className={cn('origin-top', isActive ? 'motion-safe:animate-swing' : 'motion-safe:group-hover:animate-swing')}
                >
                  <GarmentIcon
                    id={garment}
                    className={cn('h-11 w-10 transition-colors duration-300', isActive ? 'text-light' : 'text-dark group-hover:text-light')}
                  />
                </span>
                <span className={cn('-mt-0.5 py-0.5', isActive && 'underline underline-offset-5')}>{label}</span>
              </>
            )}
          </NavLink>
        ))}
      </nav>
      {user ? (
        <button type="button" className={buttonQuiet} disabled={signOut.isPending} onClick={() => signOut.mutate()}>
          Sign out
        </button>
      ) : (
        <button type="button" className={buttonQuiet} onClick={openSignIn}>Sign in</button>
      )}
    </header>
  )
}

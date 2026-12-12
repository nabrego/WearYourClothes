import { Outlet, useLocation } from 'react-router-dom'
import { ErrorBoundary } from './ErrorScreen'
import { Navbar } from './navbar/Navbar'

export function AppShell() {
  const { pathname } = useLocation()

  return (
    <div className="mx-auto max-w-[1120px] px-6 pb-20 max-sm:px-4">
      <Navbar />
      <main>
        <ErrorBoundary key={pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>
    </div>
  )
}

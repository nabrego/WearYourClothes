import { useCallback, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { ErrorScreen, signInErrorKind } from '../../../components/ErrorScreen'
import type { SignInErrorKind } from '../../../components/ErrorScreen'
import { PageLoader } from '../../../components/Status'
import { AuthContext } from '../hooks/useAuth'
import { useCurrentUser } from '../hooks/useCurrentUser'
import { SignInDialog } from './SignInDialog'

type SignInState = { open: false } | { open: true; error: SignInErrorKind | null }

function takeSignInError(): SignInState {
  const url = new URL(window.location.href)
  const kind = signInErrorKind(url.searchParams.get('auth_error'))
  if (url.searchParams.has('auth_error')) {
    url.searchParams.delete('auth_error')
    window.history.replaceState(window.history.state, '', url)
  }
  return kind ? { open: true, error: kind } : { open: false }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const { data: user, isPending, error } = useCurrentUser()
  const [signIn, setSignIn] = useState(takeSignInError)

  const openSignIn = useCallback(() => setSignIn({ open: true, error: null }), [])
  const signedIn = Boolean(user)
  const requireAuth = useCallback(
    (action: () => void) => (signedIn ? action() : openSignIn()),
    [signedIn, openSignIn],
  )
  const value = useMemo(() => ({ user: user ?? null, openSignIn, requireAuth }), [user, openSignIn, requireAuth])

  if (isPending) return <PageLoader />
  if (error) return <ErrorScreen error={error} fullScreen />

  return (
    <AuthContext value={value}>
      {children}
      {signIn.open && !user && <SignInDialog error={signIn.error} onClose={() => setSignIn({ open: false })} />}
    </AuthContext>
  )
}

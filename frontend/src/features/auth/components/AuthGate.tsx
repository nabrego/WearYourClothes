import { useState } from 'react'
import type { ReactNode } from 'react'
import { ErrorScreen, signInErrorKind } from '../../../components/ErrorScreen'
import { PageLoader } from '../../../components/Status'
import { useCurrentUser } from '../hooks/useCurrentUser'
import { SignInPage } from './SignInPage'

function takeSignInError() {
  const url = new URL(window.location.href)
  const kind = signInErrorKind(url.searchParams.get('auth_error'))
  if (url.searchParams.has('auth_error')) {
    url.searchParams.delete('auth_error')
    window.history.replaceState(window.history.state, '', url)
  }
  return kind
}

export function AuthGate({ children }: { children: ReactNode }) {
  const { data: user, isPending, error } = useCurrentUser()
  const [signInError] = useState(takeSignInError)

  if (isPending) return <PageLoader />
  if (error) return <ErrorScreen error={error} fullScreen />
  if (!user) return signInError ? <ErrorScreen kind={signInError} fullScreen /> : <SignInPage />
  return children
}

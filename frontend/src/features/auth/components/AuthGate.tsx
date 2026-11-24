import type { ReactNode } from 'react'
import { ErrorScreen } from '../../../components/ErrorScreen'
import { PageLoader } from '../../../components/Status'
import { useCurrentUser } from '../hooks/useCurrentUser'
import { SignInPage } from './SignInPage'

export function AuthGate({ children }: { children: ReactNode }) {
  const { data: user, isPending, error } = useCurrentUser()

  if (isPending) return <PageLoader />
  if (error) return <ErrorScreen error={error} fullScreen />
  if (!user) return <SignInPage />
  return children
}

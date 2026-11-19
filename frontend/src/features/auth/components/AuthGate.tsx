import type { ReactNode } from 'react'
import { ErrorNotice, PageLoader } from '../../../components/Status'
import { useCurrentUser } from '../hooks/useCurrentUser'
import { SignInPage } from './SignInPage'

export function AuthGate({ children }: { children: ReactNode }) {
  const { data: user, isPending, error } = useCurrentUser()

  if (isPending) return <PageLoader />
  if (error) return <div className="sign-in-error"><ErrorNotice error={error} /></div>
  if (!user) return <SignInPage />
  return children
}

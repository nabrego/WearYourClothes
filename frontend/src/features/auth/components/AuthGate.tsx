import type { ReactNode } from 'react'
import { ErrorNotice, PageLoader } from '../../../components/Status'
import { GOOGLE_LOGIN_URL } from '../../../lib/api'
import { useCurrentUser } from '../hooks/useCurrentUser'

export function AuthGate({ children }: { children: ReactNode }) {
  const { data: user, isPending, error } = useCurrentUser()

  if (isPending) return <PageLoader />
  if (error) return <div className="sign-in"><ErrorNotice error={error} /></div>
  if (!user) {
    return (
      <div className="sign-in">
        <h1>WearYourClothes</h1>
        <p>Log what you wear, see what you actually use, and pack from clothes you own.</p>
        <a className="button" href={GOOGLE_LOGIN_URL}>Sign in with Google</a>
      </div>
    )
  }
  return children
}

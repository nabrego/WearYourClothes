import { createContext, useContext } from 'react'
import type { CurrentUser } from './useCurrentUser'

export interface AuthContextValue {
  user: CurrentUser | null
  openSignIn: () => void
  /** Runs `action` when signed in; otherwise opens the sign-in popup instead. */
  requireAuth: (action: () => void) => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider')
  return value
}

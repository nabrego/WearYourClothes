import { useQuery } from '@tanstack/react-query'
import { ApiError, apiGet } from '../../../lib/api'

export interface CurrentUser {
  id: string
  display_name: string
  email: string
}

export const currentUserKey = ['current-user']

/** Resolves to null when nobody is signed in. */
export function useCurrentUser() {
  return useQuery({
    queryKey: currentUserKey,
    queryFn: async () => {
      try {
        return await apiGet<CurrentUser>('/api/v1/users/me')
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
    retry: false,
    staleTime: Infinity,
  })
}

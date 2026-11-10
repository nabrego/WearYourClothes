import { useMutation, useQueryClient } from '@tanstack/react-query'
import { apiWrite, clearCsrfToken } from '../../../lib/api'
import { currentUserKey } from './useCurrentUser'

export function useSignOut() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: () => apiWrite<void>('POST', '/auth/logout'),
    onSuccess: () => {
      clearCsrfToken()
      queryClient.setQueryData(currentUserKey, null)
      // Keep the current-user query alive: AuthGate is subscribed to it.
      queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== currentUserKey[0] })
    },
  })
}

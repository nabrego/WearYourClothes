import { useMutation, useQueryClient } from '@tanstack/react-query'
import { apiWrite } from '../../../lib/api'
import { queryKeys } from '../../../lib/queries'
import type { CalendarEntry, Outfit } from '../../../lib/types'

function useRefreshCalendar() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.outfits }),
      queryClient.invalidateQueries({ queryKey: queryKeys.calendarEntries }),
    ])
}

export function useCreateDayOutfit() {
  const refresh = useRefreshCalendar()

  return useMutation({
    mutationFn: async ({ date, itemIds }: { date: string; itemIds: number[] }) => {
      const outfit = await apiWrite<Outfit>('POST', '/api/v1/outfits/', { clothing_item_ids: itemIds })
      try {
        await apiWrite<CalendarEntry>('POST', '/api/v1/calendar-entries/', {
          outfit_id: outfit.id,
          calendar_date: date,
        })
      } catch (error) {
        // Don't leave an outfit behind that no day points to.
        await apiWrite<void>('DELETE', `/api/v1/outfits/${outfit.id}`).catch(() => undefined)
        throw error
      }
    },
    onSettled: refresh,
  })
}

export function useUpdateOutfit() {
  const refresh = useRefreshCalendar()

  return useMutation({
    mutationFn: ({ outfitId, itemIds }: { outfitId: number; itemIds: number[] }) =>
      apiWrite<Outfit>('PATCH', `/api/v1/outfits/${outfitId}`, { clothing_item_ids: itemIds }),
    onSuccess: refresh,
  })
}

export function useRemoveDayOutfit() {
  const refresh = useRefreshCalendar()

  return useMutation({
    mutationFn: async ({ entry, outfit }: { entry: CalendarEntry; outfit: Outfit }) => {
      await apiWrite<void>('DELETE', `/api/v1/calendar-entries/${entry.id}`)
      if (outfit.calendar_entries.length === 1) {
        await apiWrite<void>('DELETE', `/api/v1/outfits/${outfit.id}`)
      }
    },
    onSettled: refresh,
  })
}

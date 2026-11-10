import { useQuery } from '@tanstack/react-query'
import { apiGet } from './api'
import type { CalendarEntry, ClothingItem, Outfit } from './types'

export const queryKeys = {
  clothingItems: ['clothing-items'],
  outfits: ['outfits'],
  calendarEntries: ['calendar-entries'],
}

export function useClothingItems() {
  return useQuery({
    queryKey: queryKeys.clothingItems,
    queryFn: () => apiGet<ClothingItem[]>('/api/v1/clothing-items/'),
  })
}

export function useOutfits() {
  return useQuery({
    queryKey: queryKeys.outfits,
    queryFn: () => apiGet<Outfit[]>('/api/v1/outfits/'),
  })
}

export function useCalendarEntries() {
  return useQuery({
    queryKey: queryKeys.calendarEntries,
    queryFn: () => apiGet<CalendarEntry[]>('/api/v1/calendar-entries/'),
  })
}

// Download links last 15 minutes, so refresh them well before they expire.
const IMAGE_URL_STALE_MS = 10 * 60 * 1000

export function useImageUrl(imageId: string) {
  return useQuery({
    queryKey: ['image-url', imageId],
    queryFn: () => apiGet<{ url: string }>(`/api/v1/images/${imageId}/url`),
    staleTime: IMAGE_URL_STALE_MS,
    refetchInterval: IMAGE_URL_STALE_MS,
    retry: false,
    select: ({ url }) => url,
  })
}

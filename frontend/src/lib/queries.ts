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
// Mirrors MAX_URL_BATCH_SIZE in backend/src/images/constants.py.
const IMAGE_URL_BATCH_SIZE = 100

type ImageUrlBatch = { urls: Record<string, { url: string; expires_at: string }> }
type Pending = { resolve: (url: string) => void; reject: (error: unknown) => void }

// Every image on a page asks for its link at once. Requests made in the same tick
// are collected and sent as one call per batch, rather than one call per image.
let queued = new Map<string, Pending[]>()
let flushScheduled = false

function flushImageUrls() {
  const batch = queued
  queued = new Map()
  flushScheduled = false

  const ids = [...batch.keys()]
  for (let start = 0; start < ids.length; start += IMAGE_URL_BATCH_SIZE) {
    const chunk = ids.slice(start, start + IMAGE_URL_BATCH_SIZE)
    const query = new URLSearchParams(chunk.map((id) => ['ids', id]))
    apiGet<ImageUrlBatch>(`/api/v1/images/urls?${query}`).then(
      ({ urls }) => {
        for (const id of chunk) {
          const found = urls[id]
          for (const { resolve, reject } of batch.get(id) ?? []) {
            if (found) resolve(found.url)
            else reject(new Error('This image is not available.'))
          }
        }
      },
      (error: unknown) => {
        for (const id of chunk) batch.get(id)?.forEach(({ reject }) => reject(error))
      },
    )
  }
}

function fetchImageUrl(imageId: string): Promise<string> {
  return new Promise((resolve, reject) => {
    queued.set(imageId, [...(queued.get(imageId) ?? []), { resolve, reject }])
    if (!flushScheduled) {
      flushScheduled = true
      setTimeout(flushImageUrls, 0)
    }
  })
}

export function useImageUrl(imageId: string) {
  return useQuery({
    queryKey: ['image-url', imageId],
    queryFn: () => fetchImageUrl(imageId),
    staleTime: IMAGE_URL_STALE_MS,
    refetchInterval: IMAGE_URL_STALE_MS,
    retry: false,
  })
}

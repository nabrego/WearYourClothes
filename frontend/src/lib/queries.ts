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
// How long to collect requests before sending them. Images that scroll into view
// together report in the same moment, so a short window catches all of them.
const IMAGE_URL_BATCH_WINDOW_MS = 10
// An image that is still processing has no link yet. Check again with a growing
// delay (5s, 10s, 20s, then every 30s) for a few minutes before giving up until
// the next scheduled refresh.
const IMAGE_NOT_READY_RETRIES = 8
const IMAGE_NOT_READY_MAX_DELAY_MS = 30 * 1000

/** The server left this image out: missing, someone else's, or not processed yet. */
class ImageNotReadyError extends Error {
  constructor() {
    super('This image is not available yet.')
  }
}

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
            else reject(new ImageNotReadyError())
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
      setTimeout(flushImageUrls, IMAGE_URL_BATCH_WINDOW_MS)
    }
  })
}

/** A photo's download link. Pass `enabled: false` until the photo is near view. */
export function useImageUrl(imageId: string, { enabled = true }: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: ['image-url', imageId],
    queryFn: () => fetchImageUrl(imageId),
    enabled,
    staleTime: IMAGE_URL_STALE_MS,
    refetchInterval: IMAGE_URL_STALE_MS,
    // Other failures (signed out, storage down) won't fix themselves in seconds.
    retry: (failures, error) => error instanceof ImageNotReadyError && failures < IMAGE_NOT_READY_RETRIES,
    retryDelay: (failures) => Math.min(5000 * 2 ** failures, IMAGE_NOT_READY_MAX_DELAY_MS),
  })
}

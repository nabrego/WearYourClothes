import { useQuery } from '@tanstack/react-query'
import { useSignedIn } from '../features/auth/hooks/useCurrentUser'
import { apiGet } from './api'
import type { CalendarEntry, ClothingItem, Outfit } from './types'

export const queryKeys = {
  clothingItems: ['clothing-items'],
  outfits: ['outfits'],
  calendarEntries: ['calendar-entries'],
}

export function useClothingItems() {
  const signedIn = useSignedIn()
  return useQuery({
    queryKey: queryKeys.clothingItems,
    queryFn: () => (signedIn ? apiGet<ClothingItem[]>('/api/v1/clothing-items/') : Promise.resolve([])),
  })
}

export function useOutfits() {
  const signedIn = useSignedIn()
  return useQuery({
    queryKey: queryKeys.outfits,
    queryFn: () => (signedIn ? apiGet<Outfit[]>('/api/v1/outfits/') : Promise.resolve([])),
  })
}

export function useCalendarEntries() {
  const signedIn = useSignedIn()
  return useQuery({
    queryKey: queryKeys.calendarEntries,
    queryFn: () => (signedIn ? apiGet<CalendarEntry[]>('/api/v1/calendar-entries/') : Promise.resolve([])),
  })
}

const IMAGE_URL_STALE_MS = 10 * 60 * 1000
const IMAGE_URL_BATCH_SIZE = 100
const IMAGE_URL_BATCH_WINDOW_MS = 10
const IMAGE_NOT_READY_RETRIES = 8
const IMAGE_NOT_READY_MAX_DELAY_MS = 30 * 1000

class ImageNotReadyError extends Error {
  constructor() {
    super('This image is not available yet.')
  }
}

type ImageUrlBatch = { urls: Record<string, { url: string; expires_at: string }> }
type Pending = { resolve: (url: string) => void; reject: (error: unknown) => void }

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

export function useImageUrl(imageId: string, { enabled = true }: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: ['image-url', imageId],
    queryFn: () => fetchImageUrl(imageId),
    enabled,
    staleTime: IMAGE_URL_STALE_MS,
    refetchInterval: IMAGE_URL_STALE_MS,
    retry: (failures, error) => error instanceof ImageNotReadyError && failures < IMAGE_NOT_READY_RETRIES,
    retryDelay: (failures) => Math.min(5000 * 2 ** failures, IMAGE_NOT_READY_MAX_DELAY_MS),
  })
}

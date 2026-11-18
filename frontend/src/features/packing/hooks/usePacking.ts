import { useMutation, useMutationState, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { ApiError, apiGet, apiWrite } from '../../../lib/api'

export interface Destination {
  id: number
  name: string
  admin1?: string
  country?: string
  latitude: number
  longitude: number
  timezone: string
}

export interface TripBag {
  id: number
  bag_type: string
}

export interface TripEvent {
  id: number
  name: string
  event_date: string | null
  activity_type: string
}

export interface Trip {
  id: number
  name: string
  destination_name: string
  arrival_date: string
  departure_date: string
  bags: TripBag[]
  events: TripEvent[]
}

export interface Placement {
  kind: 'bag' | 'worn' | 'unassigned'
  bag_id: number | null
}

export interface DailyWeather {
  date: string
  source_kind: 'forecast' | 'seasonal_estimate'
  temperature_min_c: number | null
  temperature_max_c: number | null
  precipitation_probability_percent: number | null
  precipitation_mm: number | null
}

export interface PackedItem {
  item_id: number
  placement: Placement
  requirement_ids: string[]
  explanation: string
}

export interface Essential {
  name: string
  quantity: number
  placement: Placement
  requirement_ids?: string[]
  explanation: string
}

export interface PackingResponse {
  created_at: string | null
  status: 'needs_input' | 'complete' | 'partial' | 'failed'
  missing_inputs: string[]
  warnings: string[]
  result: {
    items: PackedItem[]
    essentials: Essential[]
    // Suggestions, weather and missing dates are absent from lists saved before they existed.
    unmet_requirements: { requirement_id: string; explanation: string; suggestion?: string | null }[]
    weather?: DailyWeather[]
    weather_missing_dates?: string[]
  } | null
}

const SEARCH_DELAY_MS = 300
const MIN_SEARCH_LENGTH = 2

export function useDestinationSearch(text: string) {
  const [query, setQuery] = useState(text)

  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [text])

  return useQuery({
    queryKey: ['destination-search', query],
    enabled: query.length >= MIN_SEARCH_LENGTH,
    staleTime: Infinity,
    queryFn: async (): Promise<Destination[]> => {
      const params = new URLSearchParams({ name: query, count: '5', format: 'json' })
      const response = await fetch(`https://geocoding-api.open-meteo.com/v1/search?${params}`)
      if (!response.ok) throw new Error('City search is unavailable. Try again.')
      const body: { results?: Destination[] } = await response.json()
      return body.results ?? []
    },
  })
}

const tripsKey = ['trips']
const packingKey = (tripId: number) => ['packing', tripId]
const runPackingKey = ['run-packing']

export function useTrips() {
  return useQuery({ queryKey: tripsKey, queryFn: () => apiGet<Trip[]>('/api/v1/trips/') })
}

export function useTrip(tripId: number) {
  return useQuery({
    queryKey: [...tripsKey, tripId],
    queryFn: () => apiGet<Trip>(`/api/v1/trips/${tripId}`),
  })
}

/** The most recent saved packing list for a trip, or null if none has been generated. */
export function useLatestPacking(tripId: number) {
  return useQuery({
    queryKey: packingKey(tripId),
    queryFn: async () => {
      try {
        return await apiGet<PackingResponse>(`/api/v1/trips/${tripId}/packing-recommendation`)
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null
        throw error
      }
    },
  })
}

export function useCreateTrip() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (body: Record<string, unknown>) => apiWrite<Trip>('POST', '/api/v1/trips/', body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: tripsKey }),
  })
}

/** Deletes a trip along with its bags, events and saved packing lists. */
export function useDeleteTrip() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (tripId: number) => apiWrite<void>('DELETE', `/api/v1/trips/${tripId}`),
    // Only the list is refreshed. The trip's own cached queries are left for the cache
    // to drop once unused: removing them while its page is still open refetches them.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: tripsKey, exact: true }),
  })
}

/**
 * Runs the packing agent. The result is stored in the cache from here rather than
 * in the caller, so it still lands if the user leaves the page while it runs.
 */
export function useRunPacking() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationKey: runPackingKey,
    mutationFn: (tripId: number) =>
      apiWrite<PackingResponse>('POST', `/api/v1/trips/${tripId}/packing-recommendation`),
    onSuccess: (response, tripId) => queryClient.setQueryData(packingKey(tripId), response),
  })
}

/** The latest packing run for this trip, from any page: whether it's running, and its error. */
export function usePackingRun(tripId: number) {
  const runs = useMutationState({
    filters: { mutationKey: runPackingKey, predicate: (mutation) => mutation.state.variables === tripId },
    select: (mutation) => ({ status: mutation.state.status, error: mutation.state.error }),
  })
  const latest = runs.at(-1)
  return { isRunning: latest?.status === 'pending', error: latest?.status === 'error' ? latest.error : null }
}

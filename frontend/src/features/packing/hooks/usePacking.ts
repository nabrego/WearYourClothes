import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { apiWrite } from '../../../lib/api'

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

export interface Trip {
  id: number
  bags: TripBag[]
}

export interface Placement {
  kind: 'bag' | 'worn' | 'unassigned'
  bag_id: number | null
}

export interface PackingResponse {
  status: 'needs_input' | 'complete' | 'partial' | 'failed'
  missing_inputs: string[]
  warnings: string[]
  result: {
    items: { item_id: number; placement: Placement; explanation: string }[]
    essentials: { name: string; quantity: number; placement: Placement; explanation: string }[]
    unmet_requirements: { requirement_id: string; explanation: string }[]
    assumptions: string[]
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

export function useCreateTrip() {
  return useMutation({
    mutationFn: (body: Record<string, unknown>) => apiWrite<Trip>('POST', '/api/v1/trips/', body),
  })
}

export function useRunPacking() {
  return useMutation({
    mutationFn: (tripId: number) =>
      apiWrite<PackingResponse>('POST', `/api/v1/trips/${tripId}/packing-recommendation`),
  })
}

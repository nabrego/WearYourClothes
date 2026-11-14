// Shapes returned by the FastAPI backend. Shared because several features read them.

export type ClothingStatus = 'active' | 'retired' | 'donated'

export interface ClothingItem {
  id: number
  name: string
  image_id: string
  category: string
  clothing_type: string
  purchase_price: string | null
  purchase_date: string | null
  warmth_level: string | null
  formality: string | null
  status: ClothingStatus
  created_at: string
}

export interface CalendarEntry {
  id: number
  outfit_id: number
  calendar_date: string
}

export interface Outfit {
  id: number
  is_favorite: boolean | null
  clothing_items: ClothingItem[]
  calendar_entries: CalendarEntry[]
}

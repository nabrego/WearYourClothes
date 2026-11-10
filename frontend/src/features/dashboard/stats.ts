import type { ClothingItem, Outfit } from '../../lib/types'

export interface ItemStats {
  item: ClothingItem
  wears: number
  costPerWear: number | null
}

/** One wear is one past or current calendar day whose outfit includes the item. */
export function buildItemStats(items: ClothingItem[], outfits: Outfit[], today: string): ItemStats[] {
  const wears = new Map<number, number>()
  for (const outfit of outfits) {
    const days = outfit.calendar_entries.filter((entry) => entry.calendar_date <= today).length
    for (const { id } of outfit.clothing_items) wears.set(id, (wears.get(id) ?? 0) + days)
  }

  return items.map((item) => {
    const count = wears.get(item.id) ?? 0
    const price = item.purchase_price === null ? null : Number(item.purchase_price)
    return { item, wears: count, costPerWear: price !== null && count > 0 ? price / count : null }
  })
}

export function wearsByCategory(stats: ItemStats[]): { category: string; wears: number }[] {
  const totals = new Map<string, number>()
  for (const { item, wears } of stats) totals.set(item.category, (totals.get(item.category) ?? 0) + wears)
  return [...totals].map(([category, wears]) => ({ category, wears })).sort((a, b) => b.wears - a.wears)
}

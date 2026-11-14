import type { ClothingItem, Outfit } from './types'

export interface ItemStats {
  item: ClothingItem
  wears: number
  costPerWear: number | null
  /** The most recent past or current day the item was worn, as `YYYY-MM-DD`. */
  lastWorn: string | null
}

/** Past and current days each item was worn. Future planned days don't count. */
function wornDays(outfits: Outfit[], today: string): Map<number, string[]> {
  const days = new Map<number, string[]>()
  for (const outfit of outfits) {
    const dates = outfit.calendar_entries.map((entry) => entry.calendar_date).filter((date) => date <= today)
    for (const { id } of outfit.clothing_items) days.set(id, [...(days.get(id) ?? []), ...dates])
  }
  return days
}

/** One wear is one past or current calendar day whose outfit includes the item. */
export function buildItemStats(items: ClothingItem[], outfits: Outfit[], today: string): ItemStats[] {
  const days = wornDays(outfits, today)

  return items.map((item) => {
    const dates = days.get(item.id) ?? []
    const price = item.purchase_price === null ? null : Number(item.purchase_price)
    return {
      item,
      wears: dates.length,
      costPerWear: price !== null && dates.length > 0 ? price / dates.length : null,
      lastWorn: dates.length > 0 ? dates.reduce((latest, date) => (date > latest ? date : latest)) : null,
    }
  })
}

export function itemsByCategory(items: ClothingItem[]): { category: string; count: number }[] {
  const totals = new Map<string, number>()
  for (const { category } of items) totals.set(category, (totals.get(category) ?? 0) + 1)
  return [...totals].map(([category, count]) => ({ category, count })).sort((a, b) => b.count - a.count)
}

export interface MonthUtilization {
  /** The month as `YYYY-MM`. */
  month: string
  worn: number
  owned: number
}

export const UTILIZATION_MONTHS = 12

/**
 * For each month, how many distinct items were worn out of the items owned then.
 *
 * Owned means bought by the end of that month (or no purchase date) and either still
 * active, or worn that month. Retired and donated items don't record when they left,
 * so they only count toward the months they were actually worn.
 */
export function monthlyUtilization(items: ClothingItem[], outfits: Outfit[], today: string): MonthUtilization[] {
  const wornByMonth = new Map<string, Set<number>>()
  for (const [id, dates] of wornDays(outfits, today)) {
    for (const date of dates) {
      const month = date.slice(0, 7)
      wornByMonth.set(month, (wornByMonth.get(month) ?? new Set()).add(id))
    }
  }

  // From the first month with a wear (at most a year back) through the current month.
  const current = today.slice(0, 7)
  const first = [...wornByMonth.keys()].reduce((earliest, month) => (month < earliest ? month : earliest), current)
  const [year, monthIndex] = current.split('-').map(Number)
  const months: string[] = []
  for (let back = 0; back < UTILIZATION_MONTHS; back++) {
    const date = new Date(year, monthIndex - 1 - back, 1)
    const month = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`
    if (month < first) break
    months.push(month)
  }

  return months.map((month) => {
    const worn = wornByMonth.get(month) ?? new Set<number>()
    const monthEnd = `${month}-31`
    const owned = items.filter(
      (item) =>
        (item.purchase_date === null || item.purchase_date <= monthEnd) &&
        (item.status === 'active' || worn.has(item.id)),
    ).length
    return { month, worn: worn.size, owned }
  })
}

export type ItemSort = 'newest' | 'most_worn' | 'least_worn' | 'price_asc' | 'price_desc' | 'cost_per_wear_asc' | 'cost_per_wear_desc'

export const SORT_LABELS: Record<ItemSort, string> = {
  newest: 'Newest first',
  most_worn: 'Most worn',
  least_worn: 'Least worn',
  price_asc: 'Price: low to high',
  price_desc: 'Price: high to low',
  cost_per_wear_asc: 'Cost per wear: low to high',
  cost_per_wear_desc: 'Cost per wear: high to low',
}

const newestFirst = (a: ItemStats, b: ItemStats) => b.item.created_at.localeCompare(a.item.created_at)

/** Orders missing values last in either direction, then breaks ties newest first. */
function byNumber(value: (stats: ItemStats) => number | null, direction: 1 | -1) {
  return (a: ItemStats, b: ItemStats) => {
    const x = value(a)
    const y = value(b)
    if (x === null || y === null) return x === y ? newestFirst(a, b) : x === null ? 1 : -1
    return (x - y) * direction || newestFirst(a, b)
  }
}

const price = ({ item }: ItemStats) => (item.purchase_price === null ? null : Number(item.purchase_price))

const COMPARATORS: Record<ItemSort, (a: ItemStats, b: ItemStats) => number> = {
  newest: newestFirst,
  most_worn: byNumber(({ wears }) => wears, -1),
  least_worn: byNumber(({ wears }) => wears, 1),
  price_asc: byNumber(price, 1),
  price_desc: byNumber(price, -1),
  cost_per_wear_asc: byNumber(({ costPerWear }) => costPerWear, 1),
  cost_per_wear_desc: byNumber(({ costPerWear }) => costPerWear, -1),
}

export function sortItemStats(stats: ItemStats[], sort: ItemSort): ItemStats[] {
  return [...stats].sort(COMPARATORS[sort])
}

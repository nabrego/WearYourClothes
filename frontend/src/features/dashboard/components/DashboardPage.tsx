import { useMemo, useState } from 'react'
import { SortSelect } from '../../../components/SortSelect'
import { ErrorScreen } from '../../../components/ErrorScreen'
import { PageLoader } from '../../../components/Status'
import { formatDay, formatMoney, fromIsoDate, humanize, toIsoDate } from '../../../lib/format'
import { useClothingItems, useOutfits } from '../../../lib/queries'
import { buildItemStats, itemsByCategory, monthlyUtilization, sortItemStats } from '../../../lib/stats'
import type { ItemSort, ItemStats } from '../../../lib/stats'
import { buttonQuiet, hint, num, stack } from '../../../components/ui'
import { cn } from '../../../lib/cn'

const TABLE_SIZE = 10
const ALL_CATEGORIES = ''
const SORTS: ItemSort[] = [
  'newest',
  'most_worn',
  'least_worn',
  'price_asc',
  'price_desc',
  'cost_per_wear_asc',
  'cost_per_wear_desc',
]

const monthFormat = new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' })
const percent = new Intl.NumberFormat(undefined, { style: 'percent' })

/** Numbers in the wide item table never wrap, so it scrolls sideways on phones instead. */
const itemNum = cn(num, 'whitespace-nowrap pl-3')

function Figure({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="grid gap-0.5 border-t border-dark pt-2.5">
      <span className="text-[1.6rem] leading-[1.2] tabular-nums">{value}</span>
      <span className={hint}>{label}</span>
    </div>
  )
}

function ItemTable({ stats }: { stats: ItemStats[] }) {
  const [sort, setSort] = useState<ItemSort>('newest')
  const [category, setCategory] = useState(ALL_CATEGORIES)
  const [showAll, setShowAll] = useState(false)

  const categories = [...new Set(stats.map(({ item }) => item.category))].sort()
  const rows = sortItemStats(
    stats.filter(({ item }) => category === ALL_CATEGORIES || item.category === category),
    sort,
  )
  const visible = showAll ? rows : rows.slice(0, TABLE_SIZE)

  return (
    <section>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
        <h2>Your items</h2>
        <div className="mb-3 flex flex-wrap gap-2">
          <select aria-label="Category" className="w-auto" value={category} onChange={(event) => setCategory(event.target.value)}>
            <option value={ALL_CATEGORIES}>All categories</option>
            {categories.map((value) => <option key={value} value={value}>{humanize(value)}</option>)}
          </select>
          <SortSelect options={SORTS} value={sort} onChange={setSort} />
        </div>
      </div>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              <th scope="col">Item</th>
              <th scope="col" className={itemNum}>Price</th>
              <th scope="col" className={itemNum}>Wears</th>
              <th scope="col" className={itemNum}>Cost per wear</th>
              <th scope="col" className={itemNum}>Last worn</th>
            </tr>
          </thead>
          <tbody>
            {visible.map(({ item, wears, costPerWear, lastWorn }) => (
              <tr key={item.id}>
                <td className="min-w-[9rem]">
                  {item.name}
                  {item.status !== 'active' && <span className={hint}> ({item.status})</span>}
                </td>
                <td className={itemNum}>{item.purchase_price === null ? '—' : formatMoney(Number(item.purchase_price))}</td>
                <td className={itemNum}>{wears}</td>
                <td className={itemNum}>{costPerWear === null ? '—' : formatMoney(costPerWear)}</td>
                <td className={itemNum}>{lastWorn === null ? 'Never' : formatDay(lastWorn)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > TABLE_SIZE && (
        <button type="button" className={cn(buttonQuiet, 'mt-2.5')} onClick={() => setShowAll(!showAll)}>
          {showAll ? 'Show fewer' : `Show all ${rows.length}`}
        </button>
      )}
    </section>
  )
}

export function DashboardPage() {
  const items = useClothingItems()
  const outfits = useOutfits()

  const today = toIsoDate(new Date())
  const stats = useMemo(
    () => buildItemStats(items.data ?? [], outfits.data ?? [], today),
    [items.data, outfits.data, today],
  )
  const utilization = useMemo(
    () => monthlyUtilization(items.data ?? [], outfits.data ?? [], today),
    [items.data, outfits.data, today],
  )

  const error = items.error ?? outfits.error
  if (error) return <ErrorScreen error={error} />
  if (!items.data || !outfits.data) return <PageLoader label="Loading your statistics" />

  if (stats.length === 0) {
    return (
      <>
        <h1>Dashboard</h1>
        <p>Add clothes and log outfits to see your statistics.</p>
      </>
    )
  }

  const active = stats.filter(({ item }) => item.status === 'active')
  const totalSpent = stats.reduce((sum, { item }) => sum + Number(item.purchase_price ?? 0), 0)
  const totalWears = stats.reduce((sum, { wears }) => sum + wears, 0)
  const neverWorn = active.filter(({ wears }) => wears === 0).length

  return (
    <div className={stack}>
      <div>
        <h1>Dashboard</h1>
        <div className="mt-5 grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] gap-4">
          <Figure label="Active items" value={active.length} />
          <Figure label="Spent on clothes" value={formatMoney(totalSpent)} />
          <Figure label="Wears logged" value={totalWears} />
          <Figure label={neverWorn === 1 ? 'Item never worn' : 'Items never worn'} value={neverWorn} />
        </div>
      </div>

      <ItemTable stats={stats} />

      <div className="grid grid-cols-[repeat(auto-fit,minmax(270px,1fr))] gap-10">
        <section>
          <h2>Wardrobe utilization</h2>
          <p className={hint}>The share of your wardrobe you wore at least once each month.</p>
          <table>
            <thead>
              <tr>
                <th scope="col">Month</th>
                <th scope="col" className={num}>Items worn</th>
                <th scope="col" className={num}>Utilization</th>
              </tr>
            </thead>
            <tbody>
              {utilization.map(({ month, worn, owned }) => (
                <tr key={month}>
                  <td>
                    {monthFormat.format(fromIsoDate(`${month}-01`))}
                    {month === today.slice(0, 7) && <span className={hint}> so far</span>}
                  </td>
                  <td className={num}>{worn} of {owned}</td>
                  <td className={num}>{owned === 0 ? 'None owned' : percent.format(worn / owned)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section>
          <h2>Items by category</h2>
          <table>
            <thead><tr><th scope="col">Category</th><th scope="col" className={num}>Items</th></tr></thead>
            <tbody>
              {itemsByCategory(active.map(({ item }) => item)).map(({ category, count }) => (
                <tr key={category}><td>{humanize(category)}</td><td className={num}>{count}</td></tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  )
}

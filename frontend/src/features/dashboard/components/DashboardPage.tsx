import { useMemo, useState } from 'react'
import { SortSelect } from '../../../components/SortSelect'
import { ErrorNotice, PageLoader } from '../../../components/Status'
import { formatDay, formatMoney, fromIsoDate, humanize, toIsoDate } from '../../../lib/format'
import { useClothingItems, useOutfits } from '../../../lib/queries'
import { buildItemStats, itemsByCategory, monthlyUtilization, sortItemStats } from '../../../lib/stats'
import type { ItemSort, ItemStats } from '../../../lib/stats'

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

function Figure({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="figure">
      <span className="figure-value">{value}</span>
      <span className="hint">{label}</span>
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
      <div className="section-head">
        <h2>Your items</h2>
        <div className="section-controls">
          <select aria-label="Category" value={category} onChange={(event) => setCategory(event.target.value)}>
            <option value={ALL_CATEGORIES}>All categories</option>
            {categories.map((value) => <option key={value} value={value}>{humanize(value)}</option>)}
          </select>
          <SortSelect options={SORTS} value={sort} onChange={setSort} />
        </div>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Item</th>
              <th scope="col" className="number">Price</th>
              <th scope="col" className="number">Wears</th>
              <th scope="col" className="number">Cost per wear</th>
              <th scope="col" className="number">Last worn</th>
            </tr>
          </thead>
          <tbody>
            {visible.map(({ item, wears, costPerWear, lastWorn }) => (
              <tr key={item.id}>
                <td>
                  {item.name}
                  {item.status !== 'active' && <span className="hint"> ({item.status})</span>}
                </td>
                <td className="number">{item.purchase_price === null ? '—' : formatMoney(Number(item.purchase_price))}</td>
                <td className="number">{wears}</td>
                <td className="number">{costPerWear === null ? '—' : formatMoney(costPerWear)}</td>
                <td className="number">{lastWorn === null ? 'Never' : formatDay(lastWorn)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > TABLE_SIZE && (
        <button type="button" className="button-quiet table-more" onClick={() => setShowAll(!showAll)}>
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
  if (error) return <ErrorNotice error={error} />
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
    <div className="stack">
      <div>
        <h1>Dashboard</h1>
        <div className="figures">
          <Figure label="Active items" value={active.length} />
          <Figure label="Spent on clothes" value={formatMoney(totalSpent)} />
          <Figure label="Wears logged" value={totalWears} />
          <Figure label={neverWorn === 1 ? 'Item never worn' : 'Items never worn'} value={neverWorn} />
        </div>
      </div>

      <ItemTable stats={stats} />

      <div className="tables">
        <section>
          <h2>Wardrobe utilization</h2>
          <p className="hint">The share of your wardrobe you wore at least once each month.</p>
          <table>
            <thead>
              <tr>
                <th scope="col">Month</th>
                <th scope="col" className="number">Items worn</th>
                <th scope="col" className="number">Utilization</th>
              </tr>
            </thead>
            <tbody>
              {utilization.map(({ month, worn, owned }) => (
                <tr key={month}>
                  <td>
                    {monthFormat.format(fromIsoDate(`${month}-01`))}
                    {month === today.slice(0, 7) && <span className="hint"> so far</span>}
                  </td>
                  <td className="number">{worn} of {owned}</td>
                  <td className="number">{owned === 0 ? 'None owned' : percent.format(worn / owned)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section>
          <h2>Items by category</h2>
          <table>
            <thead><tr><th scope="col">Category</th><th scope="col" className="number">Items</th></tr></thead>
            <tbody>
              {itemsByCategory(active.map(({ item }) => item)).map(({ category, count }) => (
                <tr key={category}><td>{humanize(category)}</td><td className="number">{count}</td></tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  )
}

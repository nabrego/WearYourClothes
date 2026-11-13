import { useMemo, useState } from 'react'
import { ErrorNotice, PageLoader } from '../../../components/Status'
import { formatMoney, fromIsoDate, humanize, toIsoDate } from '../../../lib/format'
import { useClothingItems, useOutfits } from '../../../lib/queries'
import { buildItemStats, itemsByCategory, monthlyUtilization } from '../stats'
import type { ItemStats } from '../stats'

const LIST_SIZE = 5
const LAST_WORN_SIZE = 10
const ALL_CATEGORIES = ''
const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`

const dayFormat = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
const monthFormat = new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' })
const percent = new Intl.NumberFormat(undefined, { style: 'percent' })

function WearTable({ title, rows }: { title: string; rows: ItemStats[] }) {
  return (
    <section>
      <h2>{title}</h2>
      <WearRows rows={rows} />
    </section>
  )
}

function WearRows({ rows }: { rows: ItemStats[] }) {
  if (rows.length === 0) return <p className="hint">Nothing to show yet.</p>
  return (
    <table>
      <thead><tr><th scope="col">Item</th><th scope="col" className="number">Wears</th></tr></thead>
      <tbody>
        {rows.map(({ item, wears }) => (
          <tr key={item.id}><td>{item.name}</td><td className="number">{wears}</td></tr>
        ))}
      </tbody>
    </table>
  )
}

function MostWorn({ stats }: { stats: ItemStats[] }) {
  const [category, setCategory] = useState(ALL_CATEGORIES)
  const categories = [...new Set(stats.map(({ item }) => item.category))].sort()
  const rows = stats
    .filter(({ item, wears }) => wears > 0 && (category === ALL_CATEGORIES || item.category === category))
    .sort((a, b) => b.wears - a.wears)
    .slice(0, LIST_SIZE)

  return (
    <section>
      <div className="section-head">
        <h2>Most worn</h2>
        <select aria-label="Category" value={category} onChange={(event) => setCategory(event.target.value)}>
          <option value={ALL_CATEGORIES}>All categories</option>
          {categories.map((value) => <option key={value} value={value}>{humanize(value)}</option>)}
        </select>
      </div>
      <WearRows rows={rows} />
    </section>
  )
}

function LastWorn({ rows }: { rows: ItemStats[] }) {
  const [showAll, setShowAll] = useState(false)
  // Longest since worn first, with never-worn items at the top.
  const sorted = [...rows].sort((a, b) => (a.lastWorn ?? '').localeCompare(b.lastWorn ?? ''))
  const visible = showAll ? sorted : sorted.slice(0, LAST_WORN_SIZE)

  return (
    <section>
      <h2>Last worn</h2>
      <table>
        <thead><tr><th scope="col">Item</th><th scope="col" className="number">Last worn</th></tr></thead>
        <tbody>
          {visible.map(({ item, lastWorn }) => (
            <tr key={item.id}>
              <td>{item.name}</td>
              <td className="number">{lastWorn === null ? 'Never' : dayFormat.format(fromIsoDate(lastWorn))}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {sorted.length > LAST_WORN_SIZE && (
        <button type="button" className="button-quiet table-more" onClick={() => setShowAll(!showAll)}>
          {showAll ? 'Show fewer' : `Show all ${sorted.length}`}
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
  const leastWorn = [...active].sort((a, b) => a.wears - b.wears).slice(0, LIST_SIZE)
  const costed = stats
    .filter(({ item }) => item.purchase_price !== null)
    .sort((a, b) => (a.costPerWear ?? Infinity) - (b.costPerWear ?? Infinity))
  const totalSpent = stats.reduce((sum, { item }) => sum + Number(item.purchase_price ?? 0), 0)
  const neverWorn = active.filter(({ wears }) => wears === 0).length

  return (
    <div className="stack">
      <div>
        <h1>Dashboard</h1>
        <p>
          You own {plural(active.length, 'active item')} and have spent {formatMoney(totalSpent)} on your wardrobe.
          {' '}{neverWorn === 0 ? 'You have worn all of them.' : `${plural(neverWorn, 'item')} still ${neverWorn === 1 ? 'has' : 'have'} no logged wears.`}
        </p>
      </div>

      <div className="tables">
        <MostWorn stats={stats} />
        <WearTable title="Least worn" rows={leastWorn} />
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
        <LastWorn rows={active} />
      </div>

      <section>
        <h2>Cost per wear</h2>
        <table>
          <thead>
            <tr>
              <th scope="col">Item</th>
              <th scope="col" className="number">Price</th>
              <th scope="col" className="number">Wears</th>
              <th scope="col" className="number">Cost per wear</th>
            </tr>
          </thead>
          <tbody>
            {costed.map(({ item, wears, costPerWear }) => (
              <tr key={item.id}>
                <td>{item.name}</td>
                <td className="number">{formatMoney(Number(item.purchase_price))}</td>
                <td className="number">{wears}</td>
                <td className="number">{costPerWear === null ? 'Not worn yet' : formatMoney(costPerWear)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  )
}

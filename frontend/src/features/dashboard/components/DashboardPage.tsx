import { useMemo } from 'react'
import { ErrorNotice, PageLoader } from '../../../components/Status'
import { formatMoney, humanize, toIsoDate } from '../../../lib/format'
import { useClothingItems, useOutfits } from '../../../lib/queries'
import { buildItemStats, wearsByCategory } from '../stats'
import type { ItemStats } from '../stats'

const LIST_SIZE = 5
const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`

function WearTable({ title, rows }: { title: string; rows: ItemStats[] }) {
  return (
    <section>
      <h2>{title}</h2>
      <table>
        <thead><tr><th scope="col">Item</th><th scope="col" className="number">Wears</th></tr></thead>
        <tbody>
          {rows.map(({ item, wears }) => (
            <tr key={item.id}><td>{item.name}</td><td className="number">{wears}</td></tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

export function DashboardPage() {
  const items = useClothingItems()
  const outfits = useOutfits()

  const stats = useMemo(
    () => buildItemStats(items.data ?? [], outfits.data ?? [], toIsoDate(new Date())),
    [items.data, outfits.data],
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
  const mostWorn = stats.filter(({ wears }) => wears > 0).sort((a, b) => b.wears - a.wears).slice(0, LIST_SIZE)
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
        {mostWorn.length > 0 && <WearTable title="Most worn" rows={mostWorn} />}
        <WearTable title="Least worn" rows={leastWorn} />
        <section>
          <h2>Wears by category</h2>
          <table>
            <thead><tr><th scope="col">Category</th><th scope="col" className="number">Wears</th></tr></thead>
            <tbody>
              {wearsByCategory(stats).map(({ category, wears }) => (
                <tr key={category}><td>{humanize(category)}</td><td className="number">{wears}</td></tr>
              ))}
            </tbody>
          </table>
        </section>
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

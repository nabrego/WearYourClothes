import { useMemo, useState } from 'react'
import { ItemImage } from '../../../components/ItemImage'
import { SortSelect } from '../../../components/SortSelect'
import { ErrorScreen } from '../../../components/ErrorScreen'
import { useAuth } from '../../auth/hooks/useAuth'
import { PageLoader } from '../../../components/Status'
import { formatDay, formatMoney, toIsoDate } from '../../../lib/format'
import { useClothingItems, useOutfits } from '../../../lib/queries'
import { buildItemStats, sortItemStats } from '../../../lib/stats'
import type { ItemSort } from '../../../lib/stats'
import type { ClothingItem } from '../../../lib/types'
import { ItemFormDialog } from './ItemFormDialog'
import { button, controls, hint, pageBar } from '../../../components/ui'
import { cn } from '../../../lib/cn'

const SORTS: ItemSort[] = ['newest', 'most_worn', 'least_worn', 'price_asc', 'price_desc']

export function WardrobePage() {
  const items = useClothingItems()
  const outfits = useOutfits()
  const [sort, setSort] = useState<ItemSort>('newest')
  const [adding, setAdding] = useState(false)
  const { requireAuth } = useAuth()
  const [editing, setEditing] = useState<ClothingItem | null>(null)

  const today = toIsoDate(new Date())
  const sorted = useMemo(
    () => sortItemStats(buildItemStats(items.data ?? [], outfits.data ?? [], today), sort),
    [items.data, outfits.data, today, sort],
  )

  const error = items.error ?? outfits.error
  if (error) return <ErrorScreen error={error} />
  if (!items.data || !outfits.data) return <PageLoader label="Loading your wardrobe" />

  return (
    <>
      <div className={pageBar}>
        <h1>Wardrobe</h1>
        <div className={controls}>
          {sorted.length > 1 && <SortSelect options={SORTS} value={sort} onChange={setSort} />}
          <button type="button" className={button} onClick={() => requireAuth(() => setAdding(true))}>Add item</button>
        </div>
      </div>

      {sorted.length === 0 ? (
        <p>Your wardrobe is empty. Add your first item to start logging outfits.</p>
      ) : (
        <ul className="grid grid-cols-[repeat(auto-fill,minmax(170px,1fr))] gap-x-4.5 gap-y-7">
          {sorted.map(({ item, lastWorn }) => (
            <li key={item.id}>
              <button type="button" className="group grid w-full content-start rounded-xs text-left" aria-label={`Edit ${item.name}`} onClick={() => setEditing(item)}>
                <ItemImage item={item} />
                <strong className="mt-2 font-semibold underline-offset-3 group-hover:underline">
                  {item.name}
                  {item.status !== 'active' && <span className={cn(hint, 'font-normal')}> ({item.status})</span>}
                </strong>
                <span>{item.purchase_price === null ? 'No price' : formatMoney(Number(item.purchase_price))}</span>
                <span className={hint}>{lastWorn === null ? 'Never worn' : `Last worn ${formatDay(lastWorn)}`}</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {adding && <ItemFormDialog onClose={() => setAdding(false)} />}
      {editing && <ItemFormDialog key={editing.id} item={editing} onClose={() => setEditing(null)} />}
    </>
  )
}

import { useState } from 'react'
import { ItemImage } from '../../../components/ItemImage'
import { ErrorNotice, PageLoader } from '../../../components/Status'
import { formatMoney, humanize } from '../../../lib/format'
import { useClothingItems } from '../../../lib/queries'
import type { ClothingItem } from '../../../lib/types'
import { ItemFormDialog } from './ItemFormDialog'

export function WardrobePage() {
  const { data: items, error } = useClothingItems()
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<ClothingItem | null>(null)

  if (error) return <ErrorNotice error={error} />
  if (!items) return <PageLoader label="Loading your wardrobe" />

  return (
    <>
      <div className="month-bar">
        <h1>Wardrobe</h1>
        <button type="button" className="button" onClick={() => setAdding(true)}>Add item</button>
      </div>

      {items.length === 0 ? (
        <p>Your wardrobe is empty. Add your first item to start logging outfits.</p>
      ) : (
        <ul className="wardrobe-grid">
          {items.map((item) => (
            <li key={item.id}>
              <button type="button" className="wardrobe-item" aria-label={`Edit ${item.name}`} onClick={() => setEditing(item)}>
                <ItemImage item={item} />
                <strong>{item.name}</strong>
                <span className="hint">
                  {humanize(item.clothing_type)}
                  {item.purchase_price !== null && `, ${formatMoney(Number(item.purchase_price))}`}
                  {item.status !== 'active' && ` (${item.status})`}
                </span>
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

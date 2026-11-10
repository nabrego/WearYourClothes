import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Dialog } from '../../../components/Dialog'
import { ItemImage } from '../../../components/ItemImage'
import { ErrorNotice } from '../../../components/Status'
import { humanize, toIsoDate } from '../../../lib/format'
import type { CalendarEntry, ClothingItem, Outfit } from '../../../lib/types'
import { useCreateDayOutfit, useRemoveDayOutfit, useUpdateOutfit } from '../hooks/useOutfitMutations'

const CATEGORY_ORDER = ['outerwear', 'top', 'dresses', 'bottom', 'footwear', 'accessory']
const byCategory = (a: ClothingItem, b: ClothingItem) =>
  CATEGORY_ORDER.indexOf(a.category) - CATEGORY_ORDER.indexOf(b.category)

function ItemPicker({ items, selected, onToggle }: {
  items: ClothingItem[]
  selected: Set<number>
  onToggle: (id: number) => void
}) {
  return (
    <>
      {CATEGORY_ORDER.map((category) => {
        const group = items.filter((item) => item.category === category)
        if (group.length === 0) return null
        return (
          <fieldset key={category} className="picker-group">
            <legend>{humanize(category)}</legend>
            <div className="picker-grid">
              {group.map((item) => (
                <label key={item.id} className={selected.has(item.id) ? 'pick pick-on' : 'pick'}>
                  <input type="checkbox" checked={selected.has(item.id)} onChange={() => onToggle(item.id)} />
                  <ItemImage item={item} />
                  <span>{item.name}</span>
                </label>
              ))}
            </div>
          </fieldset>
        )
      })}
    </>
  )
}

interface OutfitDialogProps {
  date: Date
  day?: { entry: CalendarEntry; outfit: Outfit }
  wardrobe: ClothingItem[]
  onClose: () => void
}

export function OutfitDialog({ date, day, wardrobe, onClose }: OutfitDialogProps) {
  const [editing, setEditing] = useState(!day)
  const [selected, setSelected] = useState(() => new Set(day?.outfit.clothing_items.map((item) => item.id)))
  const create = useCreateDayOutfit()
  const update = useUpdateOutfit()
  const remove = useRemoveDayOutfit()

  const title = date.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })
  const pickable = wardrobe.filter((item) => item.status === 'active' || selected.has(item.id))
  const otherDays = day ? day.outfit.calendar_entries.length - 1 : 0
  const busy = create.isPending || update.isPending || remove.isPending
  const error = create.error ?? update.error ?? remove.error

  const toggle = (id: number) => {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelected(next)
  }

  const save = () => {
    const itemIds = [...selected]
    if (day) {
      update.mutate({ outfitId: day.outfit.id, itemIds }, { onSuccess: () => setEditing(false) })
    } else {
      create.mutate({ date: toIsoDate(date), itemIds }, { onSuccess: onClose })
    }
  }

  if (editing && pickable.length === 0) {
    return (
      <Dialog title={title} onClose={onClose}>
        <p>Add clothes to your <Link to="/wardrobe">wardrobe</Link> before building an outfit.</p>
      </Dialog>
    )
  }

  return (
    <Dialog title={title} onClose={onClose}>
      {editing ? (
        <>
          <p className="hint">
            Choose shoes, plus a dress or a top and bottom.
            {otherDays > 0 && ` Your changes also apply to ${otherDays} other logged ${otherDays === 1 ? 'day' : 'days'}.`}
          </p>
          <ItemPicker items={pickable} selected={selected} onToggle={toggle} />
          {error && <ErrorNotice error={error} />}
          <div className="actions">
            <button type="button" className="button" disabled={busy || selected.size === 0} onClick={save}>
              {busy ? 'Saving' : 'Save outfit'}
            </button>
            {day && <button type="button" className="button-secondary" onClick={() => setEditing(false)}>Cancel</button>}
          </div>
        </>
      ) : day && (
        <>
          <ul className="breakdown">
            {[...day.outfit.clothing_items].sort(byCategory).map((item) => (
              <li key={item.id}>
                <ItemImage item={item} />
                <div>
                  <strong>{item.name}</strong>
                  <p className="hint">{humanize(item.clothing_type)}</p>
                </div>
              </li>
            ))}
          </ul>
          {error && <ErrorNotice error={error} />}
          <div className="actions">
            <button type="button" className="button" onClick={() => setEditing(true)}>Edit outfit</button>
            <button
              type="button"
              className="button-secondary"
              disabled={busy}
              onClick={() => remove.mutate({ entry: day.entry, outfit: day.outfit }, { onSuccess: onClose })}
            >
              Remove from this day
            </button>
          </div>
        </>
      )}
    </Dialog>
  )
}

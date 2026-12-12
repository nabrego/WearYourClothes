import { useMemo, useState } from 'react'
import type { CSSProperties } from 'react'
import { ErrorScreen } from '../../../components/ErrorScreen'
import { useAuth } from '../../auth/hooks/useAuth'
import { PageLoader } from '../../../components/Status'
import { ItemImage } from '../../../components/ItemImage'
import { fromIsoDate, toIsoDate } from '../../../lib/format'
import { useCalendarEntries, useClothingItems, useOutfits } from '../../../lib/queries'
import type { CalendarEntry, ClothingItem, Outfit } from '../../../lib/types'
import { byCategory } from '../categories'
import { OutfitDialog } from './OutfitDialog'
import { buttonSecondary, controls, pageBar } from '../../../components/ui'
import { cn } from '../../../lib/cn'

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

const columnsFor = (count: number) => (count <= 1 ? 1 : count <= 4 ? 2 : 3)

function daysInMonth(month: Date): Date[] {
  const count = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate()
  return Array.from({ length: count }, (_, i) => new Date(month.getFullYear(), month.getMonth(), i + 1))
}

interface DayOutfit {
  entry: CalendarEntry
  outfit: Outfit
}

function DayCell({ date, day, isToday, onOpen }: {
  date: Date
  day?: DayOutfit
  isToday: boolean
  onOpen: () => void
}) {
  const fullDate = date.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })

  return (
    <button
      type="button"
      className={cn(
        'flex min-h-28 flex-col items-stretch gap-1.5 rounded-xs border bg-black p-1.5 text-left text-light max-sm:min-h-18 max-sm:p-0.75',
        isToday ? 'border-light' : 'border-dark hover:border-mid',
      )}
      aria-label={`${fullDate}: ${day ? 'view outfit' : 'add outfit'}`}
      onClick={onOpen}
    >
      <span className={cn(isToday && 'font-bold')}>{date.getDate()}</span>
      {day && (
        <span
          className="grid grid-cols-[repeat(var(--columns),minmax(0,1fr))] gap-0.75 max-sm:grid-cols-[repeat(min(var(--columns),2),minmax(0,1fr))] max-sm:gap-0.5"
          style={{ '--columns': columnsFor(day.outfit.clothing_items.length) } as CSSProperties}
        >
          {[...day.outfit.clothing_items].sort(byCategory).map((item) => (
            <ItemImage key={item.id} item={item} className="rounded-xs text-[0px]" />
          ))}
        </span>
      )}
    </button>
  )
}

function Calendar({ entries, outfits, items }: {
  entries: CalendarEntry[]
  outfits: Outfit[]
  items: ClothingItem[]
}) {
  const today = toIsoDate(new Date())
  const [month, setMonth] = useState(() => {
    const now = new Date()
    return new Date(now.getFullYear(), now.getMonth(), 1)
  })
  const [selected, setSelected] = useState<string | null>(null)
  const { requireAuth } = useAuth()

  const byDate = useMemo(() => {
    const outfitsById = new Map(outfits.map((outfit) => [outfit.id, outfit]))
    const days = new Map<string, DayOutfit>()
    for (const entry of entries) {
      const outfit = outfitsById.get(entry.outfit_id)
      if (outfit) days.set(entry.calendar_date, { entry, outfit })
    }
    return days
  }, [entries, outfits])

  const shiftMonth = (by: number) => setMonth(new Date(month.getFullYear(), month.getMonth() + by, 1))
  const selectedDay = selected ? byDate.get(selected) : undefined

  return (
    <>
      <div className={pageBar}>
        <h1>{month.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</h1>
        <div className={controls}>
          <button type="button" className={buttonSecondary} onClick={() => shiftMonth(-1)}>Previous</button>
          <button type="button" className={buttonSecondary} onClick={() => shiftMonth(1)}>Next</button>
        </div>
      </div>

      <div className="grid grid-cols-7 gap-1">
        {WEEKDAYS.map((name) => <div key={name} className="pb-1 text-mid max-sm:text-base">{name}</div>)}
        {Array.from({ length: month.getDay() }, (_, i) => <div key={`blank-${i}`} />)}
        {daysInMonth(month).map((date) => {
          const iso = toIsoDate(date)
          return (
            <DayCell
              key={iso}
              date={date}
              day={byDate.get(iso)}
              isToday={iso === today}
              onOpen={() => requireAuth(() => setSelected(iso))}
            />
          )
        })}
      </div>

      {selected && (
        <OutfitDialog
          key={selected}
          date={fromIsoDate(selected)}
          day={selectedDay}
          wardrobe={items}
          onClose={() => setSelected(null)}
        />
      )}
    </>
  )
}

export function CalendarPage() {
  const entries = useCalendarEntries()
  const outfits = useOutfits()
  const items = useClothingItems()

  const error = entries.error ?? outfits.error ?? items.error
  if (error) return <ErrorScreen error={error} />
  if (!entries.data || !outfits.data || !items.data) return <PageLoader label="Loading your calendar" />
  return <Calendar entries={entries.data} outfits={outfits.data} items={items.data} />
}

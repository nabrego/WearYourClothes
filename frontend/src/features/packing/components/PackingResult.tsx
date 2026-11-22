import { Link } from 'react-router-dom'
import { ItemImage } from '../../../components/ItemImage'
import { formatDay, humanize } from '../../../lib/format'
import { useClothingItems } from '../../../lib/queries'
import type { ClothingItem } from '../../../lib/types'
import type { Essential, PackedItem, PackingResponse, Placement, Trip, TripEvent } from '../hooks/usePacking'
import { WeatherSummary } from './WeatherSummary'
import { breakdown, breakdownImage, breakdownRow, hint, plainList, stack } from '../../../components/ui'
import { cn } from '../../../lib/cn'

const SUMMARY: Record<PackingResponse['status'], string> = {
  complete: 'Your packing list is ready.',
  partial: 'Here is the best list your wardrobe supports. Some needs could not be met.',
  needs_input: 'This trip is missing details needed for a packing list.',
  failed: 'A packing list could not be generated. Try again.',
}

const WORN = 'Wear while traveling'

function placementLabel(placement: Placement, trip: Trip): string {
  if (placement.kind === 'worn') return WORN
  if (placement.kind === 'unassigned') return 'Not assigned to a bag'
  const bag = trip.bags.find(({ id }) => id === placement.bag_id)
  return bag ? humanize(bag.bag_type) : 'Bag'
}

/** Groups entries by where they go, with the travel outfit first. */
function byPlacement<T extends { placement: Placement }>(entries: T[], trip: Trip): [string, T[]][] {
  const groups = new Map<string, T[]>()
  for (const entry of entries) {
    const label = placementLabel(entry.placement, trip)
    groups.set(label, [...(groups.get(label) ?? []), entry])
  }
  return [...groups].sort(([a], [b]) => Number(b === WORN) - Number(a === WORN))
}

/** Lists saved before this change end with ": covers 0 of 1; …"; keep only the need. */
function withoutCoverage(explanation: string): string {
  return explanation.replace(/: covers \d+ of \d+;.*$/, '')
}

const forEvent = (event: TripEvent) => (ids: string[]) =>
  ids.some((id) => id.startsWith(`event_${event.id}_`))

function EventOutfits({
  events,
  items,
  essentials,
  wardrobe,
}: {
  events: TripEvent[]
  items: PackedItem[]
  essentials: Essential[]
  wardrobe: ClothingItem[]
}) {
  const outfits = events
    .map((event) => {
      const matches = forEvent(event)
      return {
        event,
        items: items.filter(({ requirement_ids }) => matches(requirement_ids)),
        extras: essentials.filter(({ requirement_ids }) => matches(requirement_ids ?? [])),
      }
    })
    .filter(({ items, extras }) => items.length > 0 || extras.length > 0)
  if (outfits.length === 0) return null

  return (
    <div>
      <h2>For your events</h2>
      <ul className="grid gap-5">
        {outfits.map(({ event, items, extras }) => (
          <li key={event.id}>
            <p className="mt-0 mb-2">
              <strong>{event.name}</strong>
              <span className={hint}>
                {' '}
                {humanize(event.activity_type.toLowerCase())}
                {event.event_date ? ` · ${formatDay(event.event_date)}` : ''}
              </span>
            </p>
            {items.length > 0 && (
              <ul className="flex flex-wrap gap-3">
                {items.map(({ item_id }) => {
                  const item = wardrobe.find(({ id }) => id === item_id)
                  return (
                    <li key={item_id} className="grid w-24 gap-1">
                      {item && <ItemImage item={item} />}
                      <span className={cn(hint, 'text-[0.85rem] leading-[1.3]')}>{item?.name ?? `Item ${item_id}`}</span>
                    </li>
                  )
                })}
              </ul>
            )}
            {extras.length > 0 && (
              <p className={hint}>Also bring: {extras.map(({ name }) => name).join(', ')}.</p>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

export function PackingResult({ response, trip }: { response: PackingResponse; trip: Trip }) {
  const { data: wardrobe = [] } = useClothingItems()
  const { result, missing_inputs: missing } = response

  const items = result?.items ?? []
  const essentials = result?.essentials ?? []

  return (
    <section className={stack}>
      <div>
        <p>{SUMMARY[response.status]}</p>
        {missing.length > 0 && (
          <ul className={plainList}>{missing.map((input) => <li key={input}>{humanize(input)}</li>)}</ul>
        )}
      </div>

      {result && (
        <WeatherSummary days={result.weather ?? []} missing={result.weather_missing_dates ?? []} />
      )}

      {result && result.unmet_requirements.length > 0 && (
        <div>
          <h2>Missing from your wardrobe</h2>
          <ul className="grid max-w-[68ch] gap-3.5">
            {result.unmet_requirements.map(({ requirement_id, explanation, suggestion }) => (
              <li key={requirement_id} className="grid gap-0.5 border-l-2 border-mid pl-3">
                <span>{withoutCoverage(explanation)}</span>
                {suggestion && <span className="text-[0.9rem] text-mid">{suggestion}</span>}
              </li>
            ))}
          </ul>
          <p className={cn(hint, 'mt-4')}>
            Already own something that fits? <Link to="/wardrobe">Add it to your wardrobe</Link> and generate the
            list again.
          </p>
        </div>
      )}

      <EventOutfits events={trip.events ?? []} items={items} essentials={essentials} wardrobe={wardrobe} />

      {byPlacement(items, trip).map(([label, group]) => (
        <div key={label}>
          <h2>{label}</h2>
          <ul className={breakdown}>
            {group.map(({ item_id, explanation }) => {
              const item = wardrobe.find(({ id }) => id === item_id)
              return (
                <li key={item_id} className={breakdownRow}>
                  {item && <ItemImage item={item} className={breakdownImage} />}
                  <div>
                    <strong>{item?.name ?? `Item ${item_id}`}</strong>
                    <p className={hint}>{explanation}</p>
                  </div>
                </li>
              )
            })}
          </ul>
        </div>
      ))}

      {essentials.length > 0 && (
        <div>
          <h2>Essentials to bring</h2>
          <ul className={plainList}>
            {essentials.map(({ name, quantity, explanation }) => (
              <li key={name}><strong>{quantity} × {name}.</strong> {explanation}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

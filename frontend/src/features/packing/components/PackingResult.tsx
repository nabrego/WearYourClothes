import { ItemImage } from '../../../components/ItemImage'
import { humanize } from '../../../lib/format'
import { useClothingItems } from '../../../lib/queries'
import type { PackingResponse, Placement, Trip } from '../hooks/usePacking'

const SUMMARY: Record<PackingResponse['status'], string> = {
  complete: 'Your packing list is ready.',
  partial: 'Here is the best list your wardrobe supports. Some needs could not be met.',
  needs_input: 'This trip is missing details needed for a packing list.',
  failed: 'A packing list could not be generated. Try again.',
}

function placementLabel(placement: Placement, trip: Trip): string {
  if (placement.kind === 'worn') return 'Wear while traveling'
  if (placement.kind === 'unassigned') return 'Not assigned to a bag'
  const bag = trip.bags.find(({ id }) => id === placement.bag_id)
  return bag ? humanize(bag.bag_type) : 'Bag'
}

export function PackingResult({ response, trip }: { response: PackingResponse; trip: Trip }) {
  const { data: wardrobe = [] } = useClothingItems()
  const { result, missing_inputs: missing, warnings } = response

  const groups = new Map<string, NonNullable<typeof result>['items']>()
  for (const item of result?.items ?? []) {
    const label = placementLabel(item.placement, trip)
    groups.set(label, [...(groups.get(label) ?? []), item])
  }

  return (
    <section className="stack">
      <p>{SUMMARY[response.status]}</p>

      {missing.length > 0 && (
        <ul className="plain-list">{missing.map((input) => <li key={input}>{humanize(input)}</li>)}</ul>
      )}

      {[...groups].map(([label, items]) => (
        <div key={label}>
          <h2>{label}</h2>
          <ul className="breakdown">
            {items.map(({ item_id, explanation }) => {
              const item = wardrobe.find(({ id }) => id === item_id)
              return (
                <li key={item_id}>
                  {item && <ItemImage item={item} />}
                  <div>
                    <strong>{item?.name ?? `Item ${item_id}`}</strong>
                    <p className="hint">{explanation}</p>
                  </div>
                </li>
              )
            })}
          </ul>
        </div>
      ))}

      {result && result.essentials.length > 0 && (
        <div>
          <h2>Essentials to bring</h2>
          <ul className="plain-list">
            {result.essentials.map(({ name, quantity, explanation }) => (
              <li key={name}><strong>{quantity} × {name}.</strong> {explanation}</li>
            ))}
          </ul>
        </div>
      )}

      {result && result.unmet_requirements.length > 0 && (
        <div>
          <h2>Missing from your wardrobe</h2>
          <ul className="plain-list">
            {result.unmet_requirements.map(({ requirement_id, explanation }) => (
              <li key={requirement_id}>{explanation}</li>
            ))}
          </ul>
        </div>
      )}

      {warnings.length > 0 && (
        <div>
          <h2>Worth checking</h2>
          <ul className="plain-list">{warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
        </div>
      )}

      {result && result.assumptions.length > 0 && (
        <div>
          <h2>Assumptions</h2>
          <ul className="plain-list">{result.assumptions.map((note) => <li key={note}>{note}</li>)}</ul>
        </div>
      )}
    </section>
  )
}

import { SORT_LABELS } from '../lib/stats'
import type { ItemSort } from '../lib/stats'

export function SortSelect({ options, value, onChange }: {
  options: ItemSort[]
  value: ItemSort
  onChange: (sort: ItemSort) => void
}) {
  return (
    <select aria-label="Sort by" className="w-auto" value={value} onChange={(event) => onChange(event.target.value as ItemSort)}>
      {options.map((option) => <option key={option} value={option}>{SORT_LABELS[option]}</option>)}
    </select>
  )
}

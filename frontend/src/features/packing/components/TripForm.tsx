import { useState } from 'react'
import type { FormEvent } from 'react'
import { ErrorNotice } from '../../../components/Status'
import { humanize } from '../../../lib/format'
import { ACTIVITY_TYPES, BAG_TYPES, DRESS_CODES, EVENT_SETTINGS } from '../constants'
import { useDestinationSearch } from '../hooks/usePacking'
import type { Destination } from '../hooks/usePacking'
import { actions, button, buttonQuiet, buttonSecondary, check, checkInput, errorBox, field, fieldRow, form } from '../../../components/ui'

const placeName = (place: Destination) =>
  [place.name, place.admin1, place.country].filter(Boolean).join(', ')

function CitySearch({ value, onChange }: {
  value: Destination | null
  onChange: (place: Destination | null) => void
}) {
  const [text, setText] = useState('')
  const { search, results: { data: matches, error } } = useDestinationSearch()

  if (value) {
    return (
      <div className={field}>
        Destination
        <div className="flex justify-between gap-4">
          <span>{placeName(value)}</span>
          <button type="button" className={buttonQuiet} onClick={() => onChange(null)}>Change</button>
        </div>
      </div>
    )
  }

  return (
    <div className={field}>
      <label className={field}>
        Destination
        <input
          value={text}
          required
          autoComplete="off"
          placeholder="Search for a city"
          onChange={(event) => {
            setText(event.target.value)
            search(event.target.value)
          }}
        />
      </label>
      {error && <ErrorNotice error={error} />}
      {matches && matches.length > 0 && (
        <ul className="border-l border-dark pl-3">
          {matches.map((place) => (
            <li key={place.id}>
              <button type="button" className={buttonQuiet} onClick={() => onChange(place)}>
                {placeName(place)}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function Options({ values }: { values: string[] }) {
  return values.map((value) => <option key={value} value={value}>{humanize(value)}</option>)
}

function EventFields({ index, minDate, maxDate, onRemove }: {
  index: number
  minDate: string
  maxDate: string
  onRemove: () => void
}) {
  return (
    <fieldset className="grid gap-3 border-t border-dark py-3.5">
      <legend>Event details</legend>
      <div className={fieldRow}>
        <label className={field}>
          Name
          <input name={`event-name-${index}`} required maxLength={100} />
        </label>
        <label className={field}>
          Date (optional)
          <input name={`event-date-${index}`} type="date" min={minDate} max={maxDate} />
        </label>
      </div>
      <div className={fieldRow}>
        <label className={field}>
          Activity
          <select name={`event-activity-${index}`} defaultValue="general"><Options values={ACTIVITY_TYPES} /></select>
        </label>
        <label className={field}>
          Setting
          <select name={`event-setting-${index}`} defaultValue="unknown"><Options values={EVENT_SETTINGS} /></select>
        </label>
        <label className={field}>
          Dress code
          <select name={`event-dress-${index}`} defaultValue="">
            <option value="">Not set</option>
            <Options values={DRESS_CODES} />
          </select>
        </label>
      </div>
      <button type="button" className={buttonQuiet} onClick={onRemove}>Remove event</button>
    </fieldset>
  )
}

export function TripForm({ busy, error, onSubmit }: {
  busy: boolean
  error: unknown
  onSubmit: (trip: Record<string, unknown>) => void
}) {
  const [destination, setDestination] = useState<Destination | null>(null)
  const [bags, setBags] = useState<string[]>([])
  const [laundry, setLaundry] = useState(false)
  const [eventIds, setEventIds] = useState<number[]>([])
  const [nextEventId, setNextEventId] = useState(0)
  const [arrival, setArrival] = useState('')
  const [departure, setDeparture] = useState('')
  const [problem, setProblem] = useState<string | null>(null)

  const toggleBag = (bag: string) =>
    setBags(bags.includes(bag) ? bags.filter((value) => value !== bag) : [...bags, bag])

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!destination) return setProblem('Choose a destination from the search results.')
    if (bags.length === 0) return setProblem('Choose at least one bag.')
    setProblem(null)

    const form = new FormData(event.currentTarget)
    const text = (name: string) => (form.get(name) as string) || null
    onSubmit({
      name: form.get('name'),
      destination_name: placeName(destination).slice(0, 255),
      latitude: destination.latitude.toFixed(6),
      longitude: destination.longitude.toFixed(6),
      timezone: destination.timezone,
      arrival_date: arrival,
      departure_date: departure,
      laundry_available: laundry,
      laundry_interval_days: laundry && text('laundry_interval') ? Number(text('laundry_interval')) : null,
      notes: text('notes'),
      bags: bags.map((bag_type) => ({ bag_type })),
      events: eventIds.map((id) => ({
        name: form.get(`event-name-${id}`),
        event_date: text(`event-date-${id}`),
        activity_type: form.get(`event-activity-${id}`),
        setting: form.get(`event-setting-${id}`),
        dress_code: text(`event-dress-${id}`),
      })),
    })
  }

  return (
    <form className={form} onSubmit={submit}>
      <label className={field}>
        Trip name
        <input name="name" required maxLength={100} />
      </label>
      <CitySearch value={destination} onChange={setDestination} />
      <div className={fieldRow}>
        <label className={field}>
          Arrival
          <input type="date" required value={arrival} onChange={(event) => setArrival(event.target.value)} />
        </label>
        <label className={field}>
          Departure
          <input type="date" required min={arrival} value={departure} onChange={(event) => setDeparture(event.target.value)} />
        </label>
      </div>

      <fieldset className="flex flex-wrap gap-x-5 gap-y-2">
        <legend className="float-left w-full">Bags</legend>
        {BAG_TYPES.map((bag) => (
          <label key={bag} className={check}>
            <input type="checkbox" className={checkInput} checked={bags.includes(bag)} onChange={() => toggleBag(bag)} />
            {humanize(bag)}
          </label>
        ))}
      </fieldset>

      <label className={check}>
        <input type="checkbox" className={checkInput} checked={laundry} onChange={(event) => setLaundry(event.target.checked)} />
        Laundry available
      </label>
      {laundry && (
        <label className={field}>
          Days between washes (optional)
          <input name="laundry_interval" type="number" min="1" step="1" />
        </label>
      )}

      <div>
        <h2 className="mb-2">Events</h2>
        {eventIds.map((id) => (
          <EventFields
            key={id}
            index={id}
            minDate={arrival}
            maxDate={departure}
            onRemove={() => setEventIds(eventIds.filter((value) => value !== id))}
          />
        ))}
        <button
          type="button"
          className={buttonSecondary}
          onClick={() => {
            setEventIds([...eventIds, nextEventId])
            setNextEventId(nextEventId + 1)
          }}
        >
          Add an event
        </button>
      </div>

      <label className={field}>
        Notes (optional)
        <textarea name="notes" rows={3} maxLength={2000} />
      </label>

      {problem && <p className={errorBox} role="alert">{problem}</p>}
      {Boolean(error) && <ErrorNotice error={error} />}
      <div className={actions}>
        <button type="submit" className={button} disabled={busy}>Get packing list</button>
      </div>
    </form>
  )
}

import { formatDay, fromIsoDate } from '../../../lib/format'
import type { DailyWeather } from '../hooks/usePacking'
import { hint } from '../../../components/ui'

// Match the requirement builder: this chance or amount of rain counts as rain.
const RAIN_PERCENT = 40
const RAIN_MM = 1
const SHOWER_PERCENT = 20

const NOTICE = 'mb-3 border-l-2 border-mid pl-3'

const weekday = new Intl.DateTimeFormat(undefined, { weekday: 'short' })
const shortDay = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' })

function usesFahrenheit(): boolean {
  try {
    return new Intl.Locale(navigator.language).maximize().region === 'US'
  } catch {
    return false
  }
}

function temperature(celsius: number | null, fahrenheit: boolean): string {
  if (celsius === null) return '–'
  return `${Math.round(fahrenheit ? (celsius * 9) / 5 + 32 : celsius)}°`
}

type Condition = 'rain' | 'showers' | 'dry'

function condition(day: DailyWeather): Condition {
  const chance = day.precipitation_probability_percent ?? 0
  if (chance >= RAIN_PERCENT || (day.precipitation_mm ?? 0) >= RAIN_MM) return 'rain'
  return chance >= SHOWER_PERCENT ? 'showers' : 'dry'
}

const CONDITION_LABEL: Record<Condition, string> = {
  rain: 'Rain likely',
  showers: 'Chance of rain',
  dry: 'Mostly dry',
}

function ConditionIcon({ kind }: { kind: Condition }) {
  const cloud = <path d="M7 17h10a4 4 0 0 0 .6-7.96A6 6 0 0 0 6.2 10.1 3.5 3.5 0 0 0 7 17Z" />
  return (
    <svg className="size-7 fill-none stroke-current stroke-[1.5]" strokeLinecap="round" strokeLinejoin="round" viewBox="0 0 24 24" aria-hidden="true">
      {kind === 'dry' && (
        <>
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8" />
        </>
      )}
      {kind === 'showers' && cloud}
      {kind === 'rain' && (
        <>
          {cloud}
          <path d="M9 19.5l-1 2M13 19.5l-1 2M17 19.5l-1 2" />
        </>
      )}
    </svg>
  )
}

/** The weather the list was planned for, with a note when it isn't a live forecast. */
export function WeatherSummary({ days, missing }: { days: DailyWeather[]; missing: string[] }) {
  if (days.length === 0 && missing.length === 0) return null
  const fahrenheit = usesFahrenheit()
  const typical = days.filter((day) => day.source_kind === 'seasonal_estimate').length

  return (
    <div>
      <h2>Weather</h2>
      {typical > 0 && (
        <p className={NOTICE}>
          {typical === days.length ? 'Based on' : `${typical} of ${days.length} days are based on`} typical
          weather for these dates, not a forecast. Check again closer to your trip.
        </p>
      )}
      {missing.length > 0 && (
        <p className={NOTICE}>No weather data for {missing.map(formatDay).join(', ')}.</p>
      )}
      {days.length > 0 && (
        <ul className="grid grid-cols-[repeat(auto-fill,minmax(118px,1fr))] gap-3">
          {days.map((day) => {
            const kind = condition(day)
            const date = fromIsoDate(day.date)
            const chance = day.precipitation_probability_percent
            return (
              <li key={day.date} className="grid gap-1 border-t border-dark pt-2.5">
                <span>
                  <strong>{weekday.format(date)}</strong> <span className={hint}>{shortDay.format(date)}</span>
                </span>
                <ConditionIcon kind={kind} />
                <span className="text-[1.3rem] tabular-nums">
                  {temperature(day.temperature_max_c, fahrenheit)}
                  <span className={hint}> / {temperature(day.temperature_min_c, fahrenheit)}</span>
                </span>
                <span className={hint}>
                  {CONDITION_LABEL[kind]}
                  {chance !== null && chance > 0 ? ` · ${Math.round(chance)}%` : ''}
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}

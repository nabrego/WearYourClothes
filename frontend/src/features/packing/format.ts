import { fromIsoDate } from '../../lib/format'

export function dateRange(arrival: string, departure: string): string {
  const format = (value: string) =>
    fromIsoDate(value).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
  return `${format(arrival)} to ${format(departure)}`
}

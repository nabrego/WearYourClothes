/** Turns an API value like `short_sleeve_t_shirt` into `Short sleeve t shirt`. */
export function humanize(value: string): string {
  const words = value.replaceAll('_', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

const currency = new Intl.NumberFormat(undefined, { style: 'currency', currency: 'USD' })

export function formatMoney(amount: number): string {
  return currency.format(amount)
}

/** A local calendar date as `YYYY-MM-DD`, the format the API uses. */
export function toIsoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

export function fromIsoDate(value: string): Date {
  const [year, month, day] = value.split('-').map(Number)
  return new Date(year, month - 1, day)
}

const dayFormat = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', year: 'numeric' })

/** A `YYYY-MM-DD` date like `Nov 3, 2026`. */
export function formatDay(value: string): string {
  return dayFormat.format(fromIsoDate(value))
}

// Class lists shared across features, so each pattern is styled in one place.

const buttonBase = 'inline-block rounded-sm border px-4.75 py-2.25 no-underline'
export const button = `${buttonBase} border-light bg-light text-black`
export const buttonSecondary = `${buttonBase} border-mid bg-transparent text-light`
export const buttonQuiet = 'py-1 text-left text-mid underline underline-offset-3'

export const hint = 'm-0 text-mid'
export const errorBox = 'border border-light px-3.75 py-2.5'

export const form = 'grid gap-4.5'
export const field = 'grid min-w-0 flex-1 gap-1.25'
export const fieldRow = 'flex flex-wrap gap-3.5 *:basis-37.5'
export const check = 'flex cursor-pointer items-center gap-2'
export const checkInput = 'size-4.25 accent-light'
export const actions = 'mt-6 flex flex-wrap gap-3'

/** A page title with its controls on the right. */
export const pageBar = 'mb-5 flex flex-wrap items-center justify-between gap-3'
export const controls = 'flex gap-2'
export const stack = 'grid gap-10'
export const plainList = 'grid max-w-[68ch] gap-1.5'

/** Items in a column, each a photo beside its name and details. */
export const breakdown = 'grid gap-3'
export const breakdownRow = 'flex items-center gap-3.5'
export const breakdownImage = 'w-18 flex-none'

/** A numeric table cell. */
export const num = 'pr-0 text-right tabular-nums'

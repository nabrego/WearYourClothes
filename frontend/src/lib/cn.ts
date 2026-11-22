import { extendTailwindMerge } from 'tailwind-merge'

/** Joins class names, letting later utilities override earlier ones (`cn(base, 'mt-4')`). */
export const cn = extendTailwindMerge({
  extend: {
    theme: {
      color: ['black', 'light', 'mid', 'dark'],
      radius: ['xs', 'sm', 'md'],
    },
  },
})

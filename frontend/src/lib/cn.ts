import { extendTailwindMerge } from 'tailwind-merge'

export const cn = extendTailwindMerge({
  extend: {
    theme: {
      color: ['black', 'light', 'mid', 'dark'],
      radius: ['xs', 'sm', 'md'],
    },
  },
})

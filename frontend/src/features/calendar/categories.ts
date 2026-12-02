import type { ClothingItem } from '../../lib/types'

export const CATEGORY_ORDER = ['outerwear', 'top', 'dresses', 'bottom', 'footwear', 'accessory']

export const byCategory = (a: ClothingItem, b: ClothingItem) =>
  CATEGORY_ORDER.indexOf(a.category) - CATEGORY_ORDER.indexOf(b.category)

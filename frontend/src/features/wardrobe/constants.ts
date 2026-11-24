// Mirrors backend/src/clothing_items/constants.py.

export const TYPES_BY_CATEGORY: Record<string, string[]> = {
  top: ['short_sleeve_t_shirt', 'long_sleeve_t_shirt', 'button_up_shirt', 'polo_shirt', 'tank_top', 'sweater', 'cardigan', 'blouse'],
  bottom: ['jeans', 'trousers', 'cargo_pants', 'shorts', 'sweatpants', 'skirt'],
  outerwear: ['jacket', 'puffer_jacket', 'rain_jacket', 'coat', 'blazer', 'hoodie', 'vest'],
  dresses: ['dress', 'cocktail_dress', 'sundress', 'sweater_dress'],
  footwear: ['sandals', 'sneakers', 'heels', 'casual_boots', 'hiking_boots', 'winter_boots', 'rain_boots', 'loafers', 'oxford_shoes', 'hiking_shoes'],
  accessory: ['belt', 'hat', 'baseball_cap', 'sunhat', 'beanie', 'scarf', 'gloves', 'tie', 'bow_tie', 'sunglasses', 'glasses', 'watch', 'bracelet', 'necklace', 'earrings', 'ring'],
}

export function categoryOf(clothingType: string): string | undefined {
  return Object.keys(TYPES_BY_CATEGORY).find((category) => TYPES_BY_CATEGORY[category].includes(clothingType))
}

export const STATUSES = ['active', 'sold', 'donated', 'discarded']
export const WARMTH_LEVELS = ['light', 'medium', 'heavy']
export const FORMALITIES = ['casual', 'athletic', 'business', 'formal']

export const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
export const MAX_IMAGE_BYTES = 10 * 1024 * 1024

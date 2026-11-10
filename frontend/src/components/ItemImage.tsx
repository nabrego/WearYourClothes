import { useImageUrl } from '../lib/queries'
import type { ClothingItem } from '../lib/types'

/** A clothing photo. Falls back to the item's name, so a missing photo never looks broken. */
export function ItemImage({ item }: { item: Pick<ClothingItem, 'image_id' | 'name'> }) {
  const { data: url } = useImageUrl(item.image_id)

  if (!url) return <span className="item-image item-image-empty">{item.name}</span>
  return <img className="item-image" src={url} alt={item.name} loading="lazy" />
}

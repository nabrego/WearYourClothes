import { useEffect, useState } from 'react'
import { useImageUrl } from '../lib/queries'
import type { ClothingItem } from '../lib/types'

// Start loading a little before a photo scrolls into view, so it's ready when it arrives.
const PRELOAD_MARGIN = '300px'

/** True once the element has come within PRELOAD_MARGIN of the viewport. Stays true. */
function useNearViewport(element: Element | null) {
  const [near, setNear] = useState(false)

  useEffect(() => {
    if (near || !element) return
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) setNear(true)
      },
      { rootMargin: PRELOAD_MARGIN },
    )
    observer.observe(element)
    return () => observer.disconnect()
  }, [element, near])

  return near
}

/** A clothing photo. Falls back to the item's name, so a missing photo never looks broken. */
export function ItemImage({ item }: { item: Pick<ClothingItem, 'image_id' | 'name'> }) {
  const [element, setElement] = useState<HTMLElement | null>(null)
  const near = useNearViewport(element)
  const { data: url } = useImageUrl(item.image_id, { enabled: near })

  if (!url) {
    return (
      <span ref={setElement} className="item-image item-image-empty">
        {item.name}
      </span>
    )
  }
  return <img className="item-image" src={url} alt={item.name} />
}

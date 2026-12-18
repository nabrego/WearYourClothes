import { useCallback, useState } from 'react'
import { useImageUrl } from '../lib/queries'
import type { ClothingItem } from '../lib/types'
import { cn } from '../lib/cn'

const PRELOAD_MARGIN = '300px'

const IMAGE = 'block aspect-square w-full bg-black object-contain'

function useNearViewport() {
  const [near, setNear] = useState(false)

  const observe = useCallback((element: Element | null) => {
    if (!element) return
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return
        setNear(true)
        observer.disconnect()
      },
      { rootMargin: PRELOAD_MARGIN },
    )
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  return [near, observe] as const
}

export function ItemImage({ item, className }: { item: Pick<ClothingItem, 'image_id' | 'name'>; className?: string }) {
  const [near, observe] = useNearViewport()
  const { data: url } = useImageUrl(item.image_id, { enabled: near })

  if (!url) {
    return (
      <span
        ref={observe}
        className={cn(IMAGE, 'flex items-center justify-center overflow-hidden border border-dark p-1.5 text-center text-[0.875rem] text-mid', className)}
      >
        {item.name}
      </span>
    )
  }
  return <img className={cn(IMAGE, className)} src={url} alt={item.name} />
}

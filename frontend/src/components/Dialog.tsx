import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { buttonQuiet } from './ui'

interface DialogProps {
  title: string
  onClose: () => void
  children: ReactNode
}

export function Dialog({ title, onClose, children }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  return (
    <dialog ref={ref} className="m-auto max-h-[calc(100vh-48px)] w-[min(680px,calc(100vw-32px))] rounded-md border border-mid bg-black p-6 text-light backdrop:bg-black/70" aria-label={title} onClose={onClose}>
      <div className="mb-3.5 flex items-baseline justify-between gap-4">
        <h2 className="mb-0">{title}</h2>
        <button type="button" className={buttonQuiet} onClick={onClose}>Close</button>
      </div>
      {children}
    </dialog>
  )
}

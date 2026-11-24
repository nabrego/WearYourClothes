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
  const pressedBackdrop = useRef(false)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  return (
    <dialog
      ref={ref}
      className="m-auto w-[min(680px,calc(100vw-32px))] overflow-hidden rounded-md border border-mid bg-black p-0 text-light backdrop:bg-black/70"
      aria-label={title}
      onClose={onClose}

      onPointerDown={(event) => {
        pressedBackdrop.current = event.target === event.currentTarget
      }}
      onClick={(event) => {
        if (pressedBackdrop.current && event.target === event.currentTarget) onClose()
        pressedBackdrop.current = false
      }}
    >
      <div className="max-h-[calc(100vh-48px)] overflow-y-auto p-6">
        <div className="mb-3.5 flex items-baseline justify-between gap-4">
          <h2 className="mb-0">{title}</h2>
          <button type="button" className={buttonQuiet} onClick={onClose}>Close</button>
        </div>
        {children}
      </div>
    </dialog>
  )
}

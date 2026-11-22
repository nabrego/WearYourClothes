import { AsciiClothingLoader } from './AsciiClothingLoader'
import { errorMessage } from '../lib/api'
import { errorBox } from './ui'

export function PageLoader({ label = 'Loading' }: { label?: string }) {
  return (
    <div className="flex justify-center py-14">
      <AsciiClothingLoader size={200} label={label} />
    </div>
  )
}

export function ErrorNotice({ error }: { error: unknown }) {
  return <p className={errorBox} role="alert">{errorMessage(error)}</p>
}

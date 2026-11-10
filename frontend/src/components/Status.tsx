import { AsciiClothingLoader } from './AsciiClothingLoader'
import { errorMessage } from '../lib/api'

export function PageLoader({ label = 'Loading' }: { label?: string }) {
  return (
    <div className="page-loader">
      <AsciiClothingLoader size={200} label={label} />
    </div>
  )
}

export function ErrorNotice({ error }: { error: unknown }) {
  return <p className="error" role="alert">{errorMessage(error)}</p>
}

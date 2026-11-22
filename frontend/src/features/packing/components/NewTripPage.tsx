import { useNavigate } from 'react-router-dom'
import { useCreateTrip, useRunPacking } from '../hooks/usePacking'
import { TripForm } from './TripForm'

export function NewTripPage() {
  const navigate = useNavigate()
  const createTrip = useCreateTrip()
  const runPacking = useRunPacking()

  const start = (body: Record<string, unknown>) =>
    createTrip.mutate(body, {
      onSuccess: (trip) => {
        runPacking.mutate(trip.id)
        navigate(`/packing/${trip.id}`, { replace: true })
      },
    })

  return (
    <div className="max-w-[620px]">
      <h1 className="mb-6">Plan a trip</h1>
      <TripForm busy={createTrip.isPending} error={createTrip.error} onSubmit={start} />
    </div>
  )
}

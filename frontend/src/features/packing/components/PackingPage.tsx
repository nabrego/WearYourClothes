import { useState } from 'react'
import { ErrorNotice, PageLoader } from '../../../components/Status'
import { useCreateTrip, useRunPacking } from '../hooks/usePacking'
import type { Trip } from '../hooks/usePacking'
import { PackingResult } from './PackingResult'
import { TripForm } from './TripForm'

export function PackingPage() {
  const createTrip = useCreateTrip()
  const runPacking = useRunPacking()
  const [trip, setTrip] = useState<Trip | null>(null)

  const start = (body: Record<string, unknown>) =>
    createTrip.mutate(body, {
      onSuccess: (saved) => {
        setTrip(saved)
        runPacking.mutate(saved.id)
      },
    })

  const reset = () => {
    setTrip(null)
    createTrip.reset()
    runPacking.reset()
  }

  if (createTrip.isPending || runPacking.isPending) {
    return (
      <>
        <h1>Packing</h1>
        <p>Checking the forecast and your wardrobe. This can take a minute.</p>
        <PageLoader label="Building your packing list" />
      </>
    )
  }

  if (trip) {
    return (
      <>
        <h1>Packing list</h1>
        {runPacking.error && <ErrorNotice error={runPacking.error} />}
        {runPacking.data && <PackingResult response={runPacking.data} trip={trip} />}
        <div className="actions">
          <button type="button" className="button" onClick={() => runPacking.mutate(trip.id)}>Generate again</button>
          <button type="button" className="button-secondary" onClick={reset}>Plan another trip</button>
        </div>
      </>
    )
  }

  return (
    <div className="narrow">
      <h1>Plan a trip</h1>
      <TripForm busy={false} error={createTrip.error} onSubmit={start} />
    </div>
  )
}

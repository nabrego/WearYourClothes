import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ErrorNotice, PageLoader } from '../../../components/Status'
import { humanize } from '../../../lib/format'
import { useDeleteTrip, useLatestPacking, usePackingRun, useRunPacking, useTrip } from '../hooks/usePacking'
import { dateRange } from '../format'
import { PackingResult } from './PackingResult'
import { actions, button, buttonQuiet, buttonSecondary, hint, stack } from '../../../components/ui'
import { cn } from '../../../lib/cn'
import { ErrorScreen } from '../../../components/ErrorScreen'
import { useSignedIn } from '../../auth/hooks/useCurrentUser'

const ALL_TRIPS = { to: '/packing', label: 'All trips' }

export function TripPage() {
  const tripId = Number(useParams().tripId)
  const trip = useTrip(tripId)
  const packing = useLatestPacking(tripId)
  const runPacking = useRunPacking()
  const run = usePackingRun(tripId)
  const deleteTrip = useDeleteTrip()
  const navigate = useNavigate()
  const [confirmingDelete, setConfirmingDelete] = useState(false)
  const signedIn = useSignedIn()

  if (!signedIn) return <ErrorScreen kind="sign_in_required" />
  if (!Number.isInteger(tripId)) return <ErrorScreen kind="not_found" back={ALL_TRIPS} />
  if (deleteTrip.isPending || deleteTrip.isSuccess) return <PageLoader label="Deleting your trip" />

  const error = trip.error ?? packing.error
  if (error) return <ErrorScreen error={error} back={ALL_TRIPS} />
  if (!trip.data || packing.data === undefined) return <PageLoader label="Loading your trip" />

  const generatedOn = packing.data?.created_at
    ? new Date(packing.data.created_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
    : null

  return (
    <div className={stack}>
      <div>
        <Link to="/packing" className="mb-3 inline-block text-mid">All trips</Link>
        <h1>{trip.data.name}</h1>
        <p>
          {trip.data.destination_name}, {dateRange(trip.data.arrival_date, trip.data.departure_date)}.
          {' '}Bags: {trip.data.bags.map(({ bag_type }) => humanize(bag_type).toLowerCase()).join(', ') || 'none'}.
        </p>
      </div>

      {run.isRunning ? (
        <div>
          <p>Checking the forecast and your wardrobe. This can take a minute, and you can leave this page.</p>
          <PageLoader label="Building your packing list" />
        </div>
      ) : (
        <>
          {run.error && <ErrorNotice error={run.error} />}
          {packing.data ? (
            <div>
              {generatedOn && <p className={hint}>Generated {generatedOn}.</p>}
              <PackingResult response={packing.data} trip={trip.data} />
            </div>
          ) : (
            <p>No packing list for this trip yet.</p>
          )}
          <div className={actions}>
            <button type="button" className={button} onClick={() => runPacking.mutate(tripId)}>
              {packing.data ? 'Generate again' : 'Get packing list'}
            </button>
          </div>
        </>
      )}

      {!run.isRunning && (
        <section className="border-t border-dark pt-5">
          {confirmingDelete ? (
            <>
              <p>Delete this trip and its packing lists? This can't be undone.</p>
              {deleteTrip.error && <ErrorNotice error={deleteTrip.error} />}
              <div className={cn(actions, 'mt-3')}>
                <button
                  type="button"
                  className={button}
                  onClick={() => deleteTrip.mutate(tripId, { onSuccess: () => navigate('/packing', { replace: true }) })}
                >
                  Delete trip
                </button>
                <button type="button" className={buttonSecondary} onClick={() => setConfirmingDelete(false)}>
                  Cancel
                </button>
              </div>
            </>
          ) : (
            <button type="button" className={buttonQuiet} onClick={() => setConfirmingDelete(true)}>
              Delete trip
            </button>
          )}
        </section>
      )}
    </div>
  )
}

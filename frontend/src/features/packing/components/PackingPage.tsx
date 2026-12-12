import { Link } from 'react-router-dom'
import { ErrorScreen } from '../../../components/ErrorScreen'
import { useAuth } from '../../auth/hooks/useAuth'
import { PageLoader } from '../../../components/Status'
import { dateRange } from '../format'
import { useTrips } from '../hooks/usePacking'
import { button, hint, pageBar } from '../../../components/ui'

export function PackingPage() {
  const { data: trips, error } = useTrips()
  const { user, openSignIn } = useAuth()

  if (error) return <ErrorScreen error={error} />
  if (!trips) return <PageLoader label="Loading your trips" />

  return (
    <>
      <div className={pageBar}>
        <h1>Packing</h1>
        <Link
          className={button}
          to="/packing/new"
          onClick={(event) => {
            if (user) return
            event.preventDefault()
            openSignIn()
          }}
        >
          Plan a trip
        </Link>
      </div>

      {trips.length === 0 ? (
        <p>No trips yet. Plan one to get a packing list built from your wardrobe.</p>
      ) : (
        <ul className="grid max-w-[720px]">
          {trips.map((trip) => (
            <li key={trip.id}>
              <Link to={`/packing/${trip.id}`} className="group grid gap-0.5 border-b border-dark py-3.5 no-underline">
                <strong className="font-medium underline-offset-3 group-hover:underline">{trip.name}</strong>
                <span className={hint}>
                  {trip.destination_name}, {dateRange(trip.arrival_date, trip.departure_date)}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

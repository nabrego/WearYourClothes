import { Link } from 'react-router-dom'
import { ErrorNotice, PageLoader } from '../../../components/Status'
import { dateRange } from '../format'
import { useTrips } from '../hooks/usePacking'

export function PackingPage() {
  const { data: trips, error } = useTrips()

  if (error) return <ErrorNotice error={error} />
  if (!trips) return <PageLoader label="Loading your trips" />

  return (
    <>
      <div className="month-bar">
        <h1>Packing</h1>
        <Link className="button" to="/packing/new">Plan a trip</Link>
      </div>

      {trips.length === 0 ? (
        <p>No trips yet. Plan one to get a packing list built from your wardrobe.</p>
      ) : (
        <ul className="trip-list">
          {trips.map((trip) => (
            <li key={trip.id}>
              <Link to={`/packing/${trip.id}`}>
                <strong>{trip.name}</strong>
                <span className="hint">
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

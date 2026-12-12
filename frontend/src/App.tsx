import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
import { ErrorScreen } from './components/ErrorScreen'
import { AuthProvider } from './features/auth/components/AuthProvider'
import { CalendarPage } from './features/calendar/components/CalendarPage'
import { DashboardPage } from './features/dashboard/components/DashboardPage'
import { IntroPage } from './features/intro/components/IntroPage'
import { NewTripPage } from './features/packing/components/NewTripPage'
import { PackingPage } from './features/packing/components/PackingPage'
import { TripPage } from './features/packing/components/TripPage'
import { WardrobePage } from './features/wardrobe/components/WardrobePage'

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<AppShell />}>
            <Route index element={<IntroPage />} />
            <Route path="calendar" element={<CalendarPage />} />
            <Route path="wardrobe" element={<WardrobePage />} />
            <Route path="packing" element={<PackingPage />} />
            <Route path="packing/new" element={<NewTripPage />} />
            <Route path="packing/:tripId" element={<TripPage />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="*" element={<ErrorScreen kind="not_found" />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}

export default App

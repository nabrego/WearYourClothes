import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
import { AuthGate } from './features/auth/components/AuthGate'
import { CalendarPage } from './features/calendar/components/CalendarPage'
import { DashboardPage } from './features/dashboard/components/DashboardPage'
import { PackingPage } from './features/packing/components/PackingPage'
import { WardrobePage } from './features/wardrobe/components/WardrobePage'

function App() {
  return (
    <AuthGate>
      <BrowserRouter>
        <Routes>
          <Route element={<AppShell />}>
            <Route index element={<CalendarPage />} />
            <Route path="wardrobe" element={<WardrobePage />} />
            <Route path="packing" element={<PackingPage />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthGate>
  )
}

export default App

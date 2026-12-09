import { lazy } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Shell } from './components/Shell'
import { AppProvider } from './hooks/app'

const Desk = lazy(() => import('./pages/Desk'))
const Debate = lazy(() => import('./pages/Debate'))
const Evidence = lazy(() => import('./pages/Evidence'))
const Integrity = lazy(() => import('./pages/Integrity'))
const Portfolio = lazy(() => import('./pages/Portfolio'))
const Judge = lazy(() => import('./pages/JudgeConsole'))
const Calibration = lazy(() => import('./pages/Calibration'))

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
            <Route element={<Shell />}>
              <Route index element={<Desk />} />
              <Route path="debate" element={<Debate />} />
              <Route path="evidence" element={<Evidence />} />
              <Route path="integrity" element={<Integrity />} />
              <Route path="portfolio" element={<Portfolio />} />
              <Route path="judge" element={<Judge />} />
              <Route path="calibration" element={<Calibration />} />
              <Route path="*" element={<Desk />} />
            </Route>
        </Routes>
      </BrowserRouter>
    </AppProvider>
  )
}

import { ErrorBoundary } from './ErrorBoundary'
import { OfflineBanner } from './OfflineBanner'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { DemoPanel } from './controls/DemoPanel'
import { ControlsBar } from './controls/ControlsBar'
import { Logo } from './Logo'
import { useTheme } from '../lib/useTheme'

const link = ({ isActive }: { isActive: boolean }) =>
  `rounded-lg px-3 py-1.5 text-sm font-medium transition ${isActive ? 'bg-sunken text-ink' : 'text-muted hover:bg-sunken hover:text-ink'}`

export function Layout() {
  const { pathname } = useLocation()
  const isStore = pathname.startsWith('/s/')
  useTheme()
  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      {!isStore && (
        <header className="relative z-20 border-b border-line bg-white text-ink">
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-4 py-3 sm:px-6">
            <NavLink to="/" aria-label="Transaction Moment home">
              <Logo />
            </NavLink>
            <nav aria-label="Primary" className="flex flex-wrap items-center gap-1">
              <NavLink to="/" end className={link}>
                Stores
              </NavLink>
              <NavLink to="/journey" className={link}>
                Journey
              </NavLink>
              <NavLink to="/studio" className={link}>
                Studio
              </NavLink>
              <NavLink to="/partner" className={link}>
                Partners
              </NavLink>
              <NavLink to="/experiments" className={link}>
                Experiments
              </NavLink>
              <NavLink to="/insights" className={link}>
                Insights
              </NavLink>
            </nav>
          </div>
          <ControlsBar />
        </header>
      )}
      <OfflineBanner />
      <main id="main" className="flex-1">
        <ErrorBoundary label="page" key={pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>
      {isStore && <DemoPanel />}
    </div>
  )
}

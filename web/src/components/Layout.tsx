import { ErrorBoundary } from './ErrorBoundary'
import { OfflineBanner } from './OfflineBanner'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { DemoPanel } from './controls/DemoPanel'
import { ControlsBar } from './controls/ControlsBar'
import { Logo } from './Logo'
import { useTheme } from '../lib/useTheme'

const link = ({ isActive }: { isActive: boolean }) =>
  `rounded-lg px-3 py-1.5 text-sm font-medium transition ${isActive ? 'bg-white/15 text-white' : 'text-white/75 hover:bg-white/10 hover:text-white'}`

export function Layout() {
  const { pathname } = useLocation()
  const isStore = pathname.startsWith('/s/')
  const [theme, toggleTheme] = useTheme()
  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      {!isStore && (
        <header className="relative z-20 bg-night text-white shadow-lg">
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
              <button
                type="button"
                onClick={toggleTheme}
                aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
                className="ml-1 rounded-lg p-2 text-white/80 hover:bg-white/10 hover:text-white"
              >
                {theme === 'dark' ? (
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <circle cx="12" cy="12" r="4" stroke="currentColor" strokeWidth="2" />
                    <path
                      d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                    />
                  </svg>
                ) : (
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <path
                      d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinejoin="round"
                    />
                  </svg>
                )}
              </button>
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

import { ErrorBoundary } from './ErrorBoundary'
import { OfflineBanner } from './OfflineBanner'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { DemoPanel } from './controls/DemoPanel'
import { ControlsBar } from './controls/ControlsBar'
import { Logo } from './Logo'
import { Chrome, navLinkCls } from './Chrome'
import { useTheme } from '../lib/useTheme'

const NAV: [string, string][] = [
  ['/', 'Stores'],
  ['/journey', 'Journey'],
  ['/studio', 'Studio'],
  ['/partner', 'Partners'],
  ['/experiments', 'Experiments'],
  ['/insights', 'Insights'],
]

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
        <Chrome
          brand={
            <NavLink to="/" aria-label="Transaction Moment home">
              <Logo />
            </NavLink>
          }
          nav={
            <nav aria-label="Primary" className="hidden items-center gap-1 lg:flex">
              {NAV.map(([to, label]) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === '/'}
                  className={({ isActive }) => navLinkCls(isActive)}
                >
                  {label}
                </NavLink>
              ))}
            </nav>
          }
          strip={
            <div className="border-t border-line bg-bg">
              <nav
                aria-label="Primary mobile"
                className="flex gap-1 overflow-x-auto px-4 pt-2 sm:px-6 lg:hidden"
              >
                {NAV.map(([to, label]) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={to === '/'}
                    className={({ isActive }) => navLinkCls(isActive)}
                  >
                    {label}
                  </NavLink>
                ))}
              </nav>
              <div className="mx-auto max-w-6xl">
                <ControlsBar />
              </div>
            </div>
          }
        />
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

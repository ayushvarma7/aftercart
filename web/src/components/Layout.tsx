import { NavLink, Outlet } from 'react-router-dom'
import { ControlsBar } from './controls/ControlsBar'
import { Logo } from './Logo'

const link = ({ isActive }: { isActive: boolean }) =>
  `rounded-md px-3 py-1.5 text-sm ${isActive ? 'bg-white/15 text-white' : 'text-white/70 hover:text-white'}`

export function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="relative z-20 bg-night text-white shadow-lg">
        <div className="flex items-center justify-between px-4 py-3 sm:px-6">
          <NavLink to="/" aria-label="Transaction Moment home">
            <Logo />
          </NavLink>
          <nav aria-label="Primary" className="flex gap-1">
            <NavLink to="/" end className={link}>
              Stores
            </NavLink>
            <NavLink to="/journey" className={link}>
              Journey
            </NavLink>
            <NavLink to="/insights" className={link}>
              Insights
            </NavLink>
          </nav>
        </div>
        <ControlsBar />
      </header>
      <main id="main" className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t border-slate-300/60 bg-paper px-4 py-6 text-xs leading-relaxed text-slate-600 sm:px-6">
        <p className="mx-auto max-w-5xl">
          <strong className="text-slate-800">Independent learning project.</strong> Inspired by the
          publicly described “Transaction Moment” model of e-commerce offers (popularized by
          companies such as Rokt). It is a simplified simulation, not affiliated with or endorsed by
          any company, and uses no proprietary data, code or branding. All retailers, advertisers
          and offers are fictional. <strong className="text-slate-800">Privacy:</strong> shopper IDs
          are synthetic, payment fields are fake and nothing is charged; use “Reset my data” in the
          bar above to erase a shopper.
        </p>
      </footer>
    </div>
  )
}

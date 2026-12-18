import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { money, num, pct } from '../lib/format'
import { storeStyle } from '../lib/theme'

export function Home() {
  const stores = useQuery({ queryKey: ['stores'], queryFn: api.stores })
  const live = useQuery({
    queryKey: ['summary', 'home'],
    queryFn: () => api.summary(86400),
    refetchInterval: 5000,
  })
  const s = live.data
  return (
    <div>
      <section className="bg-[radial-gradient(900px_400px_at_85%_-10%,#ffe1e1,transparent),radial-gradient(700px_380px_at_0%_0%,#ececef,transparent)] bg-white px-4 pb-16 pt-12 text-ink sm:px-6">
        <div className="mx-auto max-w-5xl">
          <p className="mb-3 inline-block rounded-full border border-brand/30 bg-white/70 px-3 py-1 text-xs font-semibold uppercase tracking-widest text-brand">
            Post-purchase offers
          </p>
          <h1 className="max-w-3xl text-4xl font-bold leading-tight tracking-tight sm:text-6xl">
            Every checkout is a <span className="text-brand">moment</span>.
          </h1>
          <p className="mt-5 max-w-2xl text-lg text-muted">
            The instant someone clicks Pay, intent and trust peak. This site shows how a platform
            picks <em>one</em> extra offer for that moment in milliseconds, and how it learns from
            every accept, ignore and “not relevant”. Shop, check out, and watch the offer change
            with the order, the hour, the device and who you are.
          </p>
          <div className="mt-8 grid gap-3 sm:grid-cols-3">
            {[
              [
                'Retailer',
                'Earns a revenue share, so it wants a relevant offer, not spam at the worst possible moment.',
              ],
              [
                'Advertiser',
                'Pays per accepted offer, and reaches someone who is actively buying right now.',
              ],
              [
                'Shopper',
                'Sees one useful thing instead of generic ads. Saying “not relevant” teaches the system.',
              ],
            ].map(([t, d]) => (
              <div key={t} className="rounded-2xl border border-line bg-white p-4 shadow-sm">
                <div className="text-sm font-semibold text-brand">{t}</div>
                <p className="mt-1 text-sm text-muted">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section aria-label="Live strip" className="-mt-7 px-4 sm:px-6">
        <div className="mx-auto grid max-w-5xl grid-cols-2 gap-px overflow-hidden rounded-2xl bg-line shadow-lg sm:grid-cols-4">
          {[
            ['Decisions (24h)', num(s?.n_decisions ?? 0)],
            ['Accept rate', s?.accept_rate != null ? pct(s.accept_rate) : '–'],
            ['Revenue / checkout', s?.rpt != null ? money(s.rpt) : '–'],
            ['p95 decision latency', s?.p95_ms != null ? `${s.p95_ms.toFixed(1)} ms` : '–'],
          ].map(([k, v]) => (
            <div key={k} className="bg-surface p-4">
              <div className="text-xs uppercase tracking-wide text-muted">{k}</div>
              <div className="mt-1 text-2xl font-semibold tnum">{v}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="px-4 py-12 sm:px-6">
        <div className="mx-auto max-w-5xl">
          <h2 className="mb-1 text-2xl font-semibold">Pick a store</h2>
          <p className="mb-6 text-muted">
            Five retailers, each with its own look and its own offer exclusions.
          </p>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {(stores.data ?? []).map((st) => (
              <Link
                key={st.id}
                to={`/s/${st.id}`}
                data-testid={`store-${st.id}`}
                style={storeStyle(st)}
                className="group relative block overflow-hidden rounded-2xl border border-line p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-lg"
              >
                <div
                  aria-hidden="true"
                  className="absolute -right-8 -top-8 h-32 w-32 rounded-full opacity-80"
                  style={{ background: 'linear-gradient(135deg, var(--accent), var(--accent2))' }}
                />
                <div className="relative">
                  <div className="text-xs uppercase tracking-widest opacity-80">{st.vertical}</div>
                  <div className="mt-8 text-2xl font-bold">{st.name}</div>
                  <div className="mt-1 text-sm opacity-90">{st.tagline}</div>
                  <div className="mt-4 text-sm font-semibold underline">Shop now →</div>
                </div>
              </Link>
            ))}
          </div>
          <ol className="mt-10 grid gap-3 text-sm text-muted sm:grid-cols-3">
            {[
              'Choose a shopper (new or returning) and a device in the bar above. Try time travel to change the hour.',
              'Add products, check out with the pre-filled details, and press Pay.',
              'Look at the offer card. Expand “Why this offer?”, respond, then watch the model learn.',
            ].map((t, i) => (
              <li key={i} className="flex gap-3 rounded-xl bg-surface p-4 shadow-sm">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-white">
                  {i + 1}
                </span>
                {t}
              </li>
            ))}
          </ol>
        </div>
      </section>
    </div>
  )
}

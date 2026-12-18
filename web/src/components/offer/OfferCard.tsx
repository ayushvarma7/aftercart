import type { DecideResponse, Outcome } from '../../api/types'
import { money, pct } from '../../lib/format'

const OUTCOME_COPY: Record<Outcome, string> = {
  accept: 'You accepted this offer.',
  ignore: 'You declined. The system noted a mild “no”.',
  dismiss: 'Marked not relevant. The system noted a strong “no”.',
  abandon: 'You left checkout. The system counts this against the placement.',
}

export function OfferCard({
  res,
  outcome,
  busy,
  onRespond,
}: {
  res: DecideResponse
  outcome?: Outcome
  busy?: boolean
  onRespond: (o: Outcome) => void
}) {
  const offer = res.offer
  if (!offer) {
    return (
      <div
        data-testid="no-offer"
        className="rounded-2xl border-2 border-dashed p-6 text-center"
        style={{ borderColor: 'color-mix(in srgb, var(--ink) 25%, transparent)' }}
      >
        <div className="text-lg font-semibold">No offer this time</div>
        <p className="mt-1 text-sm opacity-90">
          Nothing cleared the relevance floor ({pct(res.explanation.relevance_floor, 1)} P(accept)),
          so the best decision was to show nothing. Open “Why this offer?” to see every candidate.
        </p>
      </div>
    )
  }
  const done = outcome !== undefined
  return (
    <article
      data-testid="offer-card"
      data-creative={offer.creative}
      data-layout={offer.layout}
      aria-label={`Offer: ${offer.title}`}
      className="rise overflow-hidden rounded-2xl shadow-lg ring-1 ring-black/10"
      style={{ background: 'var(--surface)' }}
    >
      <div className="flex items-center justify-between px-5 pt-4 text-xs uppercase tracking-wide opacity-90">
        <span>Sponsored · {offer.advertiser}</span>
        {offer.premium && (
          <span className="rounded bg-amber-200 px-1.5 py-0.5 font-bold text-amber-900">
            Premium
          </span>
        )}
      </div>
      {offer.creative !== 'plain' && (
        <p
          data-testid="creative-tag"
          className="mx-5 mt-2 inline-block rounded bg-black/10 px-2 py-0.5 text-xs font-semibold"
        >
          {offer.creative === 'urgency' ? 'Today only' : 'Popular with shoppers like you'}
        </p>
      )}
      <div className={`flex gap-4 ${offer.layout === 'compact' ? 'p-3' : 'p-5'}`}>
        <div
          aria-hidden="true"
          className={`flex shrink-0 items-center justify-center rounded-2xl font-black text-white ${
            offer.layout === 'compact' ? 'h-10 w-10 text-lg' : 'h-14 w-14 text-2xl'
          }`}
          style={{
            background:
              'linear-gradient(rgba(0,0,0,.3), rgba(0,0,0,.3)), linear-gradient(135deg, var(--accent), var(--accent2))',
          }}
        >
          {offer.icon}
        </div>
        <div>
          <h3
            className={`font-bold leading-snug ${offer.layout === 'compact' ? 'text-base' : 'text-xl'}`}
          >
            {offer.title}
          </h3>
          {offer.layout !== 'banner' && <p className="mt-1 opacity-90">{offer.body}</p>}
          <p className="mt-2 text-xs opacity-90 tnum">
            Advertiser pays {money(offer.payout)} per accept · retailer keeps{' '}
            {pct(offer.retailer_share, 0)}
          </p>
        </div>
      </div>
      {done ? (
        <p
          role="status"
          className="border-t border-current/10 px-5 py-3 text-sm font-medium"
          style={{ background: 'color-mix(in srgb, var(--accent) 12%, transparent)' }}
        >
          {OUTCOME_COPY[outcome]}
        </p>
      ) : (
        <div className="flex flex-wrap items-center gap-3 border-t border-current/10 px-5 py-4">
          <button
            type="button"
            data-testid="accept"
            disabled={busy}
            onClick={() => onRespond('accept')}
            className="rounded-xl px-5 py-2.5 font-bold shadow disabled:opacity-60"
            style={{
              background:
                'linear-gradient(rgba(0,0,0,.3), rgba(0,0,0,.3)), linear-gradient(var(--accent), var(--accent))',
              color: '#fff',
            }}
          >
            {offer.creative === 'urgency' ? `${offer.cta} now` : offer.cta}
          </button>
          <button
            type="button"
            data-testid="decline"
            disabled={busy}
            onClick={() => onRespond('ignore')}
            className="rounded-xl border border-current/25 px-5 py-2.5 font-medium hover:bg-black/5 disabled:opacity-60"
          >
            No thanks
          </button>
          <button
            type="button"
            data-testid="dismiss"
            disabled={busy}
            onClick={() => onRespond('dismiss')}
            className="px-2 py-2 text-sm underline opacity-90 hover:opacity-100 disabled:opacity-40"
          >
            Not relevant
          </button>
        </div>
      )}
    </article>
  )
}

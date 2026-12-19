import type { CartItem } from '../api/types'
import { money } from '../lib/format'
import type { Totals } from './totals'

export function Row({
  label,
  value,
  strong,
  testId,
}: {
  label: string
  value: string
  strong?: boolean
  testId?: string
}) {
  return (
    <div
      className={`flex justify-between ${strong ? 'text-lg font-bold' : 'text-sm'}`}
      data-testid={testId}
    >
      <dt>{label}</dt>
      <dd className="tnum">{value}</dd>
    </div>
  )
}

/** Sticky order summary: every number updates live as the cart, code, delivery or perk change. */
export function Summary({
  items,
  totals,
  showItems = true,
  note,
  shippingLabel = 'Shipping',
}: {
  items: CartItem[]
  totals: Totals
  showItems?: boolean
  note?: React.ReactNode
  shippingLabel?: string
}) {
  return (
    <aside
      className="h-fit rounded-2xl p-5 shadow-sm ring-1 ring-black/10 lg:sticky lg:top-20"
      style={{ background: 'var(--surface)' }}
      aria-label="Order summary"
    >
      <h2 className="section-title mb-3">Order summary</h2>
      {showItems && (
        <ul className="mb-3 divide-y divide-current/10">
          {items.map((i) => (
            <li key={i.product_id} className="flex justify-between gap-3 py-2 text-sm">
              <span>
                {i.qty} × {i.name}
              </span>
              <span className="tnum">{money(i.price * i.qty)}</span>
            </li>
          ))}
        </ul>
      )}
      <dl className="space-y-1.5 border-t border-current/10 pt-3">
        <Row label="Subtotal" value={money(totals.subtotal)} testId="sum-subtotal" />
        {totals.promoDiscount > 0 && (
          <Row
            label={`Promo ${totals.promo?.code ?? ''}`}
            value={`−${money(totals.promoDiscount)}`}
            testId="sum-promo"
          />
        )}
        {totals.perkDiscount > 0 && (
          <Row
            label="Pay Perk discount"
            value={`−${money(totals.perkDiscount)}`}
            testId="perk-discount"
          />
        )}
        <Row
          label={shippingLabel}
          value={totals.shipping === 0 ? 'Free' : money(totals.shipping)}
          testId="sum-shipping"
        />
        <Row label="Estimated tax" value={money(totals.tax)} testId="sum-tax" />
      </dl>
      <dl className="mt-3 border-t border-current/10 pt-3">
        <Row label="Total" value={money(totals.total)} strong testId="sum-total" />
      </dl>
      {note && <div className="mt-3 text-xs opacity-90">{note}</div>}
    </aside>
  )
}

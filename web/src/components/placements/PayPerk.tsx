import { useQuery } from '@tanstack/react-query'
import { api } from '../../api/client'
import type { CartItem, DecideResponse } from '../../api/types'
import { buildDecideRequest, getSessionId } from '../../lib/order'
import { money } from '../../lib/format'
import { Switch } from '../ui'
import { useSession } from '../../stores/session'

export function usePayPerk(storeId: string, items: CartItem[], enabled: boolean) {
  const { state, hour, weekday, travel } = useSession()
  const sid = getSessionId(storeId)
  return useQuery<DecideResponse>({
    queryKey: ['payperk', sid, storeId, state.shopperId],
    enabled: enabled && items.length > 0,
    staleTime: Infinity,
    gcTime: Infinity,
    retry: false,
    queryFn: () =>
      api.decideSafe(
        buildDecideRequest({
          shopperId: state.shopperId,
          storeId,
          items: items.filter((i) => !i.product_id.startsWith('perk:')),
          device: state.device,
          hour,
          weekday,
          travel,
          policy: state.policy,
          consent: state.consent,
          placement: 'payment',
          sessionId: sid,
        }),
      ),
  })
}

/** Pay Perk: a discount-bearing offer above the Pay button. Taking it lowers this order's total. */
export function PayPerk({
  res,
  taken,
  onToggle,
}: {
  res: DecideResponse
  taken: boolean
  onToggle: (v: boolean) => void
}) {
  const offer = res.offer
  if (!offer) return null
  return (
    <section
      aria-label="Pay Perk"
      data-testid="pay-perk"
      className="rounded-xl border p-4"
      style={{
        borderColor: 'color-mix(in srgb, var(--accent) 45%, transparent)',
        background: 'color-mix(in srgb, var(--accent) 7%, transparent)',
      }}
    >
      <p className="text-[11px] font-semibold uppercase tracking-wider opacity-80">
        Pay Perk · {offer.advertiser}
      </p>
      <div className="mt-1 flex items-center justify-between gap-4">
        <div>
          <p className="font-bold">{offer.title}</p>
          <p className="text-sm opacity-90">{offer.body}</p>
          <p className="mt-1 text-xs opacity-80 tnum">
            Advertiser pays {money(offer.payout)} if you take it; {money(offer.discount)} of that
            funds your discount.
          </p>
        </div>
        <Switch id="perk-switch" checked={taken} onCheckedChange={onToggle} label={offer.cta} />
      </div>
    </section>
  )
}

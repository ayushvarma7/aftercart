import { useEffect, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { api } from '../../api/client'
import type { CartItem } from '../../api/types'
import { buildDecideRequest, getSessionId } from '../../lib/order'
import { money } from '../../lib/format'
import { useSession } from '../../stores/session'

/** Cart Boost: one relevant add-on in the cart, decided once per checkout session. */
export function CartBoost({
  storeId,
  items,
  open,
}: {
  storeId: string
  items: CartItem[]
  open: boolean
}) {
  const { state, dispatch, hour, weekday, travel } = useSession()
  const sid = getSessionId(storeId)
  const real = items.filter((i) => !i.product_id.startsWith('addon:'))
  const [answered, setAnswered] = useState<string | null>(null)

  const q = useQuery({
    queryKey: ['cartboost', sid, storeId, state.shopperId],
    enabled: open && real.length > 0,
    staleTime: Infinity,
    gcTime: Infinity,
    retry: false,
    queryFn: () =>
      api.decideSafe(
        buildDecideRequest({
          shopperId: state.shopperId,
          storeId,
          items: real,
          device: state.device,
          hour,
          weekday,
          travel,
          policy: state.policy,
          consent: state.consent,
          placement: 'cart',
          sessionId: sid,
        }),
      ),
  })
  const offer = q.data?.offer
  const already = offer ? items.some((i) => i.product_id === `addon:${offer.offer_id}`) : false

  const fb = useMutation({
    mutationFn: (o: 'accept' | 'ignore') => api.feedback(q.data!.decision_id, o),
  })
  useEffect(() => {
    if (already && answered === null) setAnswered('accept')
  }, [already, answered])

  if (!offer) return null
  return (
    <section
      aria-label="Cart Boost"
      data-testid="cart-boost"
      className="mx-4 mb-3 rounded-xl border border-current/15 p-3"
      style={{ background: 'color-mix(in srgb, var(--accent) 8%, transparent)' }}
    >
      <p className="text-[11px] font-semibold uppercase tracking-wider opacity-80">
        Cart Boost · {offer.advertiser}
      </p>
      <div className="mt-1 flex items-center justify-between gap-3">
        <div>
          <p className="font-semibold">{offer.title}</p>
          <p className="text-sm opacity-90">{offer.body}</p>
        </div>
        {answered === 'accept' || already ? (
          <span className="rounded-full bg-emerald-600 px-3 py-1 text-xs font-bold text-white">
            Added
          </span>
        ) : answered === 'ignore' ? (
          <span className="text-xs opacity-80">Skipped</span>
        ) : (
          <div className="flex shrink-0 flex-col gap-1">
            <button
              type="button"
              data-testid="boost-add"
              onClick={() => {
                dispatch({
                  type: 'add',
                  store: storeId,
                  item: {
                    product_id: `addon:${offer.offer_id}`,
                    name: offer.title,
                    category: offer.category,
                    price: offer.price,
                  },
                })
                setAnswered('accept')
                fb.mutate('accept')
              }}
              className="rounded-lg px-3 py-1.5 text-sm font-bold text-white"
              style={{ background: 'color-mix(in srgb, var(--accent) 70%, black)' }}
            >
              {offer.cta.startsWith('Add') ? `Add ${money(offer.price)}` : offer.cta}
            </button>
            <button
              type="button"
              data-testid="boost-skip"
              onClick={() => {
                setAnswered('ignore')
                fb.mutate('ignore')
              }}
              className="text-xs underline opacity-80"
            >
              No thanks
            </button>
          </div>
        )}
      </div>
    </section>
  )
}

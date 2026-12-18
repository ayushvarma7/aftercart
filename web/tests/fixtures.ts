import type { DecideResponse, Diff } from '../src/api/types'

export const decision: DecideResponse = {
  decision_id: 'dec_1',
  order_id: 'ord_1',
  offer: {
    offer_id: 'park_venue',
    title: 'Reserve parking near the venue',
    body: 'Skip the queue on show night.',
    cta: 'Add parking',
    advertiser: 'ParkRight (fictional)',
    icon: 'P',
    payout: 12,
    retailer_share: 0.4,
    category: 'parking',
    premium: false,
  },
  p_accept: 0.142,
  p_std: 0.031,
  expected_value: 1.7,
  propensity: 0.9,
  explore: false,
  fallback_used: false,
  policy: 'lin_ts',
  policy_version: 'lin_ts@x#4',
  latency_ms: 2.5,
  explanation: {
    relevance_floor: 0.01,
    mode: 'exploit',
    signals_used: ['current order', 'evening', 'mobile'],
    contributions: [
      { feature: 'ticketing × parking', value: 0.61 },
      { feature: 'shown 2× this week', value: -0.22 },
    ],
    candidates: [
      {
        offer_id: 'park_venue',
        title: 'Reserve parking near the venue',
        payout: 12,
        eligible: true,
        p: 0.142,
        std: 0.031,
        ev: 1.7,
        passes_floor: true,
        rank: 1,
      },
      {
        offer_id: 'ride_credit',
        title: 'Ride credit',
        payout: 10,
        eligible: true,
        p: 0.004,
        std: 0.002,
        ev: 0.04,
        passes_floor: false,
        rank: 2,
      },
      {
        offer_id: 'travel_ins_basic',
        title: 'Trip cover',
        payout: 22,
        eligible: false,
        filter_reason: 'retailer exclusion (competitor category)',
        filter_code: 'retailer_exclusion',
      },
    ],
  },
}

export const diff: Diff = {
  offer_id: 'park_venue',
  outcome: 'accept',
  shopper: { before: 0, after: 0.43, tags: { parking: 0.24 }, capped: true },
  global: { mean_before: 0.142, mean_after: 0.15, std_before: 0.031, std_after: 0.029 },
  ranking_before: [
    { offer_id: 'park_venue', ev: 1.7 },
    { offer_id: 'ride_credit', ev: 0.9 },
  ],
  next_ranking_preview: [
    { offer_id: 'ride_credit', p: 0.09, ev: 0.9 },
    { offer_id: 'stream_30', p: 0.03, ev: 0.7 },
  ],
}

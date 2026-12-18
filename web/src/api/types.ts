import type { components } from './schema'

type S = components['schemas']
export type DecideRequest = S['DecideRequest']
export type DecideResponse = S['DecideResponse']
export type CandidateOut = S['CandidateOut']
export type OfferCard = S['OfferCard']
export type ShopperOut = S['ShopperOut']
export type FeedbackResponse = S['FeedbackResponse']
export type SimJob = S['SimJob']
export type Outcome = S['FeedbackRequest']['outcome']
export type Placement = S['DecideRequest']['placement']
export type Device = S['DecideRequest']['device']

export interface Store {
  id: string
  name: string
  vertical: string
  tagline: string
  theme: Record<string, string>
}
export interface Product {
  product_id: string
  name: string
  category: string
  price: number
  retailer_id: string
}
export interface CartItem {
  product_id: string
  name: string
  category: string
  price: number
  qty: number
}
export interface Diff {
  offer_id: string
  outcome: Outcome
  shopper: { before: number; after: number; tags: Record<string, number>; capped: boolean }
  global: { mean_before: number; mean_after: number; std_before: number; std_after: number }
  ranking_before: { offer_id: string; ev: number }[]
  next_ranking_preview: { offer_id: string; p: number; ev: number }[]
}
export interface Summary {
  n_decisions: number
  accept_rate?: number
  dismiss_rate?: number
  show_nothing_rate?: number
  explore_share?: number
  rpt?: number
  retailer_revenue_pt?: number
  platform_revenue_pt?: number
  p50_ms?: number
  p95_ms?: number
  p99_ms?: number
  fallback_rate?: number
  offer_mix?: Record<string, number>
}
export interface PolicyRow {
  policy: string
  n: number
  rpt: number
  rpt_lo: number
  rpt_hi: number
  accept_rate: number
  accept_lo: number
  accept_hi: number
  lift_vs_random: number | null
}
export interface Curves {
  bucket: number
  series: Record<
    string,
    {
      x: number[]
      rpt: number[]
      accept: number[]
      explore: number[]
      regret: number[]
      cum_regret: number[]
    }
  >
}
export interface SegmentRow {
  key: string
  n: number
  accept_rate: number
  rpt: number
}
export interface SimEvent {
  kind: string
  payload: Record<string, unknown>
  created_at: number
  seq: number
}
export interface OfferStat {
  offer_id: string
  title: string
  advertiser: string
  category: string
  payout: number
  retailer_share: number
  premium: boolean
  shown: number
  accepts: number
  accept_rate: number | null
  revenue: number
  budget: number
  spent_today: number
  icon: string
}
export interface JourneyOrder {
  order_id: string
  retailer_id: string
  retailer_name: string
  vertical: string
  basket_value: number
  device: string
  local_hour: number
  weekday: number
  created_at: number
  source: string
  decision_id: string | null
  policy: string | null
  offer_id: string | null
  offer_title: string | null
  p_accept: number | null
  expected_value: number | null
  explore: number | null
  outcome: Outcome | null
  reward: number | null
}
export interface Journey {
  orders: JourneyOrder[]
  affinity: Record<string, number>
  offer_mix: Record<string, number>
}
// offline reports written by backend/scripts (reports/*.json)
export interface CiTriple extends Array<number> {
  0: number
  1: number
  2: number
}
export interface ResultsReport {
  args: Record<string, string>
  results: Record<
    string,
    {
      accept_ci: CiTriple
      rpt_ci: CiTriple
      lift_vs_random?: CiTriple
      show_nothing_rate: number
      explore_share: number
      mean_regret: number
      p95_ms: number
    }
  >
}
export interface ExperimentsReport {
  args: Record<string, string>
  learning: {
    window: number
    series: Record<string, { x: number[]; rpt: number[]; cum_regret: number[]; regret: number[] }>
  }
  layer: { worlds: Record<string, { rpt_off: number; rpt_on: number; lift_on_vs_off: CiTriple }> }
  cold: {
    policy: string
    opportunities: number[]
    policy_mean_rank: number[]
    oracle_mean_rank: number[]
    impressions_to_correct_rank: number | null
  }[]
  drift: {
    switch_at: number
    window: number
    series: Record<
      string,
      {
        x: number[]
        efficiency: number[]
        pre_drift_efficiency: number
        recovery_decisions: number | null
      }
    >
  }
}
export interface OpeReport {
  args: Record<string, string>
  toy?: unknown
  synthetic: {
    truth: Record<string, number>
    estimates: Record<string, Record<string, { mean: number; lo: number; hi: number }>>
  }
  obd?: Record<string, unknown>
}

export interface SessionFunnel {
  session_id: string
  order_id: string
  retailer_id: string
  decisions: {
    decision_id: string
    placement: Placement
    offer_id: string | null
    title: string | null
    outcome: Outcome | null
  }[]
}

export interface Campaign {
  offer_id: string
  title: string
  body: string
  cta: string
  advertiser_id: string
  advertiser: string
  category: string
  kind: 'offer' | 'addon' | 'perk'
  placements: string[]
  verticals: string[]
  bid: number
  price: number
  discount: number
  daily_budget: number
  paused: boolean
  campaign: boolean
  shown: number
  accepts: number
  accept_rate: number | null
  spend: number
  spent_today: number
  quality: number
  icon: string
}
export interface CampaignCreate {
  advertiser_id: string
  title: string
  body: string
  cta: string
  category: string
  kind: 'offer' | 'addon' | 'perk'
  bid: number
  daily_budget: number
  verticals: string[]
  price: number
  discount: number
}
export interface RetailerSettings {
  retailer_id: string
  name: string
  max_offers_per_session: number
  max_abandon_rate: number
  placements_enabled: string[]
  excluded_categories: string[]
  excluded_advertisers: string[]
  all_placements: string[]
}
export interface PlacementReport {
  placement: string
  shown: number
  accepts: number
  abandons: number
  revenue: number
  retailer_revenue: number
  enabled: boolean
  abandon_rate: number | null
  guardrail_shown: number
  suppressed: boolean
}
export interface MoneyFlow {
  total: number
  links: { source: string; target: string; value: number }[]
}

export type DriftReport =
  | { ready: false; needed: number; have: number }
  | {
      ready: true
      psi: number
      psi_level: 'ok' | 'warn' | 'alert'
      ece_level: 'ok' | 'warn' | 'alert'
      degraded_share: number
      n_reference: number
      n_current: number
      calibration: {
        ece: number
        n: number
        bins: { predicted: number; observed: number; n: number }[]
      }
      thresholds: { psi: number[]; ece: number[] }
    }

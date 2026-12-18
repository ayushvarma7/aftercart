import {
  DECIDE_TIMEOUT_MS,
  LOCAL_PREFIX,
  backoffMs,
  fallbackDecision,
  sleep,
  timeoutSignal,
} from '../lib/resilience'
import type {
  DriftReport,
  Campaign,
  CampaignCreate,
  MoneyFlow,
  PlacementReport,
  RetailerSettings,
  Curves,
  DecideRequest,
  DecideResponse,
  Device,
  FeedbackResponse,
  Journey,
  OfferStat,
  Outcome,
  PolicyRow,
  Product,
  SegmentRow,
  ShopperOut,
  SimEvent,
  SimJob,
  SessionFunnel,
  Store,
  Summary,
} from './types'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const DEFAULT_TIMEOUT_MS = 8000

/** Network failures and 502 to 504 are worth retrying; 4xx never are. */
const retryable = (e: unknown) =>
  e instanceof TypeError || (e instanceof ApiError && e.status >= 502 && e.status <= 504)

/** Reads retry with backoff (they are idempotent); writes are tried once. */
async function http<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = DEFAULT_TIMEOUT_MS,
): Promise<T> {
  const reads = !init?.method || init.method === 'GET'
  const attempts = reads ? 3 : 1
  for (let attempt = 0; ; attempt++) {
    try {
      return await httpOnce<T>(path, init, timeoutMs)
    } catch (e) {
      if (attempt + 1 >= attempts || !retryable(e)) throw e
      await sleep(backoffMs(attempt))
    }
  }
}

async function httpOnce<T>(
  path: string,
  init: RequestInit | undefined,
  timeoutMs: number,
): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    signal: timeoutSignal(timeoutMs, init?.signal),
    ...init,
  })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = (await res.json()) as { detail?: unknown }
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail)
  }
  return (await res.json()) as T
}

const post = <T>(path: string, body: unknown, timeoutMs?: number) =>
  http<T>(path, { method: 'POST', body: JSON.stringify(body) }, timeoutMs)

export const api = {
  stores: () => http<Store[]>('/v1/stores'),
  products: (id: string) => http<Product[]>(`/v1/stores/${id}/products`),
  shoppers: () => http<ShopperOut[]>('/v1/shoppers'),
  shopper: (id: string) => http<ShopperOut>(`/v1/shoppers/${id}`),
  createShopper: (name: string, device: Device) =>
    post<ShopperOut>('/v1/shoppers', { name, device }),
  journey: (id: string) => http<Journey>(`/v1/shoppers/${id}/journey`),
  resetData: (id: string) =>
    http<{ reset: boolean }>(`/v1/shoppers/${id}/data`, { method: 'DELETE' }),
  decide: (req: DecideRequest) => post<DecideResponse>('/v1/decide', req),
  /** Never throws: on timeout, error or no network the page gets "no offer" and carries on. */
  decideSafe: async (req: DecideRequest): Promise<DecideResponse> => {
    try {
      return await post<DecideResponse>('/v1/decide', req, DECIDE_TIMEOUT_MS)
    } catch {
      return fallbackDecision(req)
    }
  },
  session: (sid: string) => http<SessionFunnel>(`/v1/sessions/${sid}`),
  whatif: (req: DecideRequest) => post<DecideResponse>('/v1/whatif', req),
  feedback: async (decision_id: string, outcome: Outcome): Promise<FeedbackResponse> => {
    if (decision_id.startsWith(LOCAL_PREFIX))
      return { recorded: false, duplicate: false, learned: false }
    // idempotent: a retry of the same decision and outcome cannot be counted twice
    return post<FeedbackResponse>(
      '/v1/feedback',
      { decision_id, outcome, idempotency_key: `web-${decision_id}-${outcome}` },
      4000,
    ).catch(() => ({ recorded: false, duplicate: false, learned: false }))
  },
  campaigns: () => http<Campaign[]>('/v1/campaigns'),
  createCampaign: (b: CampaignCreate) => post<Campaign>('/v1/campaigns', b),
  patchCampaign: (id: string, b: Partial<{ paused: boolean; bid: number; daily_budget: number }>) =>
    http<Campaign>(`/v1/campaigns/${id}`, { method: 'PATCH', body: JSON.stringify(b) }),
  retailerSettings: (id: string) => http<RetailerSettings>(`/v1/retailers/${id}/settings`),
  saveRetailerSettings: (
    id: string,
    b: Omit<RetailerSettings, 'retailer_id' | 'name' | 'all_placements'>,
  ) =>
    http<RetailerSettings>(`/v1/retailers/${id}/settings`, {
      method: 'PUT',
      body: JSON.stringify(b),
    }),
  retailerReport: (id: string) =>
    http<{ placements: PlacementReport[] }>(`/v1/retailers/${id}/report`),
  money: (retailerId?: string) =>
    http<MoneyFlow>(`/v1/money${retailerId ? `?retailer_id=${retailerId}` : ''}`),
  offers: () => http<OfferStat[]>('/v1/offers'),
  policies: () =>
    http<{ name: string; version: string; learns: boolean; n_updates: number }[]>('/v1/policies'),
  health: () =>
    http<{
      status: string
      policies: Record<string, string>
      sim_available: boolean
      data_source: string
    }>('/v1/health'),
  flags: () => http<Record<string, unknown>>('/v1/flags'),
  putFlags: (f: Record<string, unknown>) =>
    http<Record<string, unknown>>('/v1/flags', { method: 'PUT', body: JSON.stringify(f) }),
  summary: (window = 3600) => http<Summary>(`/v1/metrics/summary?window=${window}`),
  policyTable: () => http<PolicyRow[]>('/v1/metrics/policies'),
  curves: (bucket = 100) => http<Curves>(`/v1/metrics/curves?bucket=${bucket}`),
  segments: () => http<Record<string, SegmentRow[]>>('/v1/metrics/segments'),
  events: () => http<SimEvent[]>('/v1/metrics/events'),
  drift: () => http<DriftReport>('/v1/metrics/drift'),
  coldStart: (offerId: string) =>
    http<{ offer_id: string; opportunities: number[]; mean_rank: number[]; share_shown: number[] }>(
      `/v1/metrics/cold-start/${offerId}`,
    ),
  report: <T>(name: string) => http<T>(`/v1/reports/${name}`),
  simStatus: () =>
    http<{
      available: boolean
      rule_version?: string
      running_jobs?: number
      new_offers?: string[]
    }>('/v1/sim/status'),
  simCrowd: (n: number, policy: string) => post<SimJob>('/v1/sim/crowd', { n, policy }),
  simJob: (id: string) => http<SimJob>(`/v1/sim/jobs/${id}`),
  simDrift: (rule_version: string) =>
    post<{ rule_version: string }>('/v1/sim/drift', { rule_version }),
  simColdStart: (title: string, payout: number, template = 'stream_30') =>
    post<{ offer_id: string; title: string }>('/v1/sim/cold-start', {
      template_offer_id: template,
      title,
      payout,
    }),
  simReset: () => post<{ reset: boolean }>('/v1/sim/reset', {}),
}

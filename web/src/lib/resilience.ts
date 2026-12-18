import type { DecideRequest, DecideResponse } from '../api/types'

export const DECIDE_TIMEOUT_MS = 1500
export const LOCAL_PREFIX = 'dec_local_'

/** Reject after `ms`, aborting the request. */
export function timeoutSignal(ms: number, outer?: AbortSignal | null): AbortSignal {
  const c = new AbortController()
  const t = setTimeout(() => c.abort(new DOMException('timeout', 'TimeoutError')), ms)
  c.signal.addEventListener('abort', () => clearTimeout(t), { once: true })
  outer?.addEventListener('abort', () => c.abort(outer.reason), { once: true })
  return c.signal
}

export const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

/** Exponential backoff with jitter: 200 ms, 400 ms, 800 ms ... capped at 4 s. */
export const backoffMs = (attempt: number, rand: () => number = Math.random) =>
  Math.min(4000, 200 * 2 ** attempt) * (0.75 + rand() * 0.5)

/**
 * What the page uses when /decide is slow, failing or unreachable: no offer, and the order
 * goes through. Offers are an enhancement; checkout must never depend on them.
 */
export function fallbackDecision(req: DecideRequest): DecideResponse {
  const id = Math.random().toString(36).slice(2, 12)
  return {
    decision_id: `${LOCAL_PREFIX}${id}`,
    order_id: `ord_local_${id}`,
    offer: null,
    p_accept: 0,
    p_std: 0,
    expected_value: 0,
    propensity: 1,
    explore: false,
    fallback_used: true,
    tier: 'client_fallback',
    policy: req.policy ?? 'none',
    policy_version: 'none',
    placement: req.placement ?? 'confirmation',
    session_id: req.session_id ?? null,
    latency_ms: 0,
    timings_ms: {},
    explanation: {
      candidates: [],
      contributions: [],
      signals_used: [],
      relevance_floor: 0,
      mode: 'offline',
    },
  } as DecideResponse
}

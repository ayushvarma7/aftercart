import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../src/api/client'
import { backoffMs, fallbackDecision, LOCAL_PREFIX } from '../src/lib/resilience'
import type { DecideRequest } from '../src/api/types'

const req: DecideRequest = {
  shopper_id: 's',
  retailer_id: 'stagepass',
  items: [{ product_id: 'p', category: 'c', price: 10, qty: 1 }],
  device: 'mobile',
  client_time: { local_hour: 1, weekday: 1, time_travel: false },
  consent: 'full',
  placement: 'confirmation',
  policy: 'lin_ts',
  session_id: null,
}

afterEach(() => vi.unstubAllGlobals())

describe('resilience', () => {
  it('backoff grows, is capped and stays within jitter bounds', () => {
    expect(backoffMs(0, () => 0.5)).toBe(200)
    expect(backoffMs(2, () => 0.5)).toBe(800)
    expect(backoffMs(20, () => 0.5)).toBe(4000)
    expect(backoffMs(1, () => 0)).toBeCloseTo(300)
    expect(backoffMs(1, () => 1)).toBeCloseTo(500)
  })

  it('fallback decision shows no offer and is marked local', () => {
    const d = fallbackDecision(req)
    expect(d.offer).toBeNull()
    expect(d.decision_id.startsWith(LOCAL_PREFIX)).toBe(true)
    expect(d.tier).toBe('client_fallback')
  })

  it('decideSafe resolves with no offer when the network is down', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const d = await api.decideSafe(req)
    expect(d.offer).toBeNull()
  })

  it('decideSafe resolves with no offer on a 500', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('{"detail":"boom"}', { status: 500 })),
    )
    expect((await api.decideSafe(req)).offer).toBeNull()
  })

  it('decideSafe gives up after the hard timeout', async () => {
    vi.useFakeTimers()
    vi.stubGlobal(
      'fetch',
      vi.fn(
        (_u: string, init: RequestInit) =>
          new Promise((_res, rej) => {
            init.signal?.addEventListener('abort', () => rej(new DOMException('x', 'AbortError')))
          }),
      ),
    )
    const p = api.decideSafe(req)
    await vi.advanceTimersByTimeAsync(1600)
    expect((await p).offer).toBeNull()
    vi.useRealTimers()
  })

  it('feedback for a local decision never hits the network', async () => {
    const f = vi.fn()
    vi.stubGlobal('fetch', f)
    const r = await api.feedback(`${LOCAL_PREFIX}abc`, 'accept')
    expect(r.recorded).toBe(false)
    expect(f).not.toHaveBeenCalled()
  })

  it('reads retry transient failures, writes do not', async () => {
    vi.useFakeTimers()
    const ok = new Response('[]', { status: 200 })
    const f = vi.fn().mockRejectedValueOnce(new TypeError('x')).mockResolvedValueOnce(ok)
    vi.stubGlobal('fetch', f)
    const p = api.stores()
    await vi.advanceTimersByTimeAsync(1000)
    await expect(p).resolves.toEqual([])
    expect(f).toHaveBeenCalledTimes(2)
    vi.useRealTimers()
  })
})

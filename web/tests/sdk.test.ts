// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createRequire } from 'node:module'

const require_ = createRequire(import.meta.url)
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const TME: any = require_('../../sdk/tme.js')

const offer = {
  offer_id: 'o1',
  title: 'Venue parking pass',
  body: 'A spot near the doors.',
  cta: 'Add for $12',
  advertiser: 'ParkRight',
  kind: 'addon',
  price: 12,
  discount: 0,
  creative: 'urgency',
  layout: 'card',
}
const ctx = { items: [{ product_id: 'p1', category: 'concert', price: 90, qty: 1 }] }
const ok = (body: unknown) =>
  Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) })

let host: HTMLElement
beforeEach(() => {
  localStorage.clear()
  host = document.createElement('div')
  document.body.appendChild(host)
  TME.init({ retailerId: 'stagepass', apiBase: 'http://api', timeoutMs: 60, shopperId: 'shp_1' })
})
afterEach(() => {
  vi.restoreAllMocks()
  host.remove()
})

describe('tme.js', () => {
  it('renders the offer and sends idempotent feedback on accept', async () => {
    const calls: { url: string; body: Record<string, unknown> }[] = []
    vi.stubGlobal('fetch', (url: string, init: { body: string }) => {
      calls.push({ url, body: JSON.parse(init.body) })
      return url.endsWith('/v1/decide')
        ? ok({ decision_id: 'dec_1', offer, tier: 'primary' })
        : ok({})
    })
    const accepted = vi.fn()
    const r = await TME.placement('cart', host, { ...ctx, onAccept: accepted })
    expect(r.shown).toBe(true)
    const card = host.shadowRoot!.querySelector('[data-testid="tme-offer"]')!
    expect(card.textContent).toContain('Venue parking pass')
    expect(card.getAttribute('data-creative')).toBe('urgency')
    ;(host.shadowRoot!.querySelector('[data-testid="tme-accept"]') as HTMLElement).click()
    expect(accepted).toHaveBeenCalledOnce()
    await Promise.resolve()
    const fb = calls.find((c) => c.url.endsWith('/v1/feedback'))!
    expect(fb.body).toMatchObject({
      decision_id: 'dec_1',
      outcome: 'accept',
      idempotency_key: 'sdk-dec_1',
    })
    expect(calls[0]?.body).toMatchObject({
      placement: 'cart',
      retailer_id: 'stagepass',
      consent: 'full',
    })
  })

  it('renders nothing and resolves when the API is slower than the timeout', async () => {
    vi.stubGlobal('fetch', () => new Promise(() => {})) // never answers
    const t0 = Date.now()
    const r = await TME.placement('confirmation', host, ctx)
    expect(r.shown).toBe(false)
    expect(Date.now() - t0).toBeLessThan(500)
    expect(host.shadowRoot).toBeNull()
  })

  it('renders nothing on a server error', async () => {
    vi.stubGlobal('fetch', () =>
      Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({}) }),
    )
    expect((await TME.placement('payment', host, ctx)).shown).toBe(false)
    expect(host.shadowRoot).toBeNull()
  })

  it('renders nothing when the network is unreachable', async () => {
    vi.stubGlobal('fetch', () => Promise.reject(new TypeError('Failed to fetch')))
    const r = await TME.placement('confirmation', host, ctx)
    expect(r).toMatchObject({ shown: false })
  })

  it('never throws on bad input', async () => {
    expect((await TME.placement('nonsense', host, ctx)).shown).toBe(false)
    expect((await TME.placement('cart', null, ctx)).shown).toBe(false)
    expect((await TME.placement('cart', host, { items: [] })).shown).toBe(false)
  })

  it('escapes offer text (no HTML injection)', async () => {
    const evil = { ...offer, title: '<img src=x onerror=alert(1)>' }
    vi.stubGlobal('fetch', () => ok({ decision_id: 'd', offer: evil }))
    await TME.placement('cart', host, ctx)
    expect(host.shadowRoot!.querySelector('img')).toBeNull()
    expect(host.shadowRoot!.textContent).toContain('<img src=x')
  })

  it('a failing host callback does not break the SDK', async () => {
    vi.stubGlobal('fetch', () => ok({ decision_id: 'd', offer }))
    await TME.placement('cart', host, {
      ...ctx,
      onAccept: () => {
        throw new Error('host bug')
      },
    })
    expect(() =>
      (host.shadowRoot!.querySelector('[data-testid="tme-accept"]') as HTMLElement).click(),
    ).not.toThrow()
  })
})

import { expect, test } from '@playwright/test'
import type { Browser, Page } from '@playwright/test'
import fs from 'node:fs'

// Captures stills and real decision data for the text-only walkthrough video:
//   WALK=../video/work/walk TME_API_PORT=8002 npx playwright test e2e/walkthrough.spec.ts --project=desktop
// Output: <dir>/*.png (2x device pixels) and <dir>/data.json (real decisions with timings_ms).
const OUT = process.env.WALK ?? ''
test.skip(!OUT, 'walkthrough capture only on demand')
const BASE = 'http://127.0.0.1:4173'

type Rect = { x: number; y: number; w: number; h: number }
type Decision = {
  label: string
  req: Record<string, unknown>
  res: Record<string, unknown>
}
const data: {
  decisions: Decision[]
  rects: Record<string, Record<string, Rect>>
  variants: Record<string, Decision>
  feedback: Decision[]
  viewport: Record<string, { w: number; h: number }>
} = { decisions: [], rects: {}, variants: {}, feedback: [], viewport: {} }

const session = (shopperId: string, device: string, hour: number, wd: number, consent = 'full') =>
  JSON.stringify({
    shopperId,
    device,
    policy: 'logistic',
    consent,
    clock: { mode: 'travel', hour, weekday: wd },
    carts: {},
    saved: {},
    promo: {},
  })

async function open(
  browser: Browser,
  o: {
    shopper: string
    device: string
    hour: number
    wd: number
    consent?: string
    phone?: boolean
  },
  label: string,
) {
  const phone = !!o.phone
  const vp = phone ? { width: 390, height: 844 } : { width: 1280, height: 720 }
  const context = await browser.newContext({
    baseURL: BASE,
    viewport: vp,
    deviceScaleFactor: 2,
    isMobile: phone,
    hasTouch: phone,
  })
  await context.addInitScript(
    (s) => localStorage.setItem('tme:session:v1', s),
    session(o.shopper, o.device, o.hour, o.wd, o.consent),
  )
  await context.addInitScript(() => {
    const style = document.createElement('style')
    style.textContent =
      '[data-testid="demo-toggle"]{display:none!important}*{caret-color:transparent!important}'
    document.addEventListener('DOMContentLoaded', () => document.head.appendChild(style))
  })
  const page = await context.newPage()
  page.setDefaultTimeout(20_000)
  data.viewport[label] = { w: vp.width, h: vp.height }
  page.on('response', async (r) => {
    if (r.url().endsWith('/v1/feedback') && r.request().method() === 'POST') {
      try {
        data.feedback.push({
          label,
          req: r.request().postDataJSON(),
          res: await r.json(),
        })
      } catch {
        /* ignore */
      }
      return
    }
    if (!r.url().endsWith('/v1/decide') || r.request().method() !== 'POST') return
    try {
      const res = await r.json()
      const req = r.request().postDataJSON()
      data.decisions.push({ label: `${label}:${req.placement}`, req, res })
    } catch {
      /* ignore */
    }
  })
  return { context, page }
}

async function shot(page: Page, name: string, rects: Record<string, string> = {}) {
  if (!name.includes('processing')) await page.waitForTimeout(500)
  await page.screenshot({ path: `${OUT}/${name}.png` })
  const out: Record<string, Rect> = {}
  for (const [k, sel] of Object.entries(rects)) {
    const b = await page
      .locator(sel)
      .first()
      .boundingBox({ timeout: 2000 })
      .catch(() => null)
    if (b) out[k] = { x: b.x, y: b.y, w: b.width, h: b.height }
  }
  data.rects[name] = out
}

async function pay(page: Page) {
  for (let i = 0; i < 4 && !(await page.getByTestId('pay').isVisible()); i++) {
    const cont = page.getByTestId('continue')
    await cont.or(page.getByTestId('pay')).first().waitFor({ timeout: 30_000 })
    if (await cont.isVisible()) await cont.click()
    await page.waitForTimeout(300)
  }
  await page.getByTestId('pay').click()
  await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
    timeout: 20_000,
  })
}

/** A quick order that only keeps the confirmation still and the real decisions. */
async function quick(
  browser: Browser,
  label: string,
  o: Parameters<typeof open>[1],
  store: string,
  product: string,
  qty = 1,
  still = false,
) {
  const { context, page } = await open(browser, o, label)
  await page.goto(`/s/${store}`)
  await page.getByTestId(`add-${product}`).click()
  await page.getByRole('link', { name: 'View full cart' }).click()
  for (let i = 1; i < qty; i++) await page.getByRole('button', { name: /Increase/ }).click()
  await page.getByRole('link', { name: 'Go to checkout' }).click()
  await pay(page)
  await page.waitForTimeout(900)
  if (still) await shot(page, `d-${label}`, { offer: '[data-testid="offer-card"]', bar: 'header' })
  await context.close()
}

test('walkthrough footage', async ({ browser }) => {
  test.setTimeout(2_400_000)
  fs.mkdirSync(OUT, { recursive: true })

  // 0. Same cart, different moment, asked as side-effect free what-ifs on a fresh database
  {
    const api = await browser.newContext({ baseURL: BASE })
    const base = {
      shopper_id: 'shp_demo_ayush',
      retailer_id: 'stagepass',
      items: [{ product_id: 'sp_100', category: 'concert', price: 114.91, qty: 2 }],
      device: 'mobile',
      client_time: { local_hour: 20, weekday: 4, time_travel: true },
      policy: 'logistic',
      placement: 'confirmation',
      consent: 'full',
    }
    const variants: Record<string, Record<string, unknown>> = {
      personal: {},
      '9am': { client_time: { local_hour: 9, weekday: 4, time_travel: true } },
      '2am': { client_time: { local_hour: 2, weekday: 4, time_travel: true } },
      desktop: { device: 'desktop' },
      tablet: { device: 'tablet' },
      contextual: { consent: 'contextual' },
    }
    for (const [k, patch] of Object.entries(variants)) {
      const req = { ...base, ...patch }
      const r = await api.request.post('/v1/whatif', { data: req })
      expect(r.ok()).toBeTruthy()
      data.variants[k] = { label: k, req, res: await r.json() }
    }
    await api.close()
  }

  // 1. Ayush on a phone, Friday 8 PM, Stagepass: the full flow
  {
    const { context, page } = await open(
      browser,
      { shopper: 'shp_demo_ayush', device: 'mobile', hour: 20, wd: 4, phone: true },
      'ayush',
    )
    await page.goto('/s/stagepass')
    await page.waitForTimeout(1200)
    await shot(page, 'p-store', { add: '[data-testid="add-sp_100"]' })
    await page.getByTestId('add-sp_100').click()
    await page.getByRole('link', { name: 'View full cart' }).click()
    await page.getByRole('button', { name: /Increase/ }).click()
    await expect(page.getByTestId('cart-boost')).toBeVisible({ timeout: 10_000 })
    await shot(page, 'p-cart', { boost: '[data-testid="cart-boost"]' })
    await page.getByRole('link', { name: 'Go to checkout' }).click()
    await page.waitForTimeout(600)
    await shot(page, 'p-checkout')
    for (let i = 0; i < 3; i++) {
      await page.getByTestId('continue').click()
      await page.waitForTimeout(500)
    }
    await expect(page.getByTestId('pay-perk')).toBeVisible({ timeout: 10_000 })
    await page.getByTestId('pay-perk').getByRole('switch').click()
    await page.getByTestId('pay-perk').scrollIntoViewIfNeeded()
    await shot(page, 'p-pay', { perk: '[data-testid="pay-perk"]' })
    await page.getByTestId('pay').click()
    await expect(page.getByTestId('latency-bar')).toBeVisible({ timeout: 10_000 })
    await page.waitForTimeout(500)
    await shot(page, 'p-processing', { bar: '[data-testid="latency-bar"]' })
    await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
      timeout: 20_000,
    })
    await page.waitForTimeout(1000)
    await shot(page, 'p-confirm', { offer: '[data-testid="offer-card"]' })
    await page.getByTestId('why-toggle').click()
    await page.waitForTimeout(900)
    await page.getByTestId('candidate-table').scrollIntoViewIfNeeded()
    await shot(page, 'p-why', { table: '[data-testid="candidate-table"]' })
    // the same explanation on a laptop-sized screen, for the behind-the-scenes chapter
    await page.setViewportSize({ width: 1280, height: 720 })
    await page.waitForTimeout(700)
    await page.evaluate(() => {
      const el = document.querySelector('[data-testid="explain-panel"]') as HTMLElement
      window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 90)
    })
    await shot(page, 'd-why', {
      table: '[data-testid="candidate-table"]',
      panel: '[data-testid="explain-panel"]',
    })
    await page.setViewportSize({ width: 390, height: 844 })
    await page.waitForTimeout(500)
    await page.getByTestId('why-toggle').scrollIntoViewIfNeeded()
    await page.getByTestId('accept').click()
    await expect(page.getByTestId('learn-diff')).toBeVisible({ timeout: 10_000 })
    await page.getByTestId('learn-diff').scrollIntoViewIfNeeded()
    await shot(page, 'p-learn', { diff: '[data-testid="learn-diff"]' })
    await page.getByTestId('track-order').scrollIntoViewIfNeeded()
    await page.getByTestId('track-order').click()
    await expect(page.getByTestId('timeline')).toBeVisible()
    await shot(page, 'p-status', { timeline: '[data-testid="timeline"]' })
    await context.close()
  }

  // 2. Ayush's Journey on desktop
  {
    const { context, page } = await open(
      browser,
      { shopper: 'shp_demo_ayush', device: 'desktop', hour: 20, wd: 4 },
      'ayush-desk',
    )
    await page.goto('/journey')
    await expect(page.getByTestId('timeline')).toBeVisible()
    await shot(page, 'd-journey', { timeline: '[data-testid="timeline"]' })
    await page.mouse.wheel(0, 700)
    await shot(page, 'd-journey-2')
    await context.close()
  }

  // 3. Jessica: the four placements and the basket-size change
  {
    const { context, page } = await open(
      browser,
      { shopper: 'shp_demo_jessica', device: 'desktop', hour: 8, wd: 1 },
      'jessica',
    )
    await page.goto('/s/farway')
    await page.getByTestId('add-fw_100').click()
    await page.getByRole('link', { name: 'View full cart' }).click()
    await expect(page.getByTestId('cart-boost')).toBeVisible({ timeout: 10_000 })
    await shot(page, 'd-jess-cart', { boost: '[data-testid="cart-boost"]' })
    await page.getByRole('link', { name: 'Go to checkout' }).click()
    for (let i = 0; i < 3; i++) await page.getByTestId('continue').click()
    await expect(page.getByTestId('pay-perk')).toBeVisible({ timeout: 10_000 })
    await shot(page, 'd-jess-pay', { perk: '[data-testid="pay-perk"]' })
    await page.getByTestId('pay').click()
    await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
      timeout: 20_000,
    })
    await page.waitForTimeout(900)
    await shot(page, 'd-jess-confirm', { offer: '[data-testid="offer-card"]' })
    if (await page.getByTestId('decline').count()) await page.getByTestId('decline').click()
    await page.getByTestId('track-order').click()
    await expect(page.getByTestId('timeline')).toBeVisible()
    await page.waitForTimeout(1500)
    await shot(page, 'd-jess-status', { timeline: '[data-testid="timeline"]' })
    await context.close()
  }
  const J = { shopper: 'shp_demo_jessica', device: 'desktop', hour: 8, wd: 1 }
  await quick(browser, 'jess-hotel', J, 'farway', 'fw_101', 1, true)
  await quick(browser, 'jess-flights', J, 'farway', 'fw_100', 2, true)

  // 4. Persona montage
  await quick(
    browser,
    'sam',
    { shopper: 'shp_demo_sam', device: 'mobile', hour: 23, wd: 5 },
    'threadline',
    'tl_101',
    1,
    true,
  )
  await quick(
    browser,
    'lena',
    { shopper: 'shp_demo_lena', device: 'desktop', hour: 10, wd: 6 },
    'pantrynow',
    'pn_103',
    1,
    true,
  )
  await quick(
    browser,
    'jo',
    { shopper: 'shp_demo_jo', device: 'tablet', hour: 14, wd: 2 },
    'voltcart',
    'vc_100',
    1,
    true,
  )
  await quick(
    browser,
    'dev',
    { shopper: 'shp_demo_dev', device: 'mobile', hour: 20, wd: 4 },
    'stagepass',
    'sp_100',
    2,
    true,
  )

  // 5. A guest books two flights and takes the trip protection offer
  {
    const { context, page } = await open(browser, J, 'jessica-accept')
    await page.goto('/s/farway')
    await page.getByTestId('add-fw_100').click()
    await page.getByRole('link', { name: 'View full cart' }).click()
    await page.getByRole('button', { name: /Increase/ }).click()
    await page.getByRole('link', { name: 'Go to checkout' }).click()
    await pay(page)
    await page.waitForTimeout(900)
    await shot(page, 'd-jess2-confirm', { offer: '[data-testid="offer-card"]' })
    await page.getByTestId('accept').click()
    await expect(page.getByTestId('learn-diff')).toBeVisible({ timeout: 10_000 })
    await page.getByTestId('learn-diff').scrollIntoViewIfNeeded()
    await shot(page, 'd-jess2-learn', { diff: '[data-testid="learn-diff"]' })
    await context.close()
  }

  // 6. Platform pages
  {
    const { context, page } = await open(
      browser,
      { shopper: 'shp_demo_ayush', device: 'desktop', hour: 20, wd: 4 },
      'plat',
    )
    await page.goto('/')
    await page.waitForTimeout(1200)
    await shot(page, 'd-home', { nav: 'nav[aria-label="Primary"]', stats: 'main' })
    await page.goto('/partner/stagepass')
    await page.waitForTimeout(1500)
    await shot(page, 'd-partner', {
      report: '[data-testid="placement-report"]',
      save: '[data-testid="save-guardrails"]',
    })
    await page.goto('/studio')
    await page.waitForTimeout(800)
    await page.getByRole('textbox', { name: 'Headline' }).fill('Encore night parking pass')
    await page
      .getByRole('textbox', { name: 'Body' })
      .fill('A guaranteed spot five minutes from the doors.')
    await page.getByRole('spinbutton', { name: /Bid per accepted/ }).fill('90')
    await shot(page, 'd-studio-form', {
      form: '[data-testid="campaign-form"]',
      launch: '[data-testid="launch"]',
    })
    await page.getByTestId('launch').click()
    await expect(page.getByTestId('campaign-table')).toContainText('Encore night parking pass', {
      timeout: 10_000,
    })
    await page.getByTestId('campaign-table').scrollIntoViewIfNeeded()
    await shot(page, 'd-studio-live', { table: '[data-testid="campaign-table"]' })
    await page.goto('/experiments')
    await page.getByRole('button', { name: 'Inspect' }).first().click()
    await page.waitForTimeout(1500)
    await shot(page, 'd-experiments')
    await page.goto('/insights')
    await page.waitForTimeout(2500)
    await shot(page, 'd-insights')
    await context.close()
  }
  fs.writeFileSync(`${OUT}/data.json`, JSON.stringify(data, null, 1))
})

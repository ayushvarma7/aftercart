import { expect, test } from '@playwright/test'
import type { Browser } from '@playwright/test'
import fs from 'node:fs'

// Captures the raw footage for the launch video: VIDEO=1 npx playwright test e2e/video.spec.ts --project=desktop
test.skip(!process.env.VIDEO, 'video capture only on demand')
const work = '../video/work'
const BASE = 'http://127.0.0.1:4173'

const session = (shopperId: string, device: string, hour: number, weekday: number) =>
  JSON.stringify({
    shopperId,
    device,
    policy: 'logistic',
    consent: 'full',
    clock: { mode: 'travel', hour, weekday },
    carts: {},
    saved: {},
    promo: {},
  })

async function ctx(
  browser: Browser,
  shopper: string,
  device: string,
  hour: number,
  wd: number,
  phone: boolean,
) {
  const context = await browser.newContext({
    baseURL: BASE,
    viewport: phone ? { width: 390, height: 844 } : { width: 1440, height: 810 },
    deviceScaleFactor: phone ? 2 : 4 / 3,
    isMobile: phone,
    hasTouch: phone,
    recordVideo: {
      dir: `${work}/${phone ? 'phone' : 'desk'}`,
      size: phone ? { width: 780, height: 1688 } : { width: 1920, height: 1080 },
    },
  })
  await context.addInitScript(
    (s) => localStorage.setItem('tme:session:v1', s),
    session(shopper, device, hour, wd),
  )
  await context.addInitScript(() => {
    const style = document.createElement('style')
    style.textContent = '[data-testid="demo-toggle"]{display:none!important}'
    document.addEventListener('DOMContentLoaded', () => document.head.appendChild(style))
  })
  return context
}

test('footage', async ({ browser }) => {
  test.setTimeout(240_000)
  fs.rmSync(`${work}/phone`, { recursive: true, force: true })
  fs.rmSync(`${work}/desk`, { recursive: true, force: true })
  const marks: Record<string, number> = {}

  // A. Ayush on a phone, Friday 8 PM
  {
    const c = await ctx(browser, 'shp_demo_ayush', 'mobile', 20, 4, true)
    const page = await c.newPage()
    const t0 = Date.now()
    const mark = (k: string) => (marks[k] = (Date.now() - t0) / 1000)
    await page.goto('/s/stagepass')
    await page.waitForTimeout(1500)
    mark('store')
    await page.getByTestId('add-sp_100').click()
    await page.waitForTimeout(700)
    await page.getByRole('link', { name: 'View full cart' }).click()
    await page.waitForTimeout(600)
    await page.getByRole('button', { name: /Increase/ }).click()
    await expect(page.getByTestId('cart-boost')).toBeVisible({ timeout: 10_000 })
    mark('cart')
    await page.waitForTimeout(2200)
    await page.getByRole('link', { name: 'Go to checkout' }).click()
    await page.waitForTimeout(1100)
    mark('checkout')
    for (let i = 0; i < 3; i++) {
      await page.getByTestId('continue').click()
      await page.waitForTimeout(1000)
    }
    await expect(page.getByTestId('pay-perk')).toBeVisible({ timeout: 10_000 })
    await page.getByTestId('pay-perk').getByRole('switch').click()
    mark('payment')
    await page.waitForTimeout(1300)
    await page.getByTestId('pay').click()
    await expect(page.getByTestId('latency-bar')).toBeVisible({ timeout: 10_000 })
    mark('latency')
    await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
      timeout: 20_000,
    })
    mark('confirmation')
    await page.waitForTimeout(2600)
    await page.getByTestId('why-toggle').click()
    mark('why')
    await page.waitForTimeout(2600)
    await page.getByTestId('why-toggle').scrollIntoViewIfNeeded()
    await page.getByTestId('accept').click()
    await expect(page.getByTestId('learn-diff')).toBeVisible({ timeout: 10_000 })
    await page.getByTestId('learn-diff').scrollIntoViewIfNeeded()
    mark('learn')
    await page.waitForTimeout(3000)
    mark('end')
    await c.close()
  }

  // B. the platform home on desktop
  {
    const c = await ctx(browser, 'shp_demo_ayush', 'desktop', 20, 4, false)
    const page = await c.newPage()
    const t0 = Date.now()
    await page.goto('/')
    await page.waitForTimeout(2500)
    await page.mouse.wheel(0, 520)
    await page.waitForTimeout(2800)
    marks['home_len'] = (Date.now() - t0) / 1000
    await c.close()
  }
  fs.writeFileSync(`${work}/marks.json`, JSON.stringify(marks, null, 1))

  // C. Jessica's four placements, stills on desktop
  {
    const c = await ctx(browser, 'shp_demo_jessica', 'desktop', 8, 1, false)
    const page = await c.newPage()
    const shot = (n: string) => page.screenshot({ path: `${work}/jess-${n}.png` })
    await page.goto('/s/farway')
    await page.getByTestId('add-fw_100').click()
    await page.getByRole('link', { name: 'View full cart' }).click()
    await expect(page.getByTestId('cart-boost')).toBeVisible({ timeout: 10_000 })
    await page.waitForTimeout(500)
    await shot('1-cart')
    await page.getByRole('link', { name: 'Go to checkout' }).click()
    for (let i = 0; i < 3; i++) await page.getByTestId('continue').click()
    await expect(page.getByTestId('pay-perk')).toBeVisible({ timeout: 10_000 })
    await page.waitForTimeout(500)
    await shot('2-payment')
    await page.getByTestId('pay').click()
    await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
      timeout: 20_000,
    })
    await page.waitForTimeout(900)
    await shot('3-confirmation')
    if (await page.getByTestId('decline').count()) await page.getByTestId('decline').click()
    await page.getByTestId('track-order').click()
    await expect(page.getByTestId('timeline')).toBeVisible()
    await page.waitForTimeout(1800)
    await shot('4-status')
    await c.close()
  }
})

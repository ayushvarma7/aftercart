import { expect, test } from '@playwright/test'
import { toPayment } from './helpers'
import type { Page } from '@playwright/test'

async function toCheckout(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: 'New guest' }).click()
  await page.goto('/s/stagepass')
  await page.getByTestId('add-sp_100').click()
  await page.getByRole('link', { name: 'Go to checkout' }).click()
}

test('checkout completes with no offer when /decide errors', async ({ page }) => {
  await page.route('**/v1/decide', (r) => r.abort('failed'))
  await toCheckout(page)
  await toPayment(page)
  await page.getByTestId('pay').click()
  await expect(page).toHaveURL(/confirmation/, { timeout: 15_000 })
  await expect(page.getByText(/order/i).first()).toBeVisible()
  await expect(page.getByTestId('offer-card')).toHaveCount(0)
})

test('checkout completes within seconds when /decide hangs', async ({ page }) => {
  await page.route('**/v1/decide', async (r) => {
    await new Promise((res) => setTimeout(res, 20_000))
    await r.abort()
  })
  await toCheckout(page)
  const t0 = Date.now()
  await toPayment(page)
  await page.getByTestId('pay').click()
  await expect(page).toHaveURL(/confirmation/, { timeout: 15_000 })
  expect(Date.now() - t0).toBeLessThan(8_000) // hard client timeout 1.5 s plus the checkout animation
})

test('checkout completes when /decide returns 500', async ({ page }) => {
  await page.route('**/v1/decide', (r) =>
    r.fulfill({ status: 500, body: '{"detail":"boom"}', contentType: 'application/json' }),
  )
  await toCheckout(page)
  await toPayment(page)
  await page.getByTestId('pay').click()
  await expect(page).toHaveURL(/confirmation/, { timeout: 15_000 })
})

test('offline banner appears and disappears without moving the page', async ({ page, context }) => {
  await page.goto('/')
  const banner = page.getByTestId('offline-banner')
  await expect(banner).toHaveText('')
  const before = await page.locator('main').boundingBox()
  await context.setOffline(true)
  await expect(banner).toContainText('offline')
  await context.setOffline(false)
  await expect(banner).toHaveText('')
  const after = await page.locator('main').boundingBox()
  expect(after?.y).toBe(before?.y)
})

test('insights shows reconnecting when the stream drops and recovers', async ({ page }) => {
  let block = true
  await page.route('**/v1/metrics/stream*', (r) => (block ? r.abort('failed') : r.continue()))
  await page.goto('/insights')
  const status = page.getByTestId('stream-status')
  await expect(status).toContainText('reconnecting', { timeout: 10_000 })
  block = false
  await expect(status).toContainText('live', { timeout: 20_000 })
})

test('a slow network still lets the store and checkout render', async ({ page }) => {
  const cdp = await page.context().newCDPSession(page)
  await cdp.send('Network.enable')
  await cdp.send('Network.emulateNetworkConditions', {
    offline: false,
    latency: 400,
    downloadThroughput: (200 * 1024) / 8,
    uploadThroughput: (200 * 1024) / 8,
  })
  await toCheckout(page)
  await toPayment(page)
})

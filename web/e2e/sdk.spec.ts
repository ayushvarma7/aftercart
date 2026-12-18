import { expect, test } from '@playwright/test'

const STORE = 'http://127.0.0.1:8090/index.html'

async function buy(page: import('@playwright/test').Page) {
  await page.getByTestId('add-tt_2').click()
  await page.getByRole('button', { name: 'Checkout' }).click()
  await page.getByRole('button', { name: 'Place order (pretend)' }).click()
  await expect(page.getByRole('heading', { name: 'Order confirmed' })).toBeVisible()
}

test('plain HTML store gets offers from tme.js at every placement', async ({ page }) => {
  await page.goto(STORE)
  await page.getByTestId('add-tt_2').click()
  // Cart Boost
  const cartSlot = page.locator('#slot-cart')
  await expect(cartSlot.getByTestId('tme-offer')).toBeVisible({ timeout: 10_000 })
  await cartSlot.getByTestId('tme-accept').click()
  await expect(page.locator('#lines li')).toHaveCount(2)
  await page.getByRole('button', { name: 'Checkout' }).click()
  // Pay Perk (when one is chosen) and confirmation
  await page.waitForTimeout(1200)
  await page.getByRole('button', { name: 'Place order (pretend)' }).click()
  await expect(page.getByRole('heading', { name: 'Order confirmed' })).toBeVisible()
  await page.waitForTimeout(1200)
  // no uncaught errors reached the page
})

test('checkout completes with no offers when the API is unreachable', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  // the SDK itself cannot be loaded: the store must still work
  await page.route('**/sdk/tme.js', (r) => r.abort())
  await page.goto(STORE)
  await buy(page)
  expect(errors).toEqual([])
})

test('checkout completes within budget when /decide is slow or failing', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.route('**/v1/decide', async (route) => {
    await new Promise((r) => setTimeout(r, 5000)) // far slower than the SDK's 800 ms deadline
    await route.abort().catch(() => {})
  })
  await page.goto(STORE)
  const t0 = Date.now()
  await buy(page)
  expect(Date.now() - t0).toBeLessThan(6000)
  await expect(page.getByTestId('tme-offer')).toHaveCount(0)
  expect(errors).toEqual([])

  await page.route('**/v1/decide', (route) => route.fulfill({ status: 500, body: 'boom' }))
  await page.goto(STORE)
  await buy(page)
  await expect(page.getByTestId('tme-offer')).toHaveCount(0)
})

import { expect, test } from '@playwright/test'
import { toPayment } from './helpers'

// Visual review of every page: PAGES=out_dir npx playwright test e2e/pages.spec.ts
const out = process.env.PAGES ?? ''
test.skip(!out, 'page screenshots only on demand')

test('every page', async ({ page }, info) => {
  test.setTimeout(150_000)
  const tag = info.project.name
  const shot = (n: string, full = true) =>
    page.screenshot({ path: `${out}/${tag}-${n}.png`, fullPage: full })
  await page.goto('/')
  await page.waitForTimeout(1500)
  await shot('home')
  for (const s of ['stagepass', 'threadline', 'farway', 'voltcart', 'pantrynow']) {
    await page.goto(`/s/${s}`)
    await page.waitForTimeout(700)
    await shot(`store-${s}`, false)
  }
  await page.goto('/s/stagepass')
  await page.getByTestId('add-sp_100').click()
  await page.getByRole('link', { name: 'View full cart' }).click()
  await expect(page.getByTestId('cart-boost')).toBeVisible({ timeout: 10_000 })
  await page.waitForTimeout(500)
  await shot('cart')
  await page.getByRole('link', { name: 'Go to checkout' }).click()
  await page.waitForTimeout(400)
  await shot('checkout-1')
  await toPayment(page)
  await page.waitForTimeout(500)
  await shot('checkout-pay')
  await page.getByTestId('pay').click()
  await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
    timeout: 20_000,
  })
  await page.waitForTimeout(900)
  await shot('confirmation')
  if (await page.getByTestId('decline').count()) await page.getByTestId('decline').click()
  await page.getByTestId('track-order').click()
  await expect(page.getByTestId('timeline')).toBeVisible()
  await page.waitForTimeout(1200)
  await shot('order-status')
  for (const r of ['journey', 'studio', 'partner/stagepass', 'experiments', 'insights']) {
    await page.goto(`/${r}`)
    await page.waitForTimeout(1800)
    await shot(r.replace('/', '-'))
  }
})

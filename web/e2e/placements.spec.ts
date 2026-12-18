import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { toPayment } from './helpers'
import type { Page } from '@playwright/test'

async function scan(page: Page) {
  await page.waitForTimeout(800)
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  const bad = r.violations.filter((v) => v.impact === 'critical' || v.impact === 'serious')
  expect(bad.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual(
    [],
  )
}

async function newGuest(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: 'New guest' }).click()
  await expect(page.getByLabel('Shopper')).not.toHaveValue(/shp_demo/)
}

test('cart boost, pay perk, funnel view and order status, end to end', async ({ page }) => {
  await newGuest(page)
  await page.goto('/s/stagepass')
  await page.getByTestId('add-sp_100').click()
  // 1. Cart Boost: an add-on in the cart drawer
  const drawer = page.getByRole('dialog', { name: 'Shopping cart' })
  await expect(drawer).toBeVisible()
  const boost = page.getByTestId('cart-boost')
  await expect(boost).toBeVisible({ timeout: 10_000 })
  const before = await drawer
    .getByText(/^Subtotal/)
    .locator('..')
    .innerText()
  if (process.env.SHOTS) await page.screenshot({ path: '../docs/img/cart-boost.png' })
  await scan(page)
  await page.getByTestId('boost-add').click()
  await expect(boost).toContainText('Added')
  expect(
    await drawer
      .getByText(/^Subtotal/)
      .locator('..')
      .innerText(),
  ).not.toBe(before)

  // 2. Pay Perk: taking it lowers the total
  await page.getByRole('link', { name: 'Go to checkout' }).click()
  await toPayment(page)
  const perk = page.getByTestId('pay-perk')
  await expect(perk).toBeVisible({ timeout: 10_000 })
  await expect(page.getByTestId('perk-discount')).toHaveCount(0)
  await perk.getByRole('switch').click()
  await expect(page.getByTestId('perk-discount')).toBeVisible()
  if (process.env.SHOTS) await page.screenshot({ path: '../docs/img/pay-perk.png' })

  await scan(page)

  // 3. Pay -> confirmation shows the funnel across placements
  await page.getByTestId('pay').click()
  await expect(page.getByRole('heading', { name: 'Order confirmed' })).toBeVisible({
    timeout: 20_000,
  })
  const funnel = page.getByTestId('funnel-view')
  await expect(funnel).toBeVisible()
  await expect(funnel.locator('[data-placement="cart"]')).toContainText('Accepted')
  await expect(funnel.locator('[data-placement="payment"]')).toContainText('Accepted')
  await expect(funnel.locator('[data-placement="order_status"]')).toContainText('Not reached')
  if (process.env.SHOTS) await page.screenshot({ path: '../docs/img/funnel.png', fullPage: true })

  // 4. Order status page with its own decision
  if (await page.getByTestId('decline').count()) await page.getByTestId('decline').click()
  await page.getByTestId('track-order').click()
  await expect(page.getByTestId('timeline')).toBeVisible()
  await scan(page)
  await expect(page.getByTestId('funnel-view')).toBeVisible()
  await expect(
    page.getByTestId('funnel-view').locator('[data-placement="order_status"]'),
  ).not.toContainText('Not reached', { timeout: 10_000 })
})

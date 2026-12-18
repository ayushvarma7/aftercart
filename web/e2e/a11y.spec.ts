import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { toPayment } from './helpers'
import type { Page } from '@playwright/test'

async function scan(page: Page) {
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  const bad = r.violations.filter((v) => v.impact === 'critical' || v.impact === 'serious')
  expect(
    bad.map(
      (v) =>
        `${v.id}: ${v.nodes.map((n) => n.target.join(' ') + ' ' + (n.any[0]?.message ?? '')).join(' | ')}`,
    ),
  ).toEqual([])
}

test('no critical or serious axe violations across the flow', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'New guest' }).click()
  await expect(page.getByTestId('store-stagepass')).toBeVisible()
  await scan(page)
  await page.goto('/s/stagepass')
  await expect(page.getByTestId('add-sp_100')).toBeVisible()
  await scan(page)
  await page.getByTestId('add-sp_100').click()
  await scan(page) // cart drawer open
  await page.getByRole('link', { name: 'Go to checkout' }).click()
  await scan(page)
  await toPayment(page)
  await page.getByTestId('pay').click()
  await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
    timeout: 20_000,
  })
  await page.getByTestId('why-toggle').click()
  await page.waitForTimeout(800) // let the entrance animation finish before measuring contrast
  await scan(page)
  await page.goto('/journey')
  await scan(page)
  await page.goto('/insights')
  await expect(page.getByTestId('crowd-panel')).toBeVisible()
  await scan(page)
})

test('checkout is keyboard navigable', async ({ page, isMobile }) => {
  test.skip(isMobile, 'keyboard flow is a desktop concern')
  await page.goto('/s/farway')
  await page.getByTestId('add-fw_100').focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('dialog', { name: 'Shopping cart' })).toBeVisible()
  await page.getByRole('link', { name: 'Go to checkout' }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Checkout' })).toBeVisible()
  await toPayment(page)
  await page.getByTestId('pay').focus()
  await expect(page.getByTestId('pay')).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
    timeout: 20_000,
  })
  await page.getByTestId('why-toggle').focus()
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('explain-panel')).toBeVisible()
})

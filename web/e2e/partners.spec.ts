import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { toPayment } from './helpers'
import type { Page } from '@playwright/test'

async function scan(page: Page) {
  await page.waitForTimeout(600)
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  const bad = r.violations.filter((v) => v.impact === 'critical' || v.impact === 'serious')
  expect(bad.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual(
    [],
  )
}

test('advertiser launches a campaign and retailer turns a placement off', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'New guest' }).click()
  await expect(page.getByLabel('Shopper')).not.toHaveValue(/shp_demo/)

  // advertiser: launch
  await page.goto('/studio')
  const title = `Encore pass ${Date.now() % 100000}`
  await page.getByRole('textbox', { name: 'Headline' }).fill(title)
  await page.getByRole('textbox', { name: 'Body' }).fill('Stream tonight’s encore for free.')
  await page.getByRole('spinbutton', { name: /Bid per accepted/ }).fill('90')
  await scan(page)
  await page.getByTestId('launch').click()
  await expect(page.getByTestId('campaign-table')).toContainText(title, { timeout: 10_000 })
  await page
    .getByRole('row', { name: new RegExp(title) })
    .getByRole('button', { name: 'Pause' })
    .click()
  await expect(page.getByTestId('campaign-table')).toContainText('Paused')
  await page
    .getByRole('row', { name: new RegExp(title) })
    .getByRole('button', { name: 'Resume' })
    .click()

  // shopper: the campaign is a candidate at the next confirmation
  await page.goto('/s/stagepass')
  await page.getByTestId('add-sp_100').click()
  await page.getByRole('link', { name: 'Go to checkout' }).click()
  await toPayment(page)
  await page.getByTestId('pay').click()
  await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
    timeout: 20_000,
  })
  await page.getByTestId('why-toggle').click()
  await expect(page.getByTestId('candidate-table')).toContainText(title)

  // retailer: switch Cart Boost off, the cart no longer shows one
  await page.goto('/partner/stagepass')
  await expect(page.getByTestId('placement-report')).toContainText('Cart Boost')
  await scan(page)
  await page.getByRole('checkbox', { name: 'Cart Boost' }).uncheck()
  await page.getByTestId('save-guardrails').click()
  await expect(page.getByRole('status')).toContainText('Saved')
  await page.goto('/s/stagepass')
  await page.getByTestId('add-sp_100').click()
  await expect(page.getByRole('dialog', { name: 'Shopping cart' })).toBeVisible()
  await page.waitForTimeout(1500)
  await expect(page.getByTestId('cart-boost')).toHaveCount(0)
  // restore for other tests
  await page.goto('/partner/stagepass')
  await page.getByRole('checkbox', { name: 'Cart Boost' }).check()
  await page.getByTestId('save-guardrails').click()
  await expect(page.getByRole('status')).toContainText('Saved')
})

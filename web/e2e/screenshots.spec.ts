import { expect, test } from '@playwright/test'

// Regenerates the README screenshots: SHOTS=1 npx playwright test e2e/screenshots.spec.ts --project=desktop
test.skip(!process.env.SHOTS, 'screenshots only on demand')
const out = '../docs/img'

test('readme screenshots', async ({ page }) => {
  test.setTimeout(120_000)
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/')
  await page.getByRole('button', { name: 'New guest' }).click()
  await expect(page.getByLabel('Shopper')).not.toHaveValue(/shp_demo/)
  await page.screenshot({ path: `${out}/home.png` })

  await page.goto('/s/stagepass')
  await page.waitForTimeout(500)
  await page.screenshot({ path: `${out}/store.png` })
  await page.goto('/s/threadline')
  await page.waitForTimeout(500)
  await page.screenshot({ path: `${out}/store-light.png` })
  await page.goto('/s/stagepass')
  await page.getByTestId('add-sp_100').click()
  await page.getByRole('link', { name: 'Go to checkout' }).click()
  await page.waitForURL('**/checkout')
  await page.waitForTimeout(500)
  await page.screenshot({ path: `${out}/checkout.png` })
  await page.getByTestId('pay').click()
  await expect(page.getByTestId('latency-bar')).toBeVisible()
  await page.waitForTimeout(700)
  await page.screenshot({ path: `${out}/pay-moment.png` })
  await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
    timeout: 20_000,
  })
  await page.getByTestId('why-toggle').click()
  await page.waitForTimeout(900)
  await page.screenshot({ path: `${out}/offer-why.png`, fullPage: true })
  if (await page.getByTestId('accept').count()) {
    await page.getByTestId('accept').click()
    await expect(page.getByTestId('learn-diff')).toBeVisible()
    await page.getByTestId('learn-diff').scrollIntoViewIfNeeded()
    await page.screenshot({ path: `${out}/learned.png`, fullPage: true })
  }
  await page.goto('/studio')
  await page.waitForTimeout(800)
  await page.screenshot({ path: `${out}/studio.png`, fullPage: true })
  await page.goto('/partner/stagepass')
  await page.waitForTimeout(1500)
  await page.screenshot({ path: `${out}/partner.png`, fullPage: true })
  await page.goto('/insights')
  await page.evaluate(() => localStorage.setItem('tme:theme', 'light'))
  await page.reload()
  await page.waitForTimeout(2500)
  await page.screenshot({ path: `${out}/insights.png`, fullPage: true })
  await page.evaluate(() => localStorage.setItem('tme:theme', 'dark'))
  await page.reload()
  await page.waitForTimeout(1500)
  await page.screenshot({ path: `${out}/insights-dark.png`, fullPage: true })
  await page.evaluate(() => localStorage.setItem('tme:theme', 'light'))
})

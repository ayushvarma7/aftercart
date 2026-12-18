import { expect, test } from '@playwright/test'
import { toPayment } from './helpers'

test('consent toggle changes the request, switches change platform flags', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'New guest' }).click()
  await expect(page.getByLabel('Shopper')).not.toHaveValue(/shp_demo/)

  // privacy: contextual only is sent to the API and shown offers still arrive
  await page.getByLabel('Privacy').selectOption('contextual')
  await page.goto('/s/stagepass')
  await page.getByTestId('add-sp_100').click()
  await page.getByRole('link', { name: 'Go to checkout' }).click()
  const req = page.waitForRequest(
    (r) => r.url().endsWith('/v1/decide') && r.postDataJSON().placement === 'confirmation',
  )
  await toPayment(page)
  await page.getByTestId('pay').click()
  expect((await req).postDataJSON().consent).toBe('contextual')
  await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
    timeout: 20_000,
  })
  const card = page.getByTestId('offer-card')
  if (await card.count()) {
    expect(['plain', 'urgency', 'social']).toContain(await card.getAttribute('data-creative'))
    expect(['card', 'compact', 'banner']).toContain(await card.getAttribute('data-layout'))
  }

  // switches
  await page.goto('/insights')
  const sw = page.getByRole('switch', { name: 'Network learning' })
  await expect(sw).toBeChecked()
  await sw.click()
  await expect(sw).not.toBeChecked()
  await page.reload()
  await expect(page.getByRole('switch', { name: 'Network learning' })).not.toBeChecked()
  await page.getByRole('switch', { name: 'Network learning' }).click()
  await expect(page.getByRole('switch', { name: 'Network learning' })).toBeChecked()
})

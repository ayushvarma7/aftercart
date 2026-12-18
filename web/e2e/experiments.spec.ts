import { expect, test } from '@playwright/test'

test('experiments page shows verdicts, confidence sequence and guardrails', async ({ page }) => {
  await page.goto('/experiments')
  await expect(page.getByRole('heading', { name: 'Experiments' })).toBeVisible()
  const table = page.getByRole('region', { name: 'Scenarios' })
  await expect(table).toContainText('Thompson sampling vs popularity')
  await expect(table).toContainText('A/A')
  await page.getByRole('button', { name: 'Inspect' }).first().click()
  await expect(page.getByRole('img', { name: /confidence sequence/ })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Guardrails' })).toBeVisible()
})

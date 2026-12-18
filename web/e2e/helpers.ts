import type { Page } from '@playwright/test'

/** Click Continue through contact, address and delivery until the Pay button is on screen. */
export async function toPayment(page: Page) {
  const pay = page.getByTestId('pay')
  for (let i = 0; i < 4 && !(await pay.isVisible()); i++) {
    const cont = page.getByTestId('continue')
    await cont.or(pay).first().waitFor({ timeout: 30_000 })
    if (await cont.isVisible()) await cont.click()
  }
  await pay.waitFor({ timeout: 30_000 })
}

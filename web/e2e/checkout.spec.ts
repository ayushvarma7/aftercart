import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

async function scan(page: Page) {
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  const bad = r.violations.filter((v) => v.impact === 'critical' || v.impact === 'serious')
  expect(bad.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual(
    [],
  )
}

async function fresh(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: 'New guest' }).click()
}
const total = async (page: Page) =>
  (await page.getByTestId('sum-total').innerText()).replace(/\s+/g, ' ')

test('cart: steppers, undo, save for later, promo, shipping bar', async ({ page }) => {
  await fresh(page)
  await page.goto('/s/threadline')
  await page.getByTestId('add-tl_100').click()
  await page.goto('/s/threadline/cart')
  const line = page.getByTestId('line-tl_100')
  await expect(line).toBeVisible()
  const before = await page.getByTestId('sum-subtotal').innerText()
  await line.getByRole('button', { name: /Increase/ }).click()
  await expect(page.getByTestId('sum-subtotal')).not.toHaveText(before)
  // invalid promo shows an error, valid one applies
  await page.getByLabel(/promo code/i).fill('NOPE')
  await page.getByRole('button', { name: 'Apply' }).click()
  await expect(page.getByRole('alert').filter({ hasText: 'not valid' })).toBeVisible()
  await page.getByLabel(/promo code/i).fill('welcome10')
  await page.getByRole('button', { name: 'Apply' }).click()
  await expect(page.getByTestId('promo-applied')).toBeVisible()
  await expect(page.getByTestId('sum-promo')).toBeVisible()
  await expect(page.getByTestId('shipping-bar')).toBeVisible()
  // save for later then move back
  await line.getByRole('button', { name: /Save for later/ }).click()
  await expect(page.getByText('Saved for later')).toBeVisible()
  await page.getByRole('button', { name: /Move to cart/ }).click()
  await expect(page.getByTestId('line-tl_100')).toBeVisible()
  // remove with undo
  await page
    .getByTestId('line-tl_100')
    .getByRole('button', { name: /Remove/ })
    .click()
  await expect(page.getByTestId('undo-toast')).toBeVisible()
  await page.getByTestId('undo-toast').getByRole('button', { name: 'Undo' }).click()
  await expect(page.getByTestId('line-tl_100')).toBeVisible()
  await scan(page)
})

test('multi-step checkout: validation, persistence, delivery, declined and verified cards', async ({
  page,
}) => {
  await fresh(page)
  await page.goto('/s/threadline')
  await page.getByTestId('add-tl_100').click()
  await page.goto('/s/threadline/checkout')
  await expect(page.getByTestId('step-heading')).toHaveText('Contact')
  // invalid email blocks the step
  await page.getByLabel('Email', { exact: true }).fill('nope')
  await page.getByTestId('continue').click()
  await expect(page.getByRole('alert').filter({ hasText: 'valid email' })).toBeVisible()
  await page.getByLabel('Email', { exact: true }).fill('a@example.test')
  await page.getByTestId('continue').click()
  await expect(page.getByTestId('step-heading')).toHaveText('Shipping address')
  await expect(page.getByTestId('step-heading')).toBeFocused()
  await scan(page)
  await page.getByTestId('continue').click()
  await expect(page.getByTestId('step-heading')).toHaveText('Delivery method')
  const std = await total(page)
  await page.getByRole('radio', { name: /Express/ }).check()
  await expect.poll(() => total(page)).not.toBe(std)
  // refresh keeps the step and the choices
  await page.reload()
  await expect(page.getByTestId('step-heading')).toHaveText('Delivery method')
  await expect(page.getByRole('radio', { name: /Express/ })).toBeChecked()
  await page.getByTestId('continue').click()
  await expect(page.getByTestId('step-heading')).toHaveText('Payment')
  await scan(page)
  // inline card error
  await page.getByLabel('Card number').fill('1234')
  await page.getByTestId('pay').click()
  await expect(page.getByRole('alert').filter({ hasText: 'does not look right' })).toBeVisible()
  // declined
  await page.getByLabel('Card number').fill('4000000000000002')
  await page.getByTestId('pay').click()
  await expect(page.getByTestId('pay-error')).toContainText('declined')
  // challenge
  await page.getByLabel('Card number').fill('4000000000003220')
  await page.getByTestId('pay').click()
  await expect(page.getByTestId('challenge')).toBeVisible()
  await page.getByLabel('6-digit code').fill('000000')
  await page.getByTestId('verify').click()
  await expect(page.getByRole('alert').filter({ hasText: 'not right' })).toBeVisible()
  await page.getByLabel('6-digit code').fill('123456')
  await page.getByTestId('verify').click()
  await expect(page.getByRole('heading', { name: 'Order confirmed' })).toBeVisible({
    timeout: 30_000,
  })
  await expect(page.getByTestId('delivery-timeline')).toBeVisible()
  await expect(page.getByTestId('order-total')).toBeVisible()
  await page.getByTestId('create-account').click()
  await expect(page.getByText(/Demo account created/)).toBeVisible()
  await page.waitForTimeout(1200) // let the offer card finish fading in
  await scan(page)
})

for (const [store, product, detail] of [
  ['stagepass', 'sp_100', 'event-date'],
  ['farway', 'fw_100', 'trip-dates'],
  ['pantrynow', 'pn_100', ''],
] as const) {
  test(`${store}: vertical details reach the confirmation`, async ({ page }) => {
    await fresh(page)
    await page.goto(`/s/${store}`)
    await page.getByTestId(`add-${product}`).click()
    await page.goto(`/s/${store}/checkout`)
    for (let i = 0; i < 2; i++) await page.getByTestId('continue').click()
    await expect(page.getByTestId('step-heading')).toHaveText('Delivery method')
    if (detail) await expect(page.getByTestId(detail)).toBeVisible()
    await page.getByTestId('continue').click()
    await page.getByTestId('express').first().click()
    await expect(page.getByRole('heading', { name: 'Order confirmed' })).toBeVisible({
      timeout: 30_000,
    })
    await expect(page.getByTestId('vertical-detail').first()).toBeVisible()
  })
}

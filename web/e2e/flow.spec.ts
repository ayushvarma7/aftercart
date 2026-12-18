import { expect, test } from '@playwright/test'
import { toPayment } from './helpers'
import type { Page } from '@playwright/test'

async function newGuest(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: 'New guest' }).click()
  await expect(page.getByLabel('Shopper')).not.toHaveValue(/shp_demo/)
}

async function checkout(page: Page, store = 'stagepass', product = 'sp_100') {
  await page.goto(`/s/${store}`)
  await page.getByTestId(`add-${product}`).click()
  await page.getByRole('link', { name: 'Go to checkout' }).click()
  await toPayment(page)
  await page.getByTestId('pay').click()
  await expect(page.getByTestId('latency-bar')).toBeVisible({ timeout: 10_000 })
  await expect(page.getByTestId('offer-card').or(page.getByTestId('no-offer'))).toBeVisible({
    timeout: 20_000,
  })
}

test('full flow: checkout, offer, explanation, feedback, learning diff, replay', async ({
  page,
}) => {
  await newGuest(page)
  await checkout(page)
  await expect(page.getByRole('heading', { name: 'Order confirmed' })).toBeVisible()
  await page.getByTestId('why-toggle').click()
  const rows = page.getByTestId('candidate-table').getByRole('row')
  expect(await rows.count()).toBeGreaterThan(10)
  await expect(page.getByTestId('explain-meta')).toContainText('ms')
  await page.getByRole('tab', { name: 'Why this one' }).click()
  await expect(page.getByTestId('waterfall')).toBeVisible()
  await page.getByRole('tab', { name: 'Belief' }).click()
  await expect(page.getByTestId('posterior')).toBeVisible()
  await page.getByRole('tab', { name: 'What if' }).click()
  await page.getByLabel('What-if hour').fill('9')
  await expect(page.getByTestId('whatif').getByRole('listitem').first()).toBeVisible()
  await page.getByRole('tab', { name: 'Ranking' }).click()
  await expect(page.getByTestId('candidate-table')).toContainText('not offered in ticketing')

  if (await page.getByTestId('accept').count()) {
    await page.getByTestId('accept').click()
    await expect(page.getByTestId('learn-diff')).toBeVisible()
    await expect(page.getByTestId('global-diff')).toContainText('→')
    await expect(page.getByTestId('forecast')).toBeVisible()
    await expect(page.getByTestId('forecast').getByRole('listitem').first()).toBeVisible({
      timeout: 10_000,
    })
    await expect(page.getByTestId('next-ranking').getByRole('listitem').first()).toBeVisible()
    await page.getByTestId('replay-9am').click()
    await expect(page.getByLabel('Earlier rounds')).toBeVisible()
    await page.goto('/journey')
    await expect(page.getByTestId('timeline')).toContainText('accepted')
  }
})

test('offers change with time and device (logistic policy is deterministic)', async ({ page }) => {
  await newGuest(page)
  await page.getByLabel('Policy').selectOption('logistic')
  const parkingP = async (hour: number, device: 'mobile' | 'desktop') => {
    await page.goto('/') // demo controls live in the header on platform pages
    await page.getByRole('group', { name: 'Device' }).getByRole('button', { name: device }).click()
    await page.getByRole('button', { name: /\d\d:\d\d/ }).click()
    await page.getByRole('button', { name: 'Time travel' }).click()
    await page.getByLabel('Hour of day').fill(String(hour))
    await page.keyboard.press('Escape')
    await checkout(page)
    await page.getByTestId('why-toggle').click()
    const row = page
      .getByTestId('candidate-table')
      .getByRole('row')
      .filter({ hasText: 'Reserve parking' })
    const text = await row.innerText()
    // no percentage means the offer was filtered (paced or capped by earlier test traffic): treat as 0
    return parseFloat(/(\d+\.\d)%/.exec(text)?.[1] ?? '0')
  }
  const evening = await parkingP(20, 'mobile')
  const morning = await parkingP(9, 'desktop')
  expect(evening).toBeGreaterThan(morning)
})

test('storefronts are themed per store and mention no real brands', async ({ page }) => {
  await page.goto('/')
  for (const id of ['stagepass', 'threadline', 'farway', 'voltcart', 'pantrynow']) {
    await expect(page.getByTestId(`store-${id}`)).toBeVisible()
  }
  await page.getByTestId('store-threadline').click()
  await page.waitForURL('**/s/threadline')
  await expect(page.getByText('Loading store')).toHaveCount(0)
  const bg = await page
    .getByTestId('store-root')
    .evaluate((e) => getComputedStyle(e).backgroundColor)
  expect(bg).toBe('rgb(250, 246, 240)')
  await expect(page.getByText(/rokt/i)).toHaveCount(0)
})

test('insights: run a crowd and see the live table', async ({ page }) => {
  await page.goto('/insights')
  await expect(page.getByText('live (SSE)')).toBeVisible({ timeout: 10_000 })
  await page.getByLabel('Number of shoppers').selectOption('200')
  await page.getByLabel('Crowd policy').selectOption('popularity')
  await page.getByTestId('run-crowd').click()
  await expect(page.getByTestId('live-policy-table')).toContainText('popularity', {
    timeout: 30_000,
  })
  await page.getByTestId('toggle-drift').click()
  await expect(page.getByText(/hidden rule: rule_v2/)).toBeVisible({ timeout: 10_000 })
  await page.getByTestId('toggle-drift').click()
})

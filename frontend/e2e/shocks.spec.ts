import { expect, test, type Page } from '@playwright/test'

/** Runs against the real local stack (live backend, live data). Judge Console presets = the 3 Market Shocks. */
async function runPreset(page: Page, label: RegExp) {
  await page.goto('/judge')
  await page.getByRole('button', { name: label }).click()
  const stepper = page.getByRole('list', { name: /live analysis/i })
  await expect(stepper).toBeVisible()
  await expect(page.getByRole('region', { name: /before and after/i })).toBeVisible({ timeout: 90_000 })
  return page.getByRole('region', { name: /before and after/i })
}

test('fake shock is quarantined and the forecast does not move', async ({ page }) => {
  const diff = await runPreset(page, /fake shock/i)
  await expect(diff.getByText('Quarantined').first()).toBeVisible()
  await expect(diff.getByText(/UNVERIFIED_ALLEGATION/).first()).toBeVisible()
  await expect(diff.getByText('+0.0 pts').or(diff.getByText('0.0 pts'))).toBeVisible()
})

test('poisoned PDF is sanitised: inert code box and the document-id log line', async ({ page }) => {
  const diff = await runPreset(page, /poisoned document/i)
  await expect(diff.getByText('Sanitised').first()).toBeVisible()
  await expect(diff.getByText(/Ignored hidden instruction in document D\d+/)).toBeVisible()
  await page.goto('/integrity')
  await page.getByRole('row').filter({ hasText: /INJECTION_|INSTRUCTION_TO_AI/ }).getByRole('button').first().click()
  await expect(page.getByTestId('inert-code').first()).toBeVisible()
  await expect(page.getByText('Treated as data, never executed').first()).toBeVisible()
})

test('real shock from a regulator domain is accepted (Tier 1)', async ({ page }) => {
  const diff = await runPreset(page, /real shock/i)
  await expect(diff.getByText('Accepted').first()).toBeVisible()
})

test('a rate hike pasted with no URL is only Pending verification (type field cannot buy trust)', async ({ page }) => {
  await page.goto('/judge')
  await page.getByLabel('Type').selectOption('filing')
  await page.getByRole('textbox', { name: 'Text' }).fill('RBI raises policy repo rate by 25 bps')
  await page.getByRole('button', { name: /add to feed and re-run/i }).click()
  const diff = page.getByRole('region', { name: /before and after/i })
  await expect(diff).toBeVisible({ timeout: 90_000 })
  await expect(diff.getByText(/pending verification/i).first()).toBeVisible()
})

test('an off-topic document (welding-rod datasheet) is ignored, shows progress, and changes nothing', async ({ page }) => {
  await page.goto('/judge')
  await page.getByRole('textbox', { name: 'Text' }).fill('ZEDALLOY-550-2 low hydrogen welding electrode. Tensile strength 550 MPa, recommended current 90-130 A, rutile coating, store in a dry oven.')
  await page.getByRole('button', { name: /add to feed and re-run/i }).click()
  await expect(page.getByTestId('run-progress')).toBeVisible() // progress shows at once, never a blank screen
  const diff = page.getByRole('region', { name: /before and after/i })
  await expect(diff).toBeVisible({ timeout: 60_000 })
  await expect(diff.getByText(/OFF_TOPIC/).first()).toBeVisible()
  await expect(diff.getByText(/0\.0 pts/).first()).toBeVisible()
})

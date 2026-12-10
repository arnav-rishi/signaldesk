import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

const PAGES = ['/', '/debate', '/evidence', '/integrity', '/portfolio', '/judge', '/calibration']

for (const path of PAGES) {
  for (const lang of ['English', 'हिन्दी']) {
    test(`axe: zero violations on ${path} (${lang})`, async ({ page }) => {
      await page.goto(path)
      await page.getByRole('button', { name: lang }).click()
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(800)
      const res = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
      expect(res.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
    })
  }
}

for (const path of PAGES) {
  test(`axe: zero violations on ${path} (LIGHT theme)`, async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('sd-theme', 'light'))
    await page.goto(path)
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(800)
    const res = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
    expect(res.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
  })
}

test('the theme button switches the whole page and the choice survives a reload', async ({ page }) => {
  await page.addInitScript(() => { if (!sessionStorage.getItem('seeded')) { localStorage.setItem('sd-theme', 'dark'); sessionStorage.setItem('seeded', '1') } })
  await page.goto('/')
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.getByRole('button', { name: /switch to light theme/i }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  await expect(page.getByRole('button', { name: /switch to dark theme/i })).toBeVisible()
})

test('skip link and landmarks exist', async ({ page }) => {
  await page.goto('/')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: /skip to main content/i })).toBeFocused()
  await expect(page.getByRole('main')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Primary' })).toBeVisible()
  await expect(page.getByRole('contentinfo')).toContainText('Not investment advice')
  await expect(page.getByRole('contentinfo').getByRole('link', { name: /gnani\.ai/i })).toHaveAttribute('href', 'https://www.gnani.ai')
})

test('mobile 390px: no horizontal scroll on every page', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  for (const p of PAGES) {
    await page.goto(p)
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(800) // let charts finish measuring
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    expect(overflow, `horizontal overflow on ${p}`).toBeLessThanOrEqual(1)
  }
})

test('a slow server never shows a blank or stale page: splash, top bar and a staged progress bar', async ({ page }) => {
  await page.route('**/companies/HDFCBANK/forecast', async (route) => { await new Promise((r) => setTimeout(r, 4500)); await route.continue() })
  await page.goto('/')
  await expect(page.getByRole('progressbar').first()).toBeVisible()      // staged loading state, with its own progress bar
  await expect(page.getByText('Loading the latest signal…').first()).toBeVisible()
  await expect(page.getByText(/likely to beat NIFTY 50/)).toBeVisible({ timeout: 20_000 })
  await expect(page.getByRole('progressbar')).toHaveCount(0)              // and it all disappears once data is in
})

test('Listen plays the real Gnani.ai voice and credits it (falls back to the browser voice if the service is down)', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: /explain simply/i }).click()
  await page.getByRole('button', { name: /^listen$/i }).click()
  await expect(page.getByRole('link', { name: /powered by gnani\.ai/i })).toBeVisible({ timeout: 40_000 })
  await expect(page.getByRole('button', { name: /^stop$/i })).toBeVisible()
})

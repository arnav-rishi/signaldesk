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

test('skip link and landmarks exist', async ({ page }) => {
  await page.goto('/')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: /skip to main content/i })).toBeFocused()
  await expect(page.getByRole('main')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Primary' })).toBeVisible()
  await expect(page.getByRole('contentinfo')).toContainText('Not investment advice')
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

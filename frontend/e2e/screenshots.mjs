// Captures the six submission screenshots (+ mobile) from the running live stack: node e2e/screenshots.mjs
import { chromium } from '@playwright/test'

const base = process.env.E2E_BASE_URL ?? 'http://localhost:5173'
const out = process.env.SHOTS_DIR ?? '../docs/screenshots'
const pages = [['desk', '/'], ['debate', '/debate'], ['evidence', '/evidence'], ['integrity', '/integrity'], ['portfolio', '/portfolio'], ['judge-console', '/judge'], ['calibration', '/calibration']]
const browser = await chromium.launch()
for (const [vp, size] of [['desktop', { width: 1440, height: 900 }], ['mobile', { width: 390, height: 844 }]]) {
  const ctx = await browser.newContext({ viewport: size })
  const page = await ctx.newPage()
  for (const [name, path] of pages) {
    await page.goto(base + path)
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(1200)
    await page.screenshot({ path: `${out}/${vp}-${name}.png`, fullPage: vp === 'desktop' })
    console.log('saved', vp, name)
  }
  await ctx.close()
}
await browser.close()

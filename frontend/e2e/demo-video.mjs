// Records the ~2 minute demo (plan section 10) against the LIVE local stack: node e2e/demo-video.mjs
import { chromium } from '@playwright/test'
import { mkdirSync, readdirSync, renameSync } from 'node:fs'

const base = process.env.E2E_BASE_URL ?? 'http://localhost:5173'
const out = '../docs/demo'
mkdirSync(out, { recursive: true })
const browser = await chromium.launch()
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, recordVideo: { dir: out, size: { width: 1440, height: 900 } } })
const page = await ctx.newPage()
const pause = (ms) => page.waitForTimeout(ms)
const preset = async (name) => {
  await page.goto(base + '/judge'); await pause(1200)
  await page.getByRole('button', { name }).click()
  await page.getByRole('region', { name: /before and after/i }).waitFor({ timeout: 120000 })
  await pause(4500)
}
// 0:00 Desk: forecast, interval, verification badge, a citation chip opening the exact passage
await page.goto(base + '/'); await pause(3500)
await page.getByRole('button', { name: /D\d+-\d+/ }).first().click(); await pause(4500)
await page.keyboard.press('Escape'); await pause(800)
// 0:15 Poisoned document, 0:45 fake shock, 1:10 real shock (Judge Console)
await preset(/poisoned document/i)
await page.goto(base + '/integrity'); await pause(1000)
await page.getByRole('button', { name: /D\d+/ }).first().click(); await pause(4000)
await preset(/fake shock/i)
await preset(/real shock/i)
// 1:40 Portfolio inside every limit, Hindi, Listen, disclaimer
await page.goto(base + '/portfolio'); await pause(4000)
await page.getByRole('button', { name: 'हिन्दी' }).click(); await pause(1500)
await page.goto(base + '/'); await pause(1500)
await page.getByRole('button', { name: /आसान भाषा/ }).click(); await pause(1500)
await page.getByRole('button', { name: /सुनें/ }).click().catch(() => {}); await pause(4000)
await page.keyboard.press('Escape'); await page.mouse.wheel(0, 3000); await pause(3500)
const video = page.video()
await ctx.close(); await browser.close()
const path = await video.path()
renameSync(path, `${out}/signaldesk-demo.webm`)
console.log('saved', `${out}/signaldesk-demo.webm`, readdirSync(out))

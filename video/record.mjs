// Records the demo scenes against the LIVE local stack, cued to the narration durations. Writes work/raw/*.webm + work/marks.json.
import { chromium } from '../frontend/node_modules/@playwright/test/index.mjs'
import { mkdirSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '..')
const work = path.join(root, 'video/work')
const D = JSON.parse(readFileSync(path.join(work, 'durations.json'), 'utf8'))
const base = process.env.E2E_BASE_URL ?? 'http://localhost:5173'
rmSync(path.join(work, 'raw'), { recursive: true, force: true }); mkdirSync(path.join(work, 'raw'), { recursive: true })

const browser = await chromium.launch()
const ctx = await browser.newContext({ viewport: { width: 1600, height: 900 }, recordVideo: { dir: path.join(work, 'raw'), size: { width: 1600, height: 900 } } })
await ctx.addInitScript(() => {
  localStorage.setItem('sd-theme', 'dark'); localStorage.setItem('sd-help-seen', '1'); localStorage.setItem('sd-lang', 'en'); localStorage.setItem('sd-mode', 'beginner')
  localStorage.removeItem('sd-help-big'); localStorage.removeItem('sd-help-q')
  const style = document.createElement('style')
  style.textContent = `#sd-cur{position:fixed;z-index:2147483647;left:0;top:0;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;background:rgba(255,255,255,.92);border:3px solid #34D399;box-shadow:0 0 0 6px rgba(52,211,153,.25),0 4px 14px rgba(0,0,0,.5);pointer-events:none;transition:transform .12s}
  #sd-cur.down{transform:scale(.7)} .sd-rip{position:fixed;z-index:2147483646;width:20px;height:20px;margin:-10px 0 0 -10px;border-radius:50%;border:3px solid #34D399;pointer-events:none;animation:sdr .6s ease-out forwards}@keyframes sdr{to{transform:scale(4);opacity:0}}`
  const boot = () => {
    document.head.appendChild(style)
    const c = document.createElement('div'); c.id = 'sd-cur'; c.style.left = '800px'; c.style.top = '450px'; document.body.appendChild(c)
    addEventListener('mousemove', (e) => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px' }, true)
    addEventListener('mousedown', (e) => { c.classList.add('down'); const r = document.createElement('div'); r.className = 'sd-rip'; r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px'; document.body.appendChild(r); setTimeout(() => r.remove(), 700) }, true)
    addEventListener('mouseup', () => c.classList.remove('down'), true)
  }
  if (document.body) boot(); else addEventListener('DOMContentLoaded', boot)
})
const page = await ctx.newPage()
const t0 = Date.now()
const now = () => (Date.now() - t0) / 1000
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const marks = { scenes: {}, callouts: [], hindiPlay: null }

async function scene(id, tail, fn) {
  const s = now(); marks.scenes[id] = { start: s }
  const c = {
    at: (sec) => sleep(Math.max(0, (s + sec - now()) * 1000)),
    call: (text, dur = 3.4) => marks.callouts.push({ scene: id, t: now() - s, text, dur }),
  }
  await fn(c)
  const rest = s + D[id] + tail - now()
  if (rest > 0) await sleep(rest * 1000)
  marks.scenes[id].end = now()
  console.log(`${id}: ${(marks.scenes[id].end - s).toFixed(1)}s (narration ${D[id]}s)`)
}
async function glide(loc) {
  await loc.scrollIntoViewIfNeeded()
  const b = await loc.boundingBox()
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 28 }); await sleep(260)
}
const tap = async (loc) => { await glide(loc); await loc.click() }
const nav = (name) => page.locator('nav[aria-label="Primary"] a', { hasText: name }).first()
const scrollBy = (dy) => page.mouse.wheel(0, dy)
const result = () => page.getByRole('region', { name: /before and after/i })

// ---------- 01 DESK
await scene('desk', 1.0, async (c) => {
  await page.goto(base + '/')
  await page.getByText(/likely to beat NIFTY 50/).waitFor({ timeout: 30000 })
  await c.at(4.2); await glide(page.getByText('Live price')); c.call('Live NSE price, refreshed every minute')
  await c.at(8.0); await glide(page.getByRole('img', { name: /80% interval/ }).first()); c.call('Probability computed by code, never by an AI')
  await c.at(11.6); await tap(page.locator('main').getByRole('button', { name: /D\d+-\d+/ }).first())
  c.call('Tap a chip: the exact source passage, highlighted')
  await c.at(15.2); await page.keyboard.press('Escape')
})
// ---------- 02 POISONED PDF
await scene('poison', 1.2, async (c) => {
  await tap(nav('Judge'))
  await c.at(3.6); await tap(page.getByRole('button', { name: /poisoned document/i }))
  await result().waitFor({ timeout: 90000 }); c.call('Hidden white 1-pt instruction found', 3.6)
  await c.at(8.4); await tap(nav('Integrity'))
  await c.at(10.4); await tap(page.getByRole('row').filter({ hasText: /INJECTION_|INSTRUCTION_TO_AI/ }).getByRole('button').first())
  await page.getByTestId('inert-code').first().waitFor(); c.call('Treated as data, never executed', 3.6)
})
// ---------- 03 FAKE RUMOUR
await scene('fake', 1.2, async (c) => {
  await tap(nav('Judge'))
  await c.at(2.6); await tap(page.getByRole('button', { name: /fake shock/i }))
  await result().waitFor({ timeout: 90000 }); c.call('No filing, no trusted source: quarantined', 3.4)
  await c.at(7.4); await scrollBy(420); c.call('Forecast unchanged: 0.0 pts', 3.4)
})
// ---------- 04 REAL SHOCK (the live LLM debate can take a minute when uncached: build.py speeds that stretch up)
await scene('real', 0, async (c) => {
  await tap(nav('Judge'))
  await c.at(3.0); await tap(page.getByRole('button', { name: /real shock/i }))
  const click = now() - marks.scenes.real.start
  await result().waitFor({ timeout: 180000 })
  const tr = now(); marks.realWait = { click, result: tr - marks.scenes.real.start }
  const after = (sec) => sleep(Math.max(0, (tr + sec - now()) * 1000))
  c.call('RBI domain = Tier 1: accepted', 3.6)
  await after(4.6); c.call('Forecast moves: capped, with cited reasons', 4.4)
  await after(8.4); await scrollBy(380)
  await after(13.0)
})
// ---------- 05 DEBATE
await scene('debate', 1.0, async (c) => {
  await tap(nav('Debate'))
  await page.getByRole('tab', { name: 'Opening' }).waitFor()
  await c.at(2.0); c.call('Every argument cites verified claims', 3.2)
  await c.at(4.6); await tap(page.getByRole('tab', { name: 'Rebuttal' }))
  await c.at(6.6); await scrollBy(700)
})
// ---------- 06 PORTFOLIO
await scene('portfolio', 1.0, async (c) => {
  await tap(nav('Portfolio'))
  await page.getByText('Largest position').first().waitFor()
  await c.at(3.0); await scrollBy(420); c.call('Every limit enforced by code', 3.4)
  await c.at(7.0); await scrollBy(560); c.call('Four stress tests', 3.0)
  await c.at(10.4); await scrollBy(-1200); await tap(page.getByRole('button', { name: /run risk check/i })); c.call('Paper trade: no real money', 2.8)
})
// ---------- 07 HINDI + GNANI VOICE
const HINDI_CLIP = 9.6
await scene('hindi', 1.0 + HINDI_CLIP, async (c) => {
  await tap(nav('Desk'))
  await page.getByText(/likely to beat NIFTY 50/).waitFor()
  await c.at(1.6); await tap(page.getByRole('button', { name: 'हिन्दी' }))
  await c.at(3.6); await tap(page.locator('summary').first()); c.call('Headline, reasons and facts follow in Hindi', 3.6)
  await c.at(6.4); await scrollBy(-1400); await tap(page.getByRole('button', { name: /आसान भाषा/ }))
  await c.at(8.4); await tap(page.getByRole('button', { name: /^सुनें$/ }))
  await page.getByText(/Gnani\.ai/).waitFor({ timeout: 40000 })
  marks.hindiPlay = now(); c.call('Voice by Gnani.ai', 4.0)
})
// ---------- 08 SIGI + LIGHT THEME
await scene('guide', 1.0, async (c) => {
  await page.keyboard.press('Escape')
  await tap(page.getByRole('button', { name: 'English' }))
  await c.at(1.0); await tap(page.getByRole('button', { name: /open help from sigi/i }))
  await c.at(2.2); await tap(page.getByRole('button', { name: 'Show me around' })); c.call('Sigi: a guide that can run tests for you', 3.2)
  await c.at(4.6); await page.keyboard.press('Escape')
  await c.at(5.4); await tap(page.getByRole('button', { name: /switch to light theme/i })); c.call('Light and dark themes', 2.4)
})

await sleep(500)
marks.total = now()
const vid = page.video()
await ctx.close(); await browser.close()
renameSync(await vid.path(), path.join(work, 'raw/screen.webm'))
writeFileSync(path.join(work, 'marks.json'), JSON.stringify(marks, null, 1))
console.log('recorded', marks.total.toFixed(1), 's')

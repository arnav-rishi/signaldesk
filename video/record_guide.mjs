// Records ONLY the Sigi scene (typing a question, the guided tour, running a test via the bot, then the light theme).
import { chromium } from '../frontend/node_modules/@playwright/test/index.mjs'
import { mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import path from 'node:path'
const root = path.resolve(import.meta.dirname, '..'); const work = path.join(root, 'video/work')
const D = JSON.parse(readFileSync(path.join(work, 'durations.json'), 'utf8')).guide
const base = process.env.E2E_BASE_URL ?? 'http://localhost:5173'
rmSync(path.join(work, 'rawg'), { recursive: true, force: true }); mkdirSync(path.join(work, 'rawg'), { recursive: true })
const browser = await chromium.launch()
const ctx = await browser.newContext({ viewport: { width: 1600, height: 900 }, recordVideo: { dir: path.join(work, 'rawg'), size: { width: 1600, height: 900 } } })
await ctx.addInitScript(() => {
  localStorage.setItem('sd-theme', 'dark'); localStorage.setItem('sd-help-seen', '1'); localStorage.setItem('sd-lang', 'en'); localStorage.setItem('sd-mode', 'beginner')
  localStorage.removeItem('sd-help-big'); localStorage.removeItem('sd-help-q')
  const style = document.createElement('style')
  style.textContent = `#sd-cur{position:fixed;z-index:2147483647;left:0;top:0;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;background:rgba(255,255,255,.92);border:3px solid #34D399;box-shadow:0 0 0 6px rgba(52,211,153,.25),0 4px 14px rgba(0,0,0,.5);pointer-events:none;transition:transform .12s}#sd-cur.down{transform:scale(.7)}.sd-rip{position:fixed;z-index:2147483646;width:20px;height:20px;margin:-10px 0 0 -10px;border-radius:50%;border:3px solid #34D399;pointer-events:none;animation:sdr .6s ease-out forwards}@keyframes sdr{to{transform:scale(4);opacity:0}}`
  const boot = () => { document.head.appendChild(style); const c = document.createElement('div'); c.id = 'sd-cur'; c.style.left = '800px'; c.style.top = '450px'; document.body.appendChild(c)
    addEventListener('mousemove', (e) => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px' }, true)
    addEventListener('mousedown', (e) => { c.classList.add('down'); const r = document.createElement('div'); r.className = 'sd-rip'; r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px'; document.body.appendChild(r); setTimeout(() => r.remove(), 700) }, true)
    addEventListener('mouseup', () => c.classList.remove('down'), true) }
  if (document.body) boot(); else addEventListener('DOMContentLoaded', boot)
})
const page = await ctx.newPage(); const t0 = Date.now(); const now = () => (Date.now() - t0) / 1000
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const marks = { callouts: [] }; const call = (text, dur = 3.4) => marks.callouts.push({ scene: 'guide', t: now(), text, dur })
const at = (sec) => sleep(Math.max(0, (sec - now()) * 1000))
async function glide(loc) { await loc.scrollIntoViewIfNeeded(); const b = await loc.boundingBox(); await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 26 }); await sleep(240) }
const tap = async (loc) => { await glide(loc); await loc.click() }
const ask = async (q) => { const box = page.getByRole('textbox', { name: /ask sigi/i }); await tap(box); await page.keyboard.type(q, { delay: 65 }); await sleep(250); await page.keyboard.press('Enter') }

await page.goto(base + '/'); await page.getByText(/likely to beat NIFTY 50/).waitFor({ timeout: 30000 })
marks.start = now()
const s0 = now()
await at(s0 + 0.8); await tap(page.getByRole('button', { name: /open help from sigi/i })); call('Meet Sigi: a guide in English and Hindi', 3.2)
await at(s0 + 3.4); await ask('what is tier 1?'); call('Ask anything, get plain-word answers', 3.4)
await at(s0 + 8.2); await tap(page.getByRole('button', { name: 'Show me around' })); call('A guided tour across every page', 3.4)
await at(s0 + 9.8); await tap(page.getByRole('button', { name: /next/i }))
await at(s0 + 11.2); await tap(page.getByRole('button', { name: /next/i }))
await at(s0 + 12.4); await ask('test the fake rumour')
await at(s0 + 14.6); await tap(page.getByRole('button', { name: 'Run the fake rumour for me' })); call('Sigi runs the fake-rumour test for you', 3.4)
await page.getByRole('region', { name: /before and after/i }).waitFor({ timeout: 60000 })
await at(s0 + 16.0); await tap(page.getByRole('button', { name: 'Hide questions' })).catch(() => {})
await at(s0 + 17.0); await page.keyboard.press('Escape')
await at(s0 + 17.9); await tap(page.getByRole('button', { name: /switch to light theme/i })); call('Light and dark themes', 2.4)
await at(s0 + Math.max(D + 1.2, 21.0))
marks.end = now()
const vid = page.video(); await ctx.close(); await browser.close()
renameSync(await vid.path(), path.join(work, 'rawg/guide.webm'))
writeFileSync(path.join(work, 'marks_guide.json'), JSON.stringify({ ...marks, len: marks.end - marks.start }, null, 1))
console.log('guide scene', (marks.end - marks.start).toFixed(1), 's, narration', D)

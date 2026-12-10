// Captures the Devfolio media pack from the DEPLOYED site: node e2e/devfolio.mjs
import { chromium } from '@playwright/test'
const base = process.env.E2E_BASE_URL ?? 'https://signaldesk-blond.vercel.app'
const out = '../docs/devfolio'
const b = await chromium.launch()
const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1.5 })
await ctx.addInitScript(() => { localStorage.setItem('sd-theme', 'dark'); localStorage.setItem('sd-help-seen', '1'); localStorage.setItem('sd-lang', 'en') })
const p = await ctx.newPage()
const settle = async (ms = 1800) => { await p.waitForLoadState('networkidle'); await p.waitForTimeout(ms) }
const shot = async (name) => { await p.screenshot({ path: `${out}/${name}.png` }); console.log('saved', name) }

await p.goto(base + '/'); await p.getByText(/likely to beat NIFTY 50/).waitFor({ timeout: 60000 }); await settle(); await shot('01-desk')
await p.goto(base + '/debate'); await p.getByRole('tab', { name: 'Opening' }).waitFor({ timeout: 60000 }); await settle(); await shot('02-debate')
await p.goto(base + '/evidence'); await p.getByRole('table').first().waitFor({ timeout: 60000 }); await settle()
await p.locator('table button').first().click(); await p.waitForTimeout(800); await shot('03-evidence')
await p.goto(base + '/integrity'); await p.getByRole('table').first().waitFor({ timeout: 60000 }); await settle()
await p.getByRole('row').filter({ hasText: /INJECTION_|INSTRUCTION_TO_AI/ }).getByRole('button').first().click(); await p.waitForTimeout(800); await shot('04-integrity')
await p.goto(base + '/portfolio'); await p.getByText('Largest position').first().waitFor({ timeout: 60000 }); await settle(); await shot('05-portfolio')
await p.goto(base + '/judge'); await settle(1200)
await p.getByRole('button', { name: /fake shock/i }).click()
await p.getByRole('region', { name: /before and after/i }).waitFor({ timeout: 120000 }); await p.waitForTimeout(1500)
await p.getByRole('region', { name: /before and after/i }).scrollIntoViewIfNeeded(); await p.mouse.wheel(0, -120); await p.waitForTimeout(500); await shot('06-judge-console')
await p.goto(base + '/'); await p.getByText(/likely to beat NIFTY 50/).waitFor({ timeout: 60000 }); await settle(800)
await p.getByRole('button', { name: 'हिन्दी' }).click(); await settle(1200)
await p.locator('summary').first().click(); await p.mouse.wheel(0, 380); await p.waitForTimeout(700); await shot('07-hindi')
await p.getByRole('button', { name: 'English' }).click(); await p.mouse.wheel(0, -2000)
await p.getByRole('button', { name: /switch to light theme/i }).click(); await p.waitForTimeout(500)
await p.getByRole('button', { name: /open help from sigi/i }).click(); await p.getByRole('button', { name: 'What do Tier 1 to 4 mean?' }).click(); await p.waitForTimeout(700); await shot('08-sigi-light-theme')

const lp = await b.newPage({ viewport: { width: 512, height: 512 } })
await lp.setContent(`<body style="margin:0;background:#050505;display:grid;place-items:center;height:512px"><svg viewBox="0 0 32 32" width="360" height="360"><rect width="32" height="32" rx="8" fill="#0D0D0D" stroke="rgba(255,255,255,.25)" stroke-width=".4"/><path d="M5 21 L11 14 L16 18 L22 9 L27 12" fill="none" stroke="#34D399" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><circle cx="22" cy="9" r="2.4" fill="#F5F5F5"/></svg></body>`)
await lp.screenshot({ path: `${out}/logo-512.png` }); console.log('saved logo')
await b.close()

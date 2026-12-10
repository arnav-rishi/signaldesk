// Generates the PNG icons and the social-share image into public/: node scripts/make-icons.mjs
import { chromium } from '@playwright/test'
import { pathToFileURL } from 'node:url'
import { mkdtempSync, writeFileSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const pub = path.resolve(import.meta.dirname, '../public')
const font = (pkg, file) => pathToFileURL(path.resolve(import.meta.dirname, '../node_modules/@fontsource-variable', pkg, 'files', file)).href
const LOGO = (px) => `<svg viewBox="0 0 32 32" width="${px}" height="${px}"><rect width="32" height="32" rx="8" fill="#0D0D0D"/><path d="M5 21 L11 14 L16 18 L22 9 L27 12" fill="none" stroke="#34D399" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><circle cx="22" cy="9" r="2.4" fill="#F5F5F5"/></svg>`
const icon = (size, pad) => `<body style="margin:0;background:transparent"><div style="width:${size}px;height:${size}px;display:grid;place-items:center">${LOGO(size - pad * 2)}</div></body>`
const solid = (size) => `<body style="margin:0;background:#050505"><div style="width:${size}px;height:${size}px;display:grid;place-items:center">${LOGO(Math.round(size * 0.78))}</div></body>`
const OG = `<html><head><style>
@font-face{font-family:'Outfit';src:url('${font('outfit', 'outfit-latin-wght-normal.woff2')}');font-weight:100 900}
@font-face{font-family:'Inter';src:url('${font('inter', 'inter-latin-wght-normal.woff2')}');font-weight:100 900}
html,body{margin:0;width:1200px;height:630px;background:#050505;color:#F5F5F5;font-family:Inter,sans-serif}
.bg{position:absolute;inset:0;background:radial-gradient(ellipse 60% 70% at 25% 40%,rgba(52,211,153,.18),transparent 70%),radial-gradient(ellipse 40% 40% at 90% 95%,rgba(96,165,250,.12),transparent 70%)}
.c{position:absolute;inset:0;padding:70px 80px;display:flex;flex-direction:column;justify-content:center;gap:26px}
.row{display:flex;align-items:center;gap:26px} h1{font:700 92px/1 Outfit;margin:0;letter-spacing:-.02em}
h2{font:600 44px/1.15 Outfit;margin:0;color:#c9c9c9} .g{color:#34D399} p{margin:0;font-size:26px;color:#9A9A9A}
.pill{display:inline-block;font:600 24px Inter;padding:10px 22px;border-radius:99px;border:2px solid rgba(52,211,153,.6);background:rgba(52,211,153,.1);color:#34D399;margin-right:12px}
</style></head><body><div class="bg"></div><div class="c">
<div class="row">${LOGO(120)}<h1>SignalDesk</h1></div>
<h2>An AI research desk for first-time investors<br><span class="g">that cannot be fooled.</span></h2>
<div><span class="pill">Right</span><span class="pill">Sourced</span><span class="pill">Hard to fool</span></div>
<p>Live NSE data · cited claims · Hindi voice by Gnani.ai · paper trades only</p></div></body></html>`

const b = await chromium.launch()
const shot = async (html, w, h, name, transparent = false) => {
  const p = await b.newPage({ viewport: { width: w, height: h } })
  const f = path.join(mkdtempSync(path.join(os.tmpdir(), 'sd-icon-')), 'page.html')  // a real file, so local font files can load
  writeFileSync(f, html); await p.goto(pathToFileURL(f).href); await p.waitForTimeout(600)
  await p.screenshot({ path: path.join(pub, name), omitBackground: transparent }); await p.close(); console.log('wrote', name)
}
await shot(icon(32, 0), 32, 32, 'favicon-32.png', true)
await shot(icon(48, 0), 48, 48, 'favicon-48.png', true)
await shot(solid(180), 180, 180, 'apple-touch-icon.png')
await shot(solid(192), 192, 192, 'icon-192.png')
await shot(solid(512), 512, 512, 'icon-512.png')
await shot(OG, 1200, 630, 'og-image.png')
await b.close()

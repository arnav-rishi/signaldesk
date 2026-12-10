// Renders the hook and end title cards as 1920x1080 PNGs (HTML + the app's real fonts), for ffmpeg to animate.
import { chromium } from '../frontend/node_modules/@playwright/test/index.mjs'
import { mkdirSync, writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '..')
const font = (pkg, file) => pathToFileURL(path.join(root, 'frontend/node_modules/@fontsource-variable', pkg, 'files', file)).href
const FONTS = `
@font-face{font-family:'Outfit';src:url('${font('outfit', 'outfit-latin-wght-normal.woff2')}');font-weight:100 900}
@font-face{font-family:'Inter';src:url('${font('inter', 'inter-latin-wght-normal.woff2')}');font-weight:100 900}
@font-face{font-family:'JB';src:url('${font('jetbrains-mono', 'jetbrains-mono-latin-wght-normal.woff2')}');font-weight:100 900}`

const SIGI = `<svg viewBox="0 0 64 64" width="220" height="220"><path d="M32 14 V8" stroke="#34D399" stroke-width="2.5" stroke-linecap="round"/><path d="M22 6 q3 -5 6 0 t6 0 t6 0" fill="none" stroke="#34D399" stroke-width="2.2" stroke-linecap="round"/><rect x="10" y="14" width="44" height="38" rx="16" fill="#141414" stroke="rgba(255,255,255,.35)" stroke-width="1.5"/><rect x="16" y="22" width="32" height="22" rx="10" fill="#050505"/><circle cx="25" cy="32" r="4.4" fill="#F5F5F5"/><circle cx="39" cy="32" r="4.4" fill="#F5F5F5"/><circle cx="25.5" cy="32.4" r="2" fill="#050505"/><circle cx="39.5" cy="32.4" r="2" fill="#050505"/><path d="M26 39 q6 7 12 0" fill="none" stroke="#34D399" stroke-width="2.2" stroke-linecap="round"/><circle cx="17.5" cy="38" r="2.2" fill="#F87171" opacity=".35"/><circle cx="46.5" cy="38" r="2.2" fill="#F87171" opacity=".35"/><path d="M54 30 q6 -4 6 -10" fill="none" stroke="#F5F5F5" stroke-width="2.6" stroke-linecap="round"/></svg>`
const LOGO = `<svg viewBox="0 0 32 32" width="120" height="120"><rect width="32" height="32" rx="8" fill="#0D0D0D" stroke="rgba(255,255,255,.25)" stroke-width=".5"/><path d="M5 21 L11 14 L16 18 L22 9 L27 12" fill="none" stroke="#34D399" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><circle cx="22" cy="9" r="2.4" fill="#F5F5F5"/></svg>`

const base = (body) => `<html><head><style>${FONTS}
*{box-sizing:border-box} html,body{margin:0;width:1920px;height:1080px;background:#050505;color:#F5F5F5;font-family:Inter,sans-serif;overflow:hidden}
.bg{position:absolute;inset:0;background:radial-gradient(ellipse 60% 55% at 50% 42%,rgba(52,211,153,.16),transparent 70%),radial-gradient(ellipse 40% 30% at 85% 90%,rgba(96,165,250,.10),transparent 70%)}
.c{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:34px;padding:0 160px}
h1{font-family:Outfit;font-weight:700;font-size:112px;line-height:1.06;margin:0;letter-spacing:-.02em}
h2{font-family:Outfit;font-weight:600;font-size:64px;line-height:1.15;margin:0;color:#c9c9c9}
.g{color:#34D399}.r{color:#F87171}.m{color:#9A9A9A}
.pill{font-family:JB;font-size:34px;padding:16px 30px;border-radius:99px;border:2px solid rgba(248,113,113,.55);background:rgba(248,113,113,.10);color:#F87171;display:inline-block;margin:8px 10px}
.pill.g{border-color:rgba(52,211,153,.6);background:rgba(52,211,153,.10);color:#34D399}
.small{font-size:30px;color:#9A9A9A}
.gn{font-family:JB;font-size:38px;padding:18px 40px;border-radius:99px;border:2px solid rgba(96,165,250,.7);background:rgba(96,165,250,.12);color:#8fc0ff;letter-spacing:.04em}
</style></head><body><div class="bg"></div><div class="c">${body}</div></body></html>`

const cards = {
  hook1: base(`<h1>Millions of first-time investors<br>decide from <span class="r">tips</span>, <span class="r">hype</span><br>and <span class="r">rumours</span>.</h1>
    <div><span class="pill">TO THE MOON</span><span class="pill">SURE-SHOT TIP</span><span class="pill">FORWARDED AS RECEIVED</span><span class="pill">BREAKING: RAID TOMORROW</span></div>`),
  hook2: base(`${SIGI}<h1>What if your research desk<br><span class="g">could not be fooled?</span></h1>`),
  end: base(`${LOGO}<h1>SignalDesk</h1><h2>Find the signal. <span class="g">Ignore the noise.</span></h2>
    <div><span class="pill g">RIGHT</span><span class="pill g">SOURCED</span><span class="pill g">HARD TO FOOL</span></div>
    <div class="gn">VOICE POWERED BY GNANI.AI</div>
    <p class="small" style="margin:0">signaldesk-blond.vercel.app &nbsp;·&nbsp; github.com/arnav-rishi/signaldesk</p>
    <p class="small" style="margin:0;font-size:24px">Education only. Paper trades only. Live data: NSE · RBI · SEBI · Yahoo Finance · Prices via NSE's official MCP</p>`),
}
mkdirSync(path.join(root, 'video/work/cards'), { recursive: true })
const b = await chromium.launch()
const p = await b.newPage({ viewport: { width: 1920, height: 1080 } })
for (const [name, html] of Object.entries(cards)) {
  const f = path.join(root, `video/work/cards/${name}.html`)
  writeFileSync(f, html)
  await p.goto(pathToFileURL(f).href); await p.waitForTimeout(400)
  await p.screenshot({ path: path.join(root, `video/work/cards/${name}.png`) })
  console.log('card', name)
}
await b.close()

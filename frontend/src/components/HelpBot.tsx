import { ArrowLeft, ArrowRight, ChevronDown, ChevronUp, HelpCircle, Maximize2, Minimize2, Send, X } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { ENTRIES, PAGE_HELP, TOUR, match, type Action, type Entry } from '../help/knowledge'
import { setPending } from '../help/pending'
import { useApp } from '../hooks/app'
import { Mascot, type Mood } from './Mascot'

interface Msg { id: number; from: 'bot' | 'me'; text: string; actions?: Action[]; tour?: boolean }
const L = {
  en: { title: 'Sigi, your guide', open: 'Open help from Sigi', close: 'Close help', hello: "Hi, I'm Sigi! I can show you around, explain what you see, or run a test for you.",
        tour: 'Show me around', here: 'What is this page?', more: 'More questions', less: 'Fewer questions', ask: 'Ask Sigi', placeholder: 'Ask e.g. "what is tier 1?"',
        send: 'Send', next: 'Next', back: 'Back', end: 'End tour', done: 'That is the tour! Ask me anything, or press a shock preset on the Judge page.',
        nomatch: "I'm not sure about that one. I can explain the forecast, sources, the fake-news defences, the portfolio limits or the languages. Try one of the buttons below.",
        bubble: 'New here? I can show you around!', dismiss: 'Dismiss', step: 'Step', of: 'of', ok: 'On it!',
        bigger: 'Make the guide bigger', smaller: 'Make the guide smaller', hideQ: 'Hide questions', showQ: 'Show questions' },
  hi: { title: 'सिगी, आपका गाइड', open: 'सिगी से मदद खोलें', close: 'मदद बंद करें', hello: 'नमस्ते, मैं सिगी हूँ! मैं आपको घुमा सकता हूँ, जो दिख रहा है उसे समझा सकता हूँ, या आपके लिए कोई जाँच चला सकता हूँ।',
        tour: 'मुझे घुमाइए', here: 'यह पेज क्या है?', more: 'और सवाल', less: 'कम सवाल', ask: 'सिगी से पूछें', placeholder: 'पूछें, जैसे "स्तर 1 क्या है?"',
        send: 'भेजें', next: 'आगे', back: 'पीछे', end: 'टूर खत्म', done: 'टूर पूरा! कुछ भी पूछें, या जज पेज पर कोई शॉक प्रीसेट दबाएँ।',
        nomatch: 'इसके बारे में मुझे पक्का नहीं पता। मैं पूर्वानुमान, स्रोत, फ़र्ज़ी ख़बर से बचाव, पोर्टफोलियो सीमाएँ या भाषाएँ समझा सकता हूँ। नीचे के बटन आज़माएँ।',
        bubble: 'नए हैं? मैं आपको घुमा सकता हूँ!', dismiss: 'बंद करें', step: 'चरण', of: 'में से', ok: 'ठीक है!',
        bigger: 'गाइड बड़ा करें', smaller: 'गाइड छोटा करें', hideQ: 'सवाल छिपाएँ', showQ: 'सवाल दिखाएँ' },
}

export function HelpBot() {
  const { lang, setLang } = useApp()
  const t = L[lang]
  const nav = useNavigate()
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const [bubble, setBubble] = useState(false)
  const [all, setAll] = useState(false)
  const [big, setBig] = useState(() => { try { return localStorage.getItem('sd-help-big') === '1' } catch { return false } })
  const [showQ, setShowQ] = useState(() => { try { return localStorage.getItem('sd-help-q') !== '0' } catch { return true } })
  const flip = (key: string, v: boolean, set: (b: boolean) => void) => { set(v); try { localStorage.setItem(key, v ? '1' : '0') } catch { /* private mode */ } }
  const [tourAt, setTourAt] = useState<number | null>(null)
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [text, setText] = useState('')
  const [mood, setMood] = useState<Mood>('hello')
  const id = useRef(0)
  const log = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const panelId = useId()

  const say = (m: Omit<Msg, 'id'>) => setMsgs((x) => [...x, { ...m, id: ++id.current }])

  useEffect(() => {
    try { if (!localStorage.getItem('sd-help-seen')) setBubble(true) } catch { /* private mode */ }
  }, [])
  useEffect(() => { if (open && msgs.length === 0) say({ from: 'bot', text: L[lang].hello }) /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [open])
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight }, [msgs])
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  const openPanel = () => {
    setOpen(true); setBubble(false)
    try { localStorage.setItem('sd-help-seen', '1') } catch { /* private mode */ }
    setTimeout(() => input.current?.focus(), 50)
  }

  const run = (a: Action) => {
    setMood('happy')
    if (a.type === 'go') nav(a.to)
    else if (a.type === 'lang') setLang(a.lang)
    else if (a.type === 'explain') { if (pathname === '/') window.dispatchEvent(new Event('sd:explain')); else { setPending('explain:1'); nav('/') } }
    else if (a.type === 'preset') { if (pathname === '/judge') window.dispatchEvent(new CustomEvent('sd:preset', { detail: a.key })); else { setPending(`preset:${a.key}`); nav('/judge') } }
    say({ from: 'bot', text: t.ok })
  }

  const answer = (e: Entry) => { setMood('happy'); say({ from: 'bot', text: e.a[lang], actions: e.actions }) }
  const ask = (e: Entry) => { say({ from: 'me', text: e.q[lang] }); answer(e) }

  const step = (i: number) => {
    const s = TOUR[i]
    if (!s) { setTourAt(null); say({ from: 'bot', text: t.done }); return }
    setTourAt(i); nav(s.to); setMood('hello')
    say({ from: 'bot', text: `${t.step} ${i + 1} ${t.of} ${TOUR.length}. ${s[lang]}`, tour: true })
  }

  const submit = (ev: React.FormEvent) => {
    ev.preventDefault()
    const q = text.trim()
    if (!q) return
    setText(''); say({ from: 'me', text: q })
    const hit = match(q)
    if (hit) answer(hit)
    else { setMood('think'); say({ from: 'bot', text: t.nomatch }) }
  }

  const chips = all ? ENTRIES : ENTRIES.slice(0, 5)
  const lastTour = [...msgs].reverse().find((m) => m.tour)

  return (
    <>
      {!open && bubble && (
        <div className="fixed bottom-36 right-4 z-40 flex max-w-[16rem] items-start gap-2 rounded-2xl border border-line bg-raised p-3 text-sm shadow-xl md:bottom-24">
          <p>{t.bubble}</p>
          <button type="button" aria-label={t.dismiss} onClick={() => { setBubble(false); try { localStorage.setItem('sd-help-seen', '1') } catch { /* private mode */ } }} className="rounded-full p-0.5 text-muted hover:text-ink"><X className="h-4 w-4" aria-hidden="true" /></button>
        </div>
      )}
      {!open && (
        <button type="button" onClick={openPanel} aria-label={t.open} aria-expanded={false} aria-controls={panelId}
          className="fixed bottom-20 right-4 z-40 grid h-16 w-16 place-items-center rounded-full border border-line bg-raised shadow-xl hover:border-ink/40 md:bottom-6">
          <Mascot size={46} mood="hello" />
        </button>
      )}
      {open && (
        <section id={panelId} role="dialog" aria-label={t.title} className={`fixed bottom-20 right-3 z-40 flex flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl transition-[width,height] md:bottom-6 md:right-6 ${big ? 'h-[82vh] w-[min(96vw,46rem)]' : 'max-h-[75vh] w-[min(94vw,24rem)]'}`}>
          <header className="flex items-center gap-3 border-b border-line bg-raised px-4 py-3">
            <Mascot size={40} mood={mood} />
            <h2 className="flex-1 text-base font-semibold">{t.title}</h2>
            <button type="button" onClick={() => flip('sd-help-big', !big, setBig)} aria-pressed={big} aria-label={big ? t.smaller : t.bigger} title={big ? t.smaller : t.bigger} className="hidden rounded-full border border-line p-1.5 hover:border-ink/40 sm:block">{big ? <Minimize2 className="h-4 w-4" aria-hidden="true" /> : <Maximize2 className="h-4 w-4" aria-hidden="true" />}</button>
            <button type="button" onClick={() => setOpen(false)} aria-label={t.close} className="rounded-full border border-line p-1.5 hover:border-ink/40"><X className="h-4 w-4" aria-hidden="true" /></button>
          </header>
          <div ref={log} role="log" aria-live="polite" aria-label={t.title} tabIndex={0} className="flex-1 space-y-3 overflow-y-auto p-4 text-sm">
            {msgs.map((m) => (
              <div key={m.id} className={m.from === 'me' ? 'flex justify-end' : ''}>
                <div className={m.from === 'me' ? 'max-w-[85%] rounded-2xl rounded-br-sm bg-ink px-3 py-2 text-bg' : 'max-w-[92%] rounded-2xl rounded-bl-sm border border-line bg-raised px-3 py-2'}>
                  <p lang={lang === 'hi' ? 'hi' : 'en'}>{m.text}</p>
                  {m.actions && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {m.actions.map((a, i) => <button key={i} type="button" onClick={() => run(a)} className="rounded-full border border-info/50 bg-info/10 px-2.5 py-1 text-xs font-medium text-info hover:bg-info/20">{a.label[lang]}</button>)}
                    </div>
                  )}
                </div>
              </div>
            ))}
            {tourAt !== null && lastTour && (
              <div className="flex flex-wrap gap-2">
                <button type="button" disabled={tourAt === 0} onClick={() => step(tourAt - 1)} className="inline-flex items-center gap-1 rounded-full border border-line px-3 py-1 text-xs disabled:opacity-40"><ArrowLeft className="h-3 w-3" aria-hidden="true" />{t.back}</button>
                <button type="button" onClick={() => step(tourAt + 1)} className="inline-flex items-center gap-1 rounded-full bg-ink px-3 py-1 text-xs font-semibold text-bg">{t.next}<ArrowRight className="h-3 w-3" aria-hidden="true" /></button>
                <button type="button" onClick={() => { setTourAt(null); say({ from: 'bot', text: t.done }) }} className="rounded-full border border-line px-3 py-1 text-xs">{t.end}</button>
              </div>
            )}
          </div>
          <div className="border-t border-line p-3">
            <button type="button" onClick={() => flip('sd-help-q', !showQ, setShowQ)} aria-expanded={showQ} aria-controls={`${panelId}-qs`} className="mb-2 flex w-full items-center justify-between rounded-lg px-1 py-0.5 text-xs font-medium text-muted hover:text-ink">
              <span>{showQ ? t.hideQ : t.showQ}</span>
              {showQ ? <ChevronDown className="h-4 w-4" aria-hidden="true" /> : <ChevronUp className="h-4 w-4" aria-hidden="true" />}
            </button>
            <div id={`${panelId}-qs`} hidden={!showQ} className={big ? 'mb-2 max-h-40 overflow-y-auto' : 'mb-2 max-h-48 overflow-y-auto'}>
              <div className="flex flex-wrap gap-1.5">
              <button type="button" onClick={() => { say({ from: 'me', text: t.tour }); step(0) }} className="rounded-full bg-ink px-3 py-1 text-xs font-semibold text-bg">{t.tour}</button>
              <button type="button" onClick={() => { say({ from: 'me', text: t.here }); say({ from: 'bot', text: (PAGE_HELP[pathname] ?? PAGE_HELP['/'])![lang] }) }} className="rounded-full border border-line px-3 py-1 text-xs hover:border-ink/40">{t.here}</button>
              {chips.map((e) => <button key={e.id} type="button" onClick={() => ask(e)} className="rounded-full border border-line px-3 py-1 text-xs hover:border-ink/40">{e.q[lang]}</button>)}
              <button type="button" onClick={() => setAll((v) => !v)} aria-expanded={all} className="rounded-full px-2 py-1 text-xs text-info underline">{all ? t.less : t.more}</button>
            </div>
            </div>
            <form onSubmit={submit} className="flex items-center gap-2">
              <label htmlFor={`${panelId}-q`} className="visually-hidden">{t.ask}</label>
              <input ref={input} id={`${panelId}-q`} value={text} onChange={(e) => setText(e.target.value)} placeholder={t.placeholder} maxLength={200} autoComplete="off"
                className="min-w-0 flex-1 rounded-full border border-line bg-raised px-3 py-2 text-sm placeholder:text-muted" />
              <button type="submit" aria-label={t.send} className="grid h-9 w-9 place-items-center rounded-full bg-ink text-bg"><Send className="h-4 w-4" aria-hidden="true" /></button>
            </form>
            <p className="mt-2 flex items-center gap-1 text-[11px] text-muted"><HelpCircle className="h-3 w-3" aria-hidden="true" />{lang === 'hi' ? 'सिगी सीखने में मदद करता है, सलाह नहीं देता।' : 'Sigi helps you learn. Sigi never gives investment advice.'}</p>
          </div>
        </section>
      )}
    </>
  )
}

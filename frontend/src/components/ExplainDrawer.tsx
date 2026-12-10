import { Loader2, Square, Volume2 } from 'lucide-react'
import { getSource } from '../api/source'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { useSpeech } from '../hooks/useSpeech'
import { useT } from '../i18n'
import type { Forecast } from '../models'
import { Loading, Modal, Note } from './ui'

export function ExplainDrawer({ open, onClose, forecast }: { open: boolean; onClose: () => void; forecast: Forecast }) {
  const t = useT()
  const { lang } = useApp()
  const { speaking, loading: voiceLoading, noVoice, engine, speak, stop } = useSpeech(lang)
  const listen = async () => {
    const src = await getSource()
    void speak(text, src.speechUrl(forecast.ticker, lang) || undefined)
  }
  const { data: glossary, loading } = useAsync((s) => s.getGlossary(), [])
  const text = lang === 'hi' ? forecast.explain_hi : forecast.explain_en
  return (
    <Modal open={open} onClose={() => { stop(); onClose() }} title={t.desk.explain} side>
      <div className="space-y-5">
        <p className="text-lg leading-relaxed" lang={lang === 'hi' ? 'hi' : 'en'}>{text}</p>
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" onClick={() => (speaking || voiceLoading ? stop() : void listen())} aria-pressed={speaking} disabled={!text}
            className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-4 py-2 text-sm font-medium hover:border-ink/40 disabled:opacity-50">
            {voiceLoading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : speaking ? <Square className="h-4 w-4" aria-hidden="true" /> : <Volume2 className="h-4 w-4" aria-hidden="true" />}
            {voiceLoading ? t.desk.preparing : speaking ? t.desk.stop : t.desk.listen}
          </button>
          {engine === 'browser' && <span className="text-xs text-muted" aria-live="polite">{t.desk.browserVoice}</span>}
        </div>
        <p className="text-xs text-muted">
          {t.desk.voiceIntro} · <a href="https://www.gnani.ai" target="_blank" rel="noopener noreferrer" className="font-medium text-info underline">{t.desk.voiceBy}<span className="visually-hidden"> (opens in a new tab)</span></a>
        </p>
        {noVoice && <Note tone="caution">{t.desk.noVoice}</Note>}
        <div>
          <h3 className="mb-2 text-sm font-semibold uppercase tracking-wider text-muted">{t.desk.glossary}</h3>
          {loading || !glossary ? <Loading rows={2} /> : (
            <dl className="space-y-3">
              {Object.entries(glossary).map(([k, g]) => (
                <div key={k} className="rounded-xl border border-line bg-surface p-3">
                  <dt className="font-medium">{lang === 'hi' ? g.term_hi : g.term_en}</dt>
                  <dd className="text-sm text-muted" lang={lang === 'hi' ? 'hi' : 'en'}>{lang === 'hi' ? g.hi : g.en}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      </div>
    </Modal>
  )
}

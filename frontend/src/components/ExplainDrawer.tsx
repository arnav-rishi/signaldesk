import { Square, Volume2 } from 'lucide-react'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { useSpeech } from '../hooks/useSpeech'
import { useT } from '../i18n'
import type { Forecast } from '../models'
import { Loading, Modal, Note } from './ui'

export function ExplainDrawer({ open, onClose, forecast }: { open: boolean; onClose: () => void; forecast: Forecast }) {
  const t = useT()
  const { lang } = useApp()
  const { supported, speaking, noVoice, speak, stop } = useSpeech(lang)
  const { data: glossary, loading } = useAsync((s) => s.getGlossary(), [])
  const text = lang === 'hi' ? forecast.explain_hi : forecast.explain_en
  return (
    <Modal open={open} onClose={() => { stop(); onClose() }} title={t.desk.explain} side>
      <div className="space-y-5">
        <p className="text-lg leading-relaxed" lang={lang === 'hi' ? 'hi' : 'en'}>{text}</p>
        {supported && (
          <button type="button" onClick={() => (speaking ? stop() : speak(text))} aria-pressed={speaking}
            className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-4 py-2 text-sm font-medium hover:border-ink/40">
            {speaking ? <Square className="h-4 w-4" aria-hidden="true" /> : <Volume2 className="h-4 w-4" aria-hidden="true" />}
            {speaking ? t.desk.stop : t.desk.listen}
          </button>
        )}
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

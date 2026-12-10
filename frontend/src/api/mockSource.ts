// DEV-ONLY adapter (VITE_DATA_SOURCE=mock). Replays a labelled snapshot of REAL API responses recorded by
// scripts/snapshot-mock.mjs and replays the pipeline steps on timers. Production always uses liveSource.
import { MOCK } from '../data/mock'
import type { DataSource } from './source'
import { STEPS, type Envelope, type FeedItem, type RerunEvent, type RunDiff } from '../models'

// The snapshot is untyped JSON; the casts below are confined to this dev-only adapter.
/* eslint-disable @typescript-eslint/no-explicit-any */
const M: any = MOCK
const ok = <T,>(e: unknown): Promise<Envelope<T>> => Promise.resolve(e as Envelope<T>)
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

export const mockSource: DataSource = {
  getCompanies: () => ok(M.companies),
  getForecast: (t) => ok(M.byTicker[t].forecast),
  getPrices: (t) => ok(M.byTicker[t].prices),
  getDebate: (_r, t) => ok((M.byTicker[t] ?? M.byTicker.HDFCBANK).debate ?? M.byTicker.HDFCBANK.debate),
  getEvidence: (_r, t) => ok((M.byTicker[t]?.evidence ?? M.byTicker.HDFCBANK.evidence)),
  getIntegrity: () => ok(M.byTicker.HDFCBANK.integrity),
  getPortfolio: () => ok(M.portfolio),
  checkTrade: (ticket) => ok({ ...M.portfolio, data: { allowed: ticket.weight_pct <= 2, limits: M.portfolio.data.limits, reasons: ['Mock check'], new_weight: ticket.weight_pct } }),
  getCalibration: () => ok(M.calibration),
  getRuns: () => ok(M.runs),
  getPresets: () => ok(M.presets),
  getGlossary: () => ok(M.glossary),
  speechUrl: () => '',
  fetchPresetFile: () => Promise.resolve(new File(['mock'], 'poisoned_broker_note.pdf', { type: 'application/pdf' })),
  addFeedItem: (f) => ok<FeedItem>({ ...M.runs, data: { item_id: 'Fmock', doc_id: 'Dmock', created_at: new Date().toISOString(), type: f.type, source_name: f.source_name, source_url: f.source_url, text: '' } }),
  async rerun(ticker, itemId, onEvent) {
    for (const step of STEPS) {
      onEvent({ event: 'step', step, status: 'running', ms: 0, detail: '' } satisfies RerunEvent)
      await sleep(250)
      onEvent({ event: 'step', step, status: 'done', ms: 250, detail: 'mock replay' } satisfies RerunEvent)
    }
    const f = M.byTicker[ticker].forecast.data
    const diff: RunDiff = { run_id: 'Rmock', ticker, prior_p: f.posterior_p, posterior_p: f.posterior_p, delta_pts: 0, gate_decision: 'accepted', gate_reasons: [], reasons: [], failed_checks: [], portfolio_effect: 'Mock replay: no change.', log_lines: [], step_timings: {}, item_id: itemId, doc_id: null, pending_verification: false }
    onEvent({ event: 'diff', payload: diff })
  },
}

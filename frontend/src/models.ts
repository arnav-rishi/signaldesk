// Friendly aliases over the GENERATED types (src/types.ts is produced by `make types`; never hand-edit it).
import type { components } from './types'

type S = components['schemas']
export type Company = S['Company']
export type SourceDocument = S['SourceDocument']
export type Claim = S['Claim']
export type Citation = S['Citation']
export type Forecast = S['Forecast']
export type Shift = S['Shift']
export type AgentArgument = S['AgentArgument']
export type JudgeVerdict = S['JudgeVerdict']
export type Debate = S['Debate']
export type IntegrityFlag = S['IntegrityFlag']
export type IntegrityReport = S['IntegrityReport']
export type Position = S['Position']
export type RiskLimit = S['RiskLimit']
export type StressScenario = S['StressScenario']
export type Portfolio = S['Portfolio']
export type TradeTicket = S['TradeTicket']
export type TradeCheck = S['TradeCheck']
export type FeedItem = S['FeedItem']
export type FeedItemIn = S['FeedItemIn']
export type RunDiff = S['RunDiff']
export type RunSummary = S['RunSummary']
export type Calibration = S['Calibration']
export type CalibrationPoint = S['CalibrationPoint']
export type RunMeta = S['RunMeta']
export type EvidenceView = S['EvidenceView']
export type PresetOut = S['PresetOut']

export interface Envelope<T> {
  data: T
  meta: RunMeta
  disclaimer: string
  disclaimer_hi: string
}

export interface PriceSeries {
  dates: string[]
  stock: number[]
  nifty: number[]
  last_price: number
}

export type Glossary = Record<string, { term_en: string; term_hi: string; en: string; hi: string }>

export const STEPS = ['ingest', 'scan', 'verify', 'debate', 'update', 'risk'] as const
export type StepName = (typeof STEPS)[number]

export interface StepEvent {
  event: 'step'
  step: StepName
  status: 'running' | 'done'
  ms: number
  detail: string
}
export interface DiffEvent {
  event: 'diff'
  payload: RunDiff
}
export interface ErrorEvent {
  event: 'error'
  detail: string
}
export type RerunEvent = StepEvent | DiffEvent | ErrorEvent

export interface FeedForm {
  type: FeedItemIn['type']
  source_name: string
  source_url: string
  published_at: string
  text: string
  ticker: string
  file: File | null
}

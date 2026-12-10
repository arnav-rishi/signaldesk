import { useApp } from './hooks/app'

/** Chart libraries take colour strings, not CSS classes, so charts read their palette from here (matches index.css). */
const DARK = { grid: 'rgba(255,255,255,0.08)', tick: '#9A9A9A', ink: '#F5F5F5', up: '#34D399', down: '#F87171', caution: '#FBBF24', info: '#60A5FA', tipBg: '#141414', tipBorder: 'rgba(255,255,255,0.12)' }
const LIGHT = { grid: 'rgba(0,0,0,0.10)', tick: '#5C5C5C', ink: '#141414', up: '#065F46', down: '#991B1B', caution: '#92400E', info: '#1E40AF', tipBg: '#FFFFFF', tipBorder: 'rgba(0,0,0,0.18)' }
export type Palette = typeof DARK
export const useChartColors = (): Palette => (useApp().theme === 'light' ? LIGHT : DARK)
export const tooltipStyle = (c: Palette) => ({ background: c.tipBg, border: `1px solid ${c.tipBorder}`, borderRadius: 12, color: c.ink })

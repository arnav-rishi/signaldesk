import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import { HelpBot } from '../components/HelpBot'
import { ENTRIES, PAGE_HELP, TOUR, match } from '../help/knowledge'
import { takePending } from '../help/pending'
import { AppProvider } from '../hooks/app'

const Where = () => <p data-testid="where">{useLocation().pathname}</p>
const setup = (path = '/') =>
  render(<AppProvider><MemoryRouter initialEntries={[path]}><HelpBot /><Where /></MemoryRouter></AppProvider>)

beforeEach(() => { localStorage.clear(); sessionStorage.clear() })

describe('Sigi knowledge', () => {
  it('answers free-text in English, Hindi and Hinglish', () => {
    expect(match('what is tier 1?')?.id).toBe('tier')
    expect(match('यह निवेश सलाह है क्या')?.id).toBe('advice')
    expect(match('how do i test the fake rumour')?.id).toBe('judge')
    expect(match('zzzz qqqq')).toBeNull()
  })
  it('every entry and tour step is bilingual', () => {
    for (const e of ENTRIES) { expect(e.a.en.length).toBeGreaterThan(20); expect(e.a.hi.length).toBeGreaterThan(20); expect(e.q.hi).not.toBe(e.q.en) }
    for (const s of TOUR) { expect(s.hi).not.toBe(s.en); expect(PAGE_HELP[s.to]).toBeDefined() }
  })
  it('never tells anyone to buy or sell', () => {
    for (const e of ENTRIES) expect(`${e.a.en} ${e.a.hi}`).not.toMatch(/\byou should (buy|sell)\b|\bguaranteed returns?\b/i)
  })
  it('hands a pending action to the next page exactly once', () => {
    sessionStorage.setItem('sd-pending', 'preset:fake')
    expect(takePending('explain:')).toBeNull()
    expect(takePending('preset:')).toBe('fake')
    expect(takePending('preset:')).toBeNull()
  })
})

describe('HelpBot', () => {
  it('opens from the launcher, greets, answers a chip and states it gives no advice', async () => {
    const user = userEvent.setup()
    setup()
    await user.click(screen.getByRole('button', { name: /open help from sigi/i }))
    const dialog = screen.getByRole('dialog', { name: /sigi, your guide/i })
    expect(dialog).toHaveTextContent(/I'm Sigi/)
    expect(dialog).toHaveTextContent(/never gives investment advice/i)
    await user.click(screen.getByRole('button', { name: 'More questions' }))
    await user.click(screen.getByRole('button', { name: 'Is this investment advice?' }))
    expect(screen.getByRole('log')).toHaveTextContent(/No\. SignalDesk is for education/)
  })
  it('runs the guided tour across pages with Next and Back', async () => {
    const user = userEvent.setup()
    setup('/')
    await user.click(screen.getByRole('button', { name: /open help from sigi/i }))
    await user.click(screen.getByRole('button', { name: 'Show me around' }))
    expect(screen.getByTestId('where')).toHaveTextContent('/')
    await user.click(screen.getByRole('button', { name: /next/i }))
    expect(screen.getByTestId('where')).toHaveTextContent('/debate')
    await user.click(screen.getByRole('button', { name: /next/i }))
    expect(screen.getByTestId('where')).toHaveTextContent('/evidence')
    await user.click(screen.getByRole('button', { name: /back/i }))
    expect(screen.getByTestId('where')).toHaveTextContent('/debate')
  })
  it('a preset action navigates to the Judge page and leaves a hand-off for it', async () => {
    const user = userEvent.setup()
    setup('/')
    await user.click(screen.getByRole('button', { name: /open help from sigi/i }))
    await user.type(screen.getByRole('textbox', { name: /ask sigi/i }), 'test the fake rumour')
    await user.keyboard('{Enter}')
    await user.click(screen.getByRole('button', { name: 'Run the fake rumour for me' }))
    expect(screen.getByTestId('where')).toHaveTextContent('/judge')
    expect(sessionStorage.getItem('sd-pending')).toBe('preset:fake')
  })
  it('closes with Escape', async () => {
    const user = userEvent.setup()
    setup()
    await user.click(screen.getByRole('button', { name: /open help from sigi/i }))
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})

describe('HelpBot size and questions', () => {
  it('can be maximised and the question list can be hidden, and both choices are remembered', async () => {
    const user = userEvent.setup()
    setup()
    await user.click(screen.getByRole('button', { name: /open help from sigi/i }))
    const big = screen.getByRole('button', { name: 'Make the guide bigger' })
    expect(big).toHaveAttribute('aria-pressed', 'false')
    await user.click(big)
    expect(screen.getByRole('button', { name: 'Make the guide smaller' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('dialog')).toHaveClass('w-[min(96vw,46rem)]')
    const toggle = screen.getByRole('button', { name: 'Hide questions' })
    expect(screen.getByRole('button', { name: 'What is SignalDesk?' })).toBeVisible()
    await user.click(toggle)
    expect(screen.getByRole('button', { name: 'Show questions' })).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('button', { name: 'What is SignalDesk?' })).toBeNull() // hidden, so it no longer covers the page
    expect(localStorage.getItem('sd-help-big')).toBe('1')
    expect(localStorage.getItem('sd-help-q')).toBe('0')
  })
})

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { AppProvider, useApp } from '../hooks/app'
import { useChartColors } from '../theme'

function Probe() {
  const { theme, toggleTheme } = useApp()
  const c = useChartColors()
  return <button onClick={toggleTheme} data-ink={c.ink}>{theme}</button>
}

beforeEach(() => { localStorage.clear(); document.documentElement.dataset.theme = 'dark' })

describe('theme', () => {
  it('toggles between dark and light, updates the page, remembers the choice and recolours charts', async () => {
    const user = userEvent.setup()
    render(<AppProvider><Probe /></AppProvider>)
    const b = screen.getByRole('button')
    expect(b).toHaveTextContent('dark')
    expect(b.getAttribute('data-ink')).toBe('#F5F5F5')
    await user.click(b)
    expect(b).toHaveTextContent('light')
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(localStorage.getItem('sd-theme')).toBe('light')
    expect(b.getAttribute('data-ink')).toBe('#141414')
    await user.click(b)
    expect(document.documentElement.dataset.theme).toBe('dark')
  })
  it('starts from the theme the page was initialised with', () => {
    document.documentElement.dataset.theme = 'light'
    render(<AppProvider><Probe /></AppProvider>)
    expect(screen.getByRole('button')).toHaveTextContent('light')
  })
})

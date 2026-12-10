import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useSpeech } from '../hooks/useSpeech'

const played: string[] = []
const spoken: string[] = []

const okFetch = () => vi.fn(async () => ({ ok: true, status: 200, blob: async () => ({ size: 2 }) }))
const failFetch = (status: number) => vi.fn(async () => ({ ok: false, status, blob: async () => ({}) }))

beforeEach(() => {
  played.length = 0; spoken.length = 0
  class FakeAudio { onended: (() => void) | null = null; onerror: (() => void) | null = null; constructor(public src: string) {} play() { played.push(this.src); return Promise.resolve() } pause() {} }
  vi.stubGlobal('Audio', FakeAudio)
  class Utterance { lang = ''; voice: unknown = null; onend: (() => void) | null = null; onerror: (() => void) | null = null; constructor(public text: string) {} }
  vi.stubGlobal('SpeechSynthesisUtterance', Utterance)
  Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: { speak: (u: { text: string }) => spoken.push(u.text), cancel: () => {}, getVoices: () => [] } })
  Object.assign(URL, { createObjectURL: () => 'blob:x', revokeObjectURL: () => {} })
})
afterEach(() => vi.unstubAllGlobals())

describe('useSpeech', () => {
  it('plays the server (Gnani) voice when it is available and says which engine is speaking', async () => {
    vi.stubGlobal('fetch', okFetch())
    const { result } = renderHook(() => useSpeech('hi'))
    await act(async () => { await result.current.speak('नमस्ते', '/companies/TCS/speech?lang=hi') })
    expect(played).toEqual(['blob:x'])
    expect(spoken).toEqual([])
    expect(result.current.engine).toBe('gnani')
    expect(result.current.speaking).toBe(true)
  })
  it('falls back to the browser voice when the server voice fails (credits used up, offline, 503)', async () => {
    vi.stubGlobal('fetch', failFetch(503))
    const { result } = renderHook(() => useSpeech('en'))
    await act(async () => { await result.current.speak('Hello there', '/companies/TCS/speech?lang=en') })
    expect(played).toEqual([])
    expect(spoken).toEqual(['Hello there'])
    expect(result.current.engine).toBe('browser')
  })
  it('uses the browser voice directly when no server voice is offered (mock/offline mode)', async () => {
    const { result } = renderHook(() => useSpeech('en'))
    await act(async () => { await result.current.speak('Plain text') })
    expect(spoken).toEqual(['Plain text'])
  })
  it('stop() cancels a request that was still loading', async () => {
    let release: (r: unknown) => void = () => {}
    vi.stubGlobal('fetch', vi.fn(() => new Promise((res) => { release = res })))
    const { result } = renderHook(() => useSpeech('en'))
    let pending: Promise<void> = Promise.resolve()
    act(() => { pending = result.current.speak('x', '/s') })
    expect(result.current.loading).toBe(true)
    act(() => result.current.stop())
    await act(async () => { release({ ok: true, status: 200, blob: async () => ({ size: 1 }) }); await pending })
    expect(played).toEqual([]) // the stopped request never plays
    expect(result.current.speaking).toBe(false)
  })
})

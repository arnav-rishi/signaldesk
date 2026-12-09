import { useCallback, useEffect, useState } from 'react'

/** "Listen" uses the browser's speechSynthesis with an hi-IN or en-IN voice where one is available. */
export function useSpeech(lang: 'en' | 'hi') {
  const supported = typeof window !== 'undefined' && 'speechSynthesis' in window
  const [speaking, setSpeaking] = useState(false)
  const [noVoice, setNoVoice] = useState(false)

  useEffect(() => () => { if (supported) window.speechSynthesis.cancel() }, [supported])

  const stop = useCallback(() => {
    if (!supported) return
    window.speechSynthesis.cancel()
    setSpeaking(false)
  }, [supported])

  const speak = useCallback((text: string) => {
    if (!supported || !text) return
    window.speechSynthesis.cancel()
    const target = lang === 'hi' ? 'hi-IN' : 'en-IN'
    const u = new SpeechSynthesisUtterance(text)
    u.lang = target
    const voices = window.speechSynthesis.getVoices()
    const voice = voices.find((v) => v.lang.replace('_', '-').toLowerCase() === target.toLowerCase()) ?? voices.find((v) => v.lang.toLowerCase().startsWith(lang))
    if (voice) u.voice = voice
    setNoVoice(!voice)
    u.onend = () => setSpeaking(false)
    u.onerror = () => setSpeaking(false)
    setSpeaking(true)
    window.speechSynthesis.speak(u)
  }, [lang, supported])

  return { supported, speaking, noVoice, speak, stop }
}

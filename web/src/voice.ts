import { useCallback, useEffect, useState } from 'react'

const PITCH: Record<string, number> = { 小明: 1.05, 小红: 1.35, 老师: 0.95, 妈妈: 1.15, 爸爸: 0.7, 奶奶: 0.85, 爷爷: 0.6, 先生: 0.75 }

/** Window event that tells the radio when somebody is talking. */
export const SPEAKING = 'hanzi-speaking'

export const hasVoice = 'speechSynthesis' in window

/** Reads Mandarin with the voice that ships with the computer: free, offline. */
export function useVoice() {
  const [speaking, setSpeaking] = useState(false)

  const stop = useCallback(() => {
    if (hasVoice) speechSynthesis.cancel()
    setSpeaking(false)
  }, [])

  const say = useCallback((text: string, speaker?: string) => {
    if (!hasVoice) return
    speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = 'zh-CN'
    const voices = speechSynthesis.getVoices().filter((v) => /^zh[-_]CN/.test(v.lang))
    // macOS also lists novelty voices (Eddy, Flo...) that sound robotic.
    const voice = voices.find((v) => /Ting|Google|Xiaoxiao|Premium|Enhanced/i.test(v.name)) ?? voices[0]
    if (voice) utterance.voice = voice
    utterance.rate = 0.8
    utterance.pitch = PITCH[speaker ?? ''] ?? 1
    utterance.onstart = () => setSpeaking(true)
    utterance.onend = utterance.onerror = () => setSpeaking(false)
    speechSynthesis.speak(utterance)
  }, [])

  useEffect(() => stop, [stop])

  useEffect(() => {
    const tell = (on: boolean) => {
      dispatchEvent(new CustomEvent(SPEAKING, { detail: on }))
    }
    tell(speaking)
    return () => tell(false)
  }, [speaking])

  return { say, stop, speaking }
}

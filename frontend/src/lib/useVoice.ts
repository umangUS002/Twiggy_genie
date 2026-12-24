import { useCallback, useEffect, useRef, useState } from 'react'

declare global {
  interface Window {
    SpeechRecognition?: any
    webkitSpeechRecognition?: any
  }
}

/** Bonus: Voice ordering hook (Speech-to-Text with en-IN Hinglish support + Text-to-Speech). */
export function useVoice() {
  const [listening, setListening] = useState(false)
  const [ttsEnabled, setTtsEnabled] = useState(false)
  const recRef = useRef<any>(null)

  const sttSupported =
    typeof window !== 'undefined' && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition)
  const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window

  useEffect(() => {
    return () => {
      try {
        recRef.current?.stop()
      } catch {
        // noop
      }
    }
  }, [])

  const startListening = useCallback((onTranscript: (text: string) => void) => {
    if (!sttSupported) return
    const Rec = window.SpeechRecognition || window.webkitSpeechRecognition
    const recognition = new Rec()
    recognition.lang = 'en-IN' // Handles both Indian English & Hinglish nicely
    recognition.interimResults = false
    recognition.maxAlternatives = 1

    recognition.onstart = () => setListening(true)
    recognition.onend = () => setListening(false)
    recognition.onerror = () => setListening(false)
    recognition.onresult = (event: any) => {
      const transcript = event.results?.[0]?.[0]?.transcript
      if (transcript) onTranscript(transcript)
    }

    recRef.current = recognition
    try {
      recognition.start()
    } catch {
      setListening(false)
    }
  }, [sttSupported])

  const stopListening = useCallback(() => {
    try {
      recRef.current?.stop()
    } catch {
      // noop
    }
    setListening(false)
  }, [])

  const speak = useCallback(
    (text: string) => {
      if (!ttsEnabled || !ttsSupported || !text) return
      try {
        window.speechSynthesis.cancel()
        const clean = text.replace(/[*_`#]/g, '').replace(/₹/g, 'rupees ').slice(0, 420)
        const utter = new SpeechSynthesisUtterance(clean)
        utter.lang = 'en-IN'
        utter.rate = 1.05
        window.speechSynthesis.speak(utter)
      } catch {
        // noop
      }
    },
    [ttsEnabled, ttsSupported]
  )

  return { sttSupported, ttsSupported, listening, ttsEnabled, setTtsEnabled, startListening, stopListening, speak }
}

import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { api, type Culture, type Explanation, type Segment } from './api'

interface Props {
  segment: Segment
  sentence: string
  anchor: HTMLElement
  culture: Culture | null
  inReview: boolean
  onMark: (on: boolean) => void
  onClose: () => void
}

export function WordCard({ segment, sentence, anchor, culture, inReview, onMark, onClose }: Props) {
  const card = useRef<HTMLDivElement>(null)
  const [answer, setAnswer] = useState<Explanation | null>(null)
  const [problem, setProblem] = useState('')
  const isName = segment.kind === 'name'
  // The tutor would give the mystery away.
  const expression = culture?.said === segment.text ? culture : null
  const askTutor = !isName && !expression

  useEffect(() => {
    if (!askTutor) return
    let current = true
    api.tutor(segment.text, sentence).then(
      (a) => current && setAnswer(a),
      (e: Error) => current && setProblem(e.message),
    )
    return () => {
      current = false
    }
  }, [segment.text, sentence, askTutor])

  // Below the word when it fits, above it otherwise, never off screen.
  useLayoutEffect(() => {
    const place = () => {
      const box = card.current
      if (!box) return
      const word = anchor.getBoundingClientRect()
      const left = word.left + word.width / 2 - box.offsetWidth / 2
      const below = word.bottom + 8
      const fits = below + box.offsetHeight < innerHeight - 8
      box.style.left = `${Math.max(12, Math.min(left, innerWidth - box.offsetWidth - 12))}px`
      box.style.top = `${fits ? below : Math.max(8, word.top - box.offsetHeight - 8)}px`
    }
    place()
    addEventListener('scroll', place, { passive: true })
    addEventListener('resize', place)
    return () => {
      removeEventListener('scroll', place)
      removeEventListener('resize', place)
    }
  }, [anchor, answer, problem])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      onClose()
      anchor.focus()
    }
    const onDown = (e: PointerEvent) => {
      const target = e.target as Element
      if (!card.current?.contains(target) && !target.closest('.word')) onClose()
    }
    addEventListener('keydown', onKey)
    addEventListener('pointerdown', onDown)
    return () => {
      removeEventListener('keydown', onKey)
      removeEventListener('pointerdown', onDown)
    }
  }, [anchor, onClose])

  return (
    <div className="card" ref={card} role="dialog" aria-label={`Palavra ${segment.text}`}>
      <p className="titlebar">
        <span>Dicionário</span>
        <button className="close" aria-label="Fechar" onClick={() => { onClose(); anchor.focus() }}>×</button>
      </p>
      <p className="card-word">
        <strong lang="zh-CN">{segment.text}</strong> <span>{segment.pinyin}</span>
      </p>
      {isName && <p>Nome de personagem.</p>}
      {expression && (
        <p>
          {expression.revealed?.meaning ?? 'O que será que quer dizer? A história vai contar no próximo capítulo.'}
        </p>
      )}
      {answer && (
        <>
          <p className="meaning">{answer.meaning}</p>
          <p>{answer.explanation}</p>
        </>
      )}
      {askTutor && !answer && !problem && <p className="status" role="status">Perguntando ao tutor…</p>}
      {problem && <p className="problem">{problem}</p>}
      {segment.meanings && segment.meanings.length > 0 && (
        <p className="dictionary" lang="en">{segment.meanings.join('; ')}</p>
      )}
      {!isName && (
        <button className="mark" aria-pressed={inReview} onClick={() => onMark(!inReview)}>
          {inReview ? 'Na revisão, remover' : 'Marcar para revisar'}
        </button>
      )}
    </div>
  )
}

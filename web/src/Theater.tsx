import { useEffect, useMemo, useState } from 'react'
import { plain, type Chapter, type Culture, type Level } from './api'
import { Behind, Quiz, TheEnd } from './Culture'
import { Line, type Picked } from './Line'
import { toBeats } from './scene'
import { Stage } from './Stage'
import { hasVoice, useVoice } from './voice'
import { Writing } from './Writing'

interface Props {
  chapter: Chapter
  premise: string
  names: string[]
  level: Level
  pinyin: boolean
  translation?: string[]
  voice: boolean
  busy: boolean
  revealed: Culture['revealed']
  isLast: boolean
  picked: Picked | null
  onPick: (p: Picked | null) => void
  onChoose: (choice: number) => void
  onNext?: () => void // set when a later chapter already exists
}

/** The chapter as a visual novel: one line at a time, then the choices. */
export function Theater(props: Props) {
  const { chapter, premise, names, level, pinyin, translation, voice, busy, revealed, isLast, picked, onPick, onChoose, onNext } = props
  const beats = useMemo(() => toBeats(chapter.sentences, premise, names), [chapter, premise, names])
  const [at, setAt] = useState(0)
  const { say, stop, speaking } = useVoice()
  const atEnd = at >= beats.length
  const beat = beats[Math.min(at, beats.length - 1)]

  useEffect(() => {
    if (voice && !atEnd && !busy) say(plain(beat.shown), beat.actor)
    else stop()
  }, [voice, atEnd, busy, beat, say, stop])

  function move(step: number) {
    onPick(null)
    setAt((n) => Math.max(0, Math.min(beats.length, n + step)))
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (busy || (e.target as Element).closest('button, a, textarea') && e.key === ' ') return
      if (e.key === 'ArrowRight' || e.key === ' ') {
        e.preventDefault()
        move(1)
      } else if (e.key === 'ArrowLeft') move(-1)
    }
    addEventListener('keydown', onKey)
    return () => removeEventListener('keydown', onKey)
  })

  const words = useMemo(() => chapter.sentences.flat().filter((s) => s.kind), [chapter])

  return (
    <main className="theater">
      <div className="screen" onClick={() => !atEnd && (picked ? onPick(null) : move(1))}>
        <Stage {...beat} speaker={atEnd ? undefined : beat.actor} talking={speaking} />
        <div className="progress" aria-hidden="true">
          <span style={{ width: `${(Math.min(at + 1, beats.length) / beats.length) * 100}%` }} />
        </div>

        {!atEnd && (
          <div className={beat.speaker ? 'box' : 'box narration'} key={at}>
            {beat.speaker && (
              <p className="speaker" lang="zh-CN">
                {beat.speaker}
                {beat.thought && <small lang="pt-BR"> pensando</small>}
              </p>
            )}
            <p className="spoken" aria-live="polite">
              <Line line={beat.shown} sentence={plain(beat.line)} pinyin={pinyin} active={picked?.anchor} onPick={onPick} />
            </p>
            {translation && <p className="translation">{translation[at]}</p>}
            <div className="controls">
              <button disabled={at === 0} onClick={(e) => { e.stopPropagation(); move(-1) }}>Voltar</button>
              {hasVoice && (
                <button onClick={(e) => { e.stopPropagation(); say(plain(beat.shown), beat.actor) }}>Ouvir</button>
              )}
              <span className="quiet">{at + 1} de {beats.length}</span>
              <button className="primary" onClick={(e) => { e.stopPropagation(); move(1) }}>Continuar</button>
            </div>
          </div>
        )}

        {atEnd && (
          <div className="box ending">
            {busy ? (
              <Writing level={level} words={words} />
            ) : (
              <>
                {isLast ? (
                  revealed ? <Quiz card={revealed} /> : <TheEnd />
                ) : (
                  <h2>{chapter.choice === null ? 'O que acontece agora?' : 'Você escolheu'}</h2>
                )}
                <ul className="options-list" hidden={isLast}>
                  {chapter.choices.map((line, i) => (
                    <li key={i} className={chapter.choice === i ? 'chosen' : ''}>
                      <div>
                        <Line line={line} sentence={plain(line)} pinyin={pinyin} active={picked?.anchor} onPick={onPick} />
                        {translation && <p className="translation">{translation[chapter.sentences.length + i]}</p>}
                      </div>
                      {chapter.choice === null && (
                        <button className="primary" aria-label={`Escolher: ${plain(line)}`} onClick={() => onChoose(i)}>
                          Escolher
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
                {revealed && <Behind card={revealed} />}
                <div className="controls">
                  <button onClick={() => { onPick(null); setAt(0) }}>Rever a cena</button>
                  {onNext && <button className="primary" onClick={onNext}>Próximo capítulo</button>}
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </main>
  )
}

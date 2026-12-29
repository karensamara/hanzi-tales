import { useMemo, useState } from 'react'
import type { Culture, Joke } from './api'

type Card = NonNullable<Culture['revealed']>

/** The story behind the expression, with where we know it from. */
export function Behind({ card }: { card: Card }) {
  const { origin } = card
  return (
    <details className="behind">
      <summary>
        O que está por trás de <span lang="zh-CN">{card.said}</span>
      </summary>
      <p className="meaning">{card.meaning}</p>
      <p>{card.use}</p>
      {card.rest && (
        <p>
          Completo: <span lang="zh-CN">{card.said}，{card.rest}</span>
        </p>
      )}
      <ol>
        {card.beats.map((beat) => (
          <li key={beat}>{beat}</li>
        ))}
      </ol>
      {origin.excerpt && <blockquote lang="zh-CN">{origin.excerpt}</blockquote>}
      <p className="quiet">
        Fonte: <a href={origin.url} target="_blank" rel="noreferrer">{origin.work}</a>
        {origin.date && `, ${origin.date}`}
      </p>
      {origin.note && <p className="quiet">{origin.note}</p>}
    </details>
  )
}

/** The ending: does the reader know when to say it? */
export function Quiz({ card }: { card: Card }) {
  const [picked, setPicked] = useState<string | null>(null)
  const options = useMemo(() => [card.quiz.right, ...card.quiz.wrong].sort(), [card])
  const right = picked === card.quiz.right
  return (
    <div className="final-quiz">
      <h2>
        Quando você diria <span lang="zh-CN">{card.said}</span>?
      </h2>
      <div className="options">
        {options.map((o) => (
          <button
            key={o}
            disabled={right}
            className={picked !== o ? '' : right ? 'right' : 'wrong'}
            onClick={() => setPicked(o)}
          >
            {o}
          </button>
        ))}
      </div>
      <p role="status">
        {picked && (right ? 'Isso! Agora você entende a frase e o que ela carrega.' : 'Ainda não. Pense na história e tente outra.')}
      </p>
    </div>
  )
}

export function TheEnd() {
  return (
    <>
      <h2>Fim</h2>
      <p>
        Você leu a história inteira. <a className="again" href="#">Começar outra</a>
      </p>
    </>
  )
}

/** 完 closes old Chinese books and films. */
export function JokeEnd({ joke }: { joke: Joke }) {
  const { origin } = joke
  return (
    <>
      <h2>
        <span lang="zh-CN">完</span> (wán, fim)
      </h2>
      <details className="behind">
        <summary>Ver a piada original</summary>
        <blockquote lang="zh-CN">{joke.original}</blockquote>
        <p>{origin.translation}</p>
        <p className="quiet">
          Fonte: <a href={origin.url} target="_blank" rel="noreferrer">{origin.work}</a>, {origin.date}
        </p>
      </details>
    </>
  )
}

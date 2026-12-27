import { useEffect, useState } from 'react'
import { api, type Level, type Segment } from './api'

const BASICS: Segment[] = [
  ['猫', 'māo'], ['茶', 'chá'], ['朋友', 'péngyou'], ['学校', 'xuéxiào'], ['谢谢', 'xièxie'],
  ['今天', 'jīntiān'], ['水', 'shuǐ'], ['谁', 'shéi'], ['高兴', 'gāoxìng'], ['家', 'jiā'],
].map(([text, pinyin]) => ({ text, pinyin, kind: 'known' }))

const shuffle = <T,>(items: T[]) =>
  items.map((item) => ({ item, key: Math.random() })).sort((a, b) => a.key - b.key).map((x) => x.item)

interface Question {
  word: Segment
  options: Segment[]
}

/** The chapter's own words first, then others of the level. */
function drawDeck(words: Segment[], pool: Segment[]): Question[] {
  const own = words.filter((w) => w.pinyin && (w.kind === 'known' || w.kind === 'new'))
  const seen = new Set<string>()
  const unique = [...shuffle(own), ...shuffle(pool)].filter((w) => {
    const isNew = !seen.has(w.text) && !seen.has(w.pinyin!)
    seen.add(w.text).add(w.pinyin!)
    return isNew
  })
  return unique.map((word) => {
    const others = shuffle(unique.filter((w) => w !== word))
    // Same length first: otherwise the length gives the answer away.
    const alike = others.filter((w) => w.text.length === word.text.length)
    const rest = others.filter((w) => w.text.length !== word.text.length)
    return { word, options: shuffle([word, ...[...alike, ...rest].slice(0, 2)]) }
  })
}

/** The wait for a chapter, spent on a quick reading game. */
export function Writing({ level, words = [], first = false }: { level: Level; words?: Segment[]; first?: boolean }) {
  const [seconds, setSeconds] = useState(0)
  const [round, setRound] = useState(0)
  const [picked, setPicked] = useState<string | null>(null)
  const [score, setScore] = useState(0)
  // Drawn once: the clock re-renders every second and must not change the question.
  const [start] = useState({ level, words })
  const [deck, setDeck] = useState<Question[]>([])

  useEffect(() => {
    let current = true
    const draw = (pool: Segment[]) => current && setDeck(drawDeck(start.words, pool))
    api.quiz(start.level).then(draw, () => draw(BASICS))
    return () => {
      current = false
    }
  }, [start])

  const question = deck.length > 0 ? deck[round % deck.length] : null
  const word = question?.word

  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    if (picked === null || !word) return
    const timer = setTimeout(() => {
      setPicked(null)
      setRound((r) => r + 1)
    }, picked === word.pinyin ? 700 : 1600)
    return () => clearTimeout(timer)
  }, [picked, word])

  return (
    <div className="writing">
      <p role="status">Escrevendo o capítulo e conferindo cada palavra…</p>
      <div className="loading" aria-hidden="true"><span /></div>
      <p className="quiet" aria-hidden="true">{seconds}s, costuma levar {first ? 'de 1 a 3 minutos, porque a história inteira é planejada antes' : 'cerca de 1 minuto'}</p>
      {question && word && <div className="quiz">
        <p>
          Enquanto isso: como se lê <strong lang="zh-CN">{word.text}</strong>?
        </p>
        <div className="options">
          {question.options.map((o) => (
            <button
              type="button"
              key={o.pinyin}
              disabled={picked !== null}
              className={picked === null ? '' : o === word ? 'right' : picked === o.pinyin ? 'wrong' : ''}
              onClick={() => {
                setPicked(o.pinyin!)
                if (o === word) setScore((s) => s + 1)
              }}
            >
              {o.pinyin}
            </button>
          ))}
        </div>
        <p className="quiet">{score} {score === 1 ? 'acerto' : 'acertos'}</p>
      </div>}
    </div>
  )
}

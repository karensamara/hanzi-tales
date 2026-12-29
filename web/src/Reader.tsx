import { useEffect, useState } from 'react'
import { api, plain, type Story } from './api'
import { Behind, Quiz, TheEnd } from './Culture'
import { Line, type Picked } from './Line'
import { useSetting } from './settings'
import { Theater } from './Theater'
import { TracePanel } from './TracePanel'
import { hasVoice } from './voice'
import { WordCard } from './WordCard'
import { Writing } from './Writing'

export function Reader({ story, onChange }: { story: Story; onChange: (s: Story) => void }) {
  const [number, setNumber] = useState(story.chapters.length)
  const [pinyin, setPinyin] = useSetting('pinyin', true)
  const [translate, setTranslate] = useSetting('translate', false)
  const [voice, setVoice] = useSetting('voice', false)
  const [asText, setAsText] = useSetting('text', false)
  const [trace, setTrace] = useSetting('trace', false)
  const [translations, setTranslations] = useState<Record<number, string[]>>({})
  const [review, setReview] = useState<string[]>([])
  const [picked, setPicked] = useState<Picked | null>(null)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')

  const chapter = story.chapters[number - 1]
  const revealed = number > 1 ? (story.culture?.revealed ?? null) : null
  const isLast = story.finished && number === story.chapters.length
  const translation = translate ? translations[chapter.id] : undefined

  useEffect(() => {
    api.review().then(setReview, (e: Error) => setProblem(e.message))
  }, [])

  useEffect(() => {
    if (!translate || translations[chapter.id]) return
    let current = true
    api.translation(chapter.id).then(
      (t) => setTranslations((all) => ({ ...all, [chapter.id]: t })),
      (e: Error) => current && setProblem(e.message),
    )
    return () => {
      current = false
    }
  }, [translate, chapter.id, translations])

  function goTo(n: number) {
    setNumber(n)
    setPicked(null)
    setProblem('')
    scrollTo(0, 0)
  }

  async function choose(choice: number) {
    setBusy(true)
    setPicked(null)
    setProblem('')
    try {
      const updated = await api.next(story.id, chapter.number, choice)
      onChange(updated)
      goTo(updated.chapters.length)
    } catch (e) {
      setProblem((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function mark(word: string, on: boolean) {
    try {
      setReview(await api.mark(word, on))
    } catch (e) {
      setProblem((e as Error).message)
    }
  }

  const toggles: [string, boolean, (on: boolean) => void][] = [
    ['Pinyin', pinyin, setPinyin],
    ['Tradução', translate, setTranslate],
    ...(hasVoice && !asText ? [['Voz', voice, setVoice] as [string, boolean, (on: boolean) => void]] : []),
    ['Texto', asText, setAsText],
    ['Bastidores', trace, setTrace],
  ]

  return (
    <div className={trace ? 'layout with-trace' : 'layout'}>
      <p className="titlebar">
        <span>{story.culture?.said ?? story.premise} (HSK {story.level})</span>
        <a href="#" className="close" aria-label="Fechar e voltar ao início">×</a>
      </p>
      <header className="bar">
        <a href="#" className="home-link">« Início</a>
        <nav className="chapters" aria-label="Capítulos">
          {story.chapters.map((c) => (
            <button
              key={c.id}
              aria-current={c.number === number ? 'page' : undefined}
              aria-label={`Capítulo ${c.number}`}
              disabled={busy}
              onClick={() => goTo(c.number)}
            >
              {c.number}
            </button>
          ))}
        </nav>
        <div className="toggles">
          {toggles.map(([label, on, set]) => (
            <button key={label} aria-pressed={on} onClick={() => { setPicked(null); set(!on) }}>{label}</button>
          ))}
        </div>
      </header>

      <div className="content">
        {problem && <p className="problem banner" role="alert">{problem}</p>}
        {!chapter.trace.passed && <p className="status banner" role="status">Esta cena pode ter palavras acima do seu nível. Clique nelas para ver o significado.</p>}
        {translate && !translation && !problem && <p className="status banner" role="status">Traduzindo…</p>}
        {asText ? (
          <main className="page reader">
            <h1>Capítulo {chapter.number}</h1>
            <p className="quiet">HSK {story.level}. {story.premise}</p>
            <div className={pinyin ? 'text with-pinyin' : 'text'}>
              {chapter.sentences.map((line, i) => (
                <p key={i}>
                  <Line line={line} sentence={plain(line)} pinyin={pinyin} active={picked?.anchor} onPick={setPicked} />
                  {translation && <span className="translation">{translation[i]}</span>}
                </p>
              ))}
            </div>
            {revealed && <Behind card={revealed} />}
            {!isLast && <h2>{chapter.choice === null ? 'O que acontece agora?' : 'Você escolheu'}</h2>}
            {isLast ? (
              revealed ? <Quiz card={revealed} /> : <TheEnd />
            ) : busy ? (
              <Writing level={story.level} words={chapter.sentences.flat()} />
            ) : (
              <ul className="options-list">
                {chapter.choices.map((line, i) => (
                  <li key={i} className={chapter.choice === i ? 'chosen' : ''}>
                    <div>
                      <Line line={line} sentence={plain(line)} pinyin={pinyin} active={picked?.anchor} onPick={setPicked} />
                      {translation && <p className="translation">{translation[chapter.sentences.length + i]}</p>}
                    </div>
                    {chapter.choice === null && (
                      <button className="primary" aria-label={`Escolher: ${plain(line)}`} onClick={() => choose(i)}>Escolher</button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </main>
        ) : (
          <Theater
            key={chapter.id}
            chapter={chapter}
            premise={story.premise}
            names={story.names}
            level={story.level}
            pinyin={pinyin}
            translation={translation}
            voice={voice}
            busy={busy}
            revealed={revealed}
            joke={story.joke}
            isLast={isLast}
            picked={picked}
            onPick={setPicked}
            onChoose={choose}
            onNext={number < story.chapters.length ? () => goTo(number + 1) : undefined}
          />
        )}
      </div>

      {trace && <TracePanel trace={chapter.trace} />}
      {picked && (
        <WordCard
          key={`${picked.segment.text}|${picked.sentence}`}
          segment={picked.segment}
          sentence={picked.sentence}
          anchor={picked.anchor}
          culture={story.culture && { ...story.culture, revealed }}
          inReview={review.includes(picked.segment.text)}
          onMark={(on) => mark(picked.segment.text, on)}
          onClose={() => setPicked(null)}
        />
      )}
    </div>
  )
}

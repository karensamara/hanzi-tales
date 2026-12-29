import { useEffect, useRef, useState, type FormEvent, type MouseEvent } from 'react'
import { api, LEVELS, type CultureSummary, type JokeSummary, type Story, type StorySummary } from './api'
import { cover } from './scene'
import { useLevel } from './settings'
import { Stage } from './Stage'
import { Writing } from './Writing'

const IDEAS: [string, string][] = [
  ['Mistério', 'À noite, alguém deixa uma caixa na porta de 小明'],
  ['Romance', '小红 gosta de um colega da escola, mas não consegue falar com ele'],
  ['Aventura', '小明 e 小红 pegam o trem errado'],
  ['Comédia', 'O gato de 小红 rouba comida do restaurante'],
]

const ABOUT = {
  1: 'Cerca de 300 palavras, frases curtas',
  2: 'Cerca de 500 palavras, frases um pouco maiores',
  3: 'Cerca de 1000 palavras, cenas mais longas',
}

// The hash is the story id, so section links scroll without touching it.
function jump(e: MouseEvent<HTMLAnchorElement>) {
  e.preventDefault()
  document.querySelector(e.currentTarget.hash)?.scrollIntoView()
}

function Cover({ premise }: { premise: string }) {
  return (
    <div className="cover">
      <Stage {...cover(premise)} />
    </div>
  )
}

export function Home({ error, onStart }: { error: string; onStart: (s: Story) => void }) {
  const [level, setLevel] = useLevel()
  const [premise, setPremise] = useState('')
  const [names, setNames] = useState(['小明', '小红'])
  const [stories, setStories] = useState<StorySummary[]>([])
  const [culture, setCulture] = useState<CultureSummary[]>([])
  const [jokes, setJokes] = useState<JokeSummary[]>([])
  const [writing, setWriting] = useState('')
  const [problem, setProblem] = useState(error)
  const wait = useRef<HTMLDivElement>(null)

  useEffect(() => {
    api.stories().then(setStories, (e: Error) => setProblem(e.message))
    api.jokes().then(setJokes, (e: Error) => setProblem(e.message))
    api.culture().then(setCulture, (e: Error) => setProblem(e.message))
  }, [])

  useEffect(() => {
    if (writing) wait.current?.scrollIntoView({ block: 'center' })
  }, [writing])

  async function start(text: string, request = () => api.start(text, level)) {
    setWriting(text)
    setProblem('')
    try {
      onStart(await request())
    } catch (e) {
      setProblem((e as Error).message)
      setWriting('')
    }
  }

  async function openJoke(id: string) {
    setProblem('')
    try {
      onStart(await api.openJoke(id))
    } catch (e) {
      setProblem((e as Error).message)
    }
  }

  if (writing) {
    return (
      <main className="window waiting" ref={wait}>
        <p className="titlebar"><span>Criando a sua história</span></p>
        <div className="window-body">
          <Cover premise={writing} />
          <h1>{writing}</h1>
          <Writing first level={level} />
        </div>
      </main>
    )
  }

  const chapters = stories.reduce((sum, s) => sum + s.chapters, 0)

  return (
    <div className="portal">
      <header className="masthead">
        <Stage place="street" sky="night" weather="clear" cast={['小明', '小红', '猫']} mood="happy" />
        <div className="logo">
          <h1>HanziTales</h1>
          <p>Histórias em mandarim que você consegue ler</p>
        </div>
      </header>
      <nav className="menu" aria-label="Seções">
        {stories.length > 0 && <a href="#continuar" onClick={jump}>Continuar</a>}
        <a href="#piadas" onClick={jump}>Piadas</a>
        <a href="#ditados" onClick={jump}>Ditados</a>
        <a href="#ideias" onClick={jump}>Ideias</a>
        <a href="#criar" onClick={jump}>Criar a minha</a>
      </nav>
      <div className="marquee">
        <p>★ Bem-vindo(a) ao HanziTales!!! ★ Clique em qualquer palavra para saber o que ela quer dizer ★ As suas escolhas mudam a história ★ 加油！ ★</p>
      </div>

      <div className="columns">
        <aside>
          <section className="panel">
            <h2 id="level">Seu nível</h2>
            <div className="levels" role="radiogroup" aria-labelledby="level">
              {LEVELS.map((l) => (
                <label key={l}>
                  <input type="radio" name="level" checked={l === level} onChange={() => setLevel(l)} />
                  <strong>HSK {l}</strong>
                  <span>{ABOUT[l]}</span>
                </label>
              ))}
              <p className="quiet">Vale para as histórias novas.</p>
            </div>
          </section>
          <section className="panel counter">
            <h2>Contador</h2>
            <p>Capítulos criados:</p>
            <p className="digits" aria-label={String(chapters)}>
              {[...String(chapters).padStart(6, '0')].map((d, i) => <span key={i} aria-hidden="true">{d}</span>)}
            </p>
          </section>
          <p className="badges" aria-hidden="true">
            <span className="badge b1">汉字 <b>NOW!</b></span>
            <span className="badge b2">Melhor em <b>1024x768</b></span>
            <span className="badge b3">100% <b>sem pop-up</b></span>
          </p>
        </aside>

        <main>
          {problem && <p className="problem" role="alert">{problem}</p>}
          {stories.length > 0 && (
            <section className="panel" id="continuar">
              <h2>Continue de onde parou</h2>
              <ul className="covers">
                {stories.map((s) => (
                  <li key={s.id}>
                    <a href={`#${s.id}`}>
                      <Cover premise={s.premise} />
                      <strong>{s.premise}</strong>
                      <small>HSK {s.level}, {s.chapters === 1 ? '1 capítulo' : `${s.chapters} capítulos`}</small>
                    </a>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {jokes.length > 0 && (
            <section className="panel green" id="piadas">
              <h2>Piadas chinesas (<span lang="zh-CN">笑话</span>, xiàohua) <span className="new-tag" aria-hidden="true">NOVO!</span></h2>
              <p className="intro">Curtas, prontas e de verdade: uma delas tem mais de dois mil anos.</p>
              <ul className="covers">
                {jokes.map((j) => (
                  <li key={j.id}>
                    <button onClick={() => openJoke(j.id)}>
                      <Cover premise={j.cover} />
                      <strong className="said" lang="zh-CN">{j.title}</strong>
                      <span className="literal">{j.name}</span>
                      <small>HSK 1, {j.origin.date}</small>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {culture.length > 0 && (
            <section className="panel orange" id="ditados">
              <h2>O que os chineses dizem pela metade <span className="new-tag" aria-hidden="true">NOVO!</span></h2>
              <p className="intro">
                Você pode conhecer cada palavra e não entender a frase. Descubra a história por trás dela.
              </p>
              <ul className="covers">
                {culture.map((c) => (
                  <li key={c.id}>
                    <button onClick={() => start(c.premise, () => api.startCulture(c.id, level))}>
                      <Cover premise={c.premise} />
                      <strong className="said" lang="zh-CN">{c.said}</strong>
                      <span className="literal">“{c.literal}”</span>
                      <small>{c.kind === 'gíria' ? 'Gíria da internet' : c.kind === 'lenda' ? 'Lenda antiga' : 'Ditado em duas partes'}</small>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section className="panel" id="ideias">
            <h2>Comece uma história</h2>
            <ul className="covers">
              {IDEAS.map(([genre, idea]) => (
                <li key={idea}>
                  <button onClick={() => start(idea)}>
                    <Cover premise={idea} />
                    <strong>{idea}</strong>
                    <small>{genre}</small>
                  </button>
                </li>
              ))}
            </ul>
          </section>

          <section className="panel green" id="criar">
            <h2>Ou invente a sua</h2>
            <form onSubmit={(e: FormEvent) => { e.preventDefault(); void start(premise.trim(), () => api.start(premise.trim(), level, names)) }}>
              <label htmlFor="premise">Escreva em português. Pode citar um livro ou série que você ama.</label>
              <div className="names">
                {['Personagem de azul', 'Personagem de vermelho'].map((label, i) => (
                  <label key={label}>
                    {label}
                    <input
                      value={names[i]}
                      required
                      maxLength={20}
                      autoComplete="off"
                      onChange={(e) => setNames(names.map((n, j) => (j === i ? e.target.value : n)))}
                    />
                  </label>
                ))}
              </div>
              <div className="own">
                <input
                  id="premise"
                  value={premise}
                  minLength={3}
                  maxLength={300}
                  required
                  autoComplete="off"
                  placeholder="Alguém encontra uma carta sem nome…"
                  onChange={(e) => setPremise(e.target.value)}
                />
                <button className="primary">Começar</button>
              </div>
            </form>
          </section>
        </main>
      </div>
    </div>
  )
}

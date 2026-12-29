export type Kind = 'known' | 'new' | 'name' | 'leak'

export interface Segment {
  text: string
  kind?: Kind // absent for punctuation
  pinyin?: string
  meanings?: string[]
}

export interface Attempt {
  passed: boolean
  leaks: string[]
  leak_rate: number
  new_density: number
  seconds: number
  cost: number
  changes: { before: string; after: string }[]
}

export interface Trace {
  model: string
  passed: boolean
  error: string | null
  // Absent in chapters saved before the critic existed.
  critic?: {
    attempt: number
    seconds: number
    cost: number
    issues: { line: string; problem: string }[]
  } | null
  new: { word: string; used: boolean }[]
  review: { word: string; used: boolean }[]
  attempts: Attempt[]
}

export interface Chapter {
  id: number
  number: number
  choice: number | null
  sentences: Segment[][]
  choices: Segment[][]
  trace: Trace
}

export const LEVELS = [1, 2, 3] as const
export type Level = (typeof LEVELS)[number]

export interface CultureSummary {
  id: string
  kind: string
  said: string
  pinyin: string
  literal: string
  premise: string
}

export interface Culture {
  said: string
  pinyin: string
  literal: string
  // Null until the chapter that explains it.
  revealed: {
    said: string
    rest: string
    meaning: string
    use: string
    beats: string[]
    origin: { work: string; date: string | null; url: string; excerpt: string | null; note: string | null }
    quiz: { right: string; wrong: string[] }
  } | null
}

export interface JokeSummary {
  id: string
  title: string
  name: string
  cover: string
  origin: { date: string }
}

/** An old joke: it closes by itself, so it has no choices. */
export interface Joke {
  title: string
  original: string
  origin: { work: string; date: string; url: string; translation: string }
}

export interface Story {
  id: number
  premise: string
  names: string[]
  level: Level
  finished: boolean
  culture: Culture | null
  joke: Joke | null
  chapters: Chapter[]
}

export interface StorySummary {
  id: number
  premise: string
  level: Level
  chapters: number
}

export interface Explanation {
  meaning: string
  explanation: string
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new Error('Sem conexão com o servidor. O hanzi-web está rodando?')
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail : `Erro ${response.status}`)
  }
  return data
}

export const api = {
  stories: () => call<StorySummary[]>('/stories'),
  story: (id: number) => call<Story>(`/stories/${id}`),
  start: (premise: string, level: Level, names?: string[]) =>
    call<Story>('/stories', { premise, level, names }),
  culture: () => call<CultureSummary[]>('/culture'),
  startCulture: (card: string, level: Level) => call<Story>('/culture', { card, level }),
  jokes: () => call<JokeSummary[]>('/jokes'),
  openJoke: (joke: string) => call<Story>('/jokes', { joke }),
  next: (id: number, chapter: number, choice: number) =>
    call<Story>(`/stories/${id}/next`, { chapter, choice }),
  translation: (chapterId: number) => call<string[]>(`/chapters/${chapterId}/translation`),
  tutor: (word: string, sentence: string) => call<Explanation>('/tutor', { word, sentence }),
  quiz: (level: Level) => call<Segment[]>(`/quiz/${level}`),
  review: () => call<string[]>('/review'),
  mark: (word: string, on: boolean) => call<string[]>('/review', { word, on }),
}

export const plain = (line: Segment[]) => line.map((s) => s.text).join('')

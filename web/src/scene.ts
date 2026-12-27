import { plain, type Segment } from './api'

export type Place = 'street' | 'school' | 'home' | 'station' | 'shop' | 'restaurant' | 'hospital'
export type Sky = 'day' | 'night'
export type Weather = 'clear' | 'rain' | 'snow'
export type Mood = 'calm' | 'happy' | 'sad'

/** One tap of the story: what is said, by whom, and what the stage shows. */
export interface Beat {
  line: Segment[] // the full line, as written
  shown: Segment[] // without "小明说：“" when someone speaks
  speaker?: string
  actor?: string // the figure that speaks: names[0] is drawn as 小明, names[1] as 小红
  thought: boolean
  cast: string[]
  mood: Mood
  place: Place
  sky: Sky
  weather: Weather
}

const PLACES: [Place, RegExp][] = [
  ['hospital', /医院|医生/],
  ['station', /火车|车站|机场|飞机/],
  ['restaurant', /饭店|饭馆|餐厅|服务员/],
  ['shop', /商店|超市|市场/],
  ['school', /学校|教室|上课|同学/],
  ['home', /家里|在家|回家|到家|房间|床|睡觉|门口/],
]
const PEOPLE = ['小明', '小红', '老师', '妈妈', '爸爸', '奶奶', '爷爷', '医生', '服务员', '先生', '女士', '朋友', '同学', '弟弟', '哥哥', '姐姐', '妹妹']
const ANIMALS = ['猫', '狗']
const SPEECH = new Set(['说', '问', '想', '叫', '回答'])
const MAX_PEOPLE = 3

function placeIn(text: string): Place | undefined {
  return PLACES.find(([, words]) => words.test(text))?.[0]
}

// Speech can mention far away places, so only narration moves the stage.
const narration = (line: Segment[]) => plain(line).replace(/[“"][^”"]*[”"]?/g, '')

function speech(line: Segment[], actorOf: (word: string) => string): Pick<Beat, 'shown' | 'speaker' | 'actor' | 'thought'> {
  const whole = { shown: line, thought: false }
  const colon = line.findIndex((s) => !s.kind && s.text.includes('：'))
  if (colon < 1 || colon > 5) return whole
  const words = line.slice(0, colon).filter((s) => s.kind)
  const verb = words.at(-1)?.text ?? ''
  const speaker = words[0]?.text
  if (!SPEECH.has(verb) || !speaker || !PEOPLE.includes(actorOf(speaker))) return whole

  const opening = line[colon].text.replace(/^.*?：[“"]?/, '')
  const rest = line.slice(colon + 1)
  const last = rest.at(-1)
  if (last && !last.kind) rest[rest.length - 1] = { text: last.text.replace(/[”"]$/, '') }
  // Something after the closing quote: safer to show the line as written.
  if (rest.some((s) => !s.kind && s.text.includes('”'))) return whole
  return {
    shown: opening ? [{ text: opening }, ...rest] : rest,
    speaker,
    actor: actorOf(speaker),
    thought: verb === '想',
  }
}

export function toBeats(sentences: Segment[][], premise: string, names: string[]): Beat[] {
  const actorOf = (word: string) => ['小明', '小红'][names.indexOf(word)] ?? word
  const lines = sentences.map((line) => ({ line, ...speech(line, actorOf) }))
  let place = placeIn(sentences.map(narration).join('')) ??
    placeFromPremise(premise)
  let sky: Sky = 'day'
  let weather: Weather = 'clear'
  let cast: string[] = []

  return lines.map(({ line, shown, speaker, actor, thought }) => {
    const text = plain(line)
    const told = narration(line)
    place = placeIn(told) ?? place
    if (/晚上|夜/.test(told)) sky = 'night'
    else if (/早上|上午|中午|下午/.test(told)) sky = 'day'
    if (/下雨/.test(told)) weather = 'rain'
    else if (/下雪/.test(told)) weather = 'snow'
    const named = actor
      ? [actor]
      : line.map((s) => actorOf(s.text)).filter((w) => PEOPLE.includes(w) || ANIMALS.includes(w))
    // Whoever was named last stays; the oldest leaves when it gets crowded.
    cast = [...cast.filter((c) => !named.includes(c)), ...new Set(named)]
    const people = cast.filter((c) => PEOPLE.includes(c)).slice(-MAX_PEOPLE)
    const animals = cast.filter((c) => ANIMALS.includes(c)).slice(-1)
    cast = cast.filter((c) => people.includes(c) || animals.includes(c))
    const mood: Mood = /不高兴|哭|难过|对不起|生病|病了/.test(text)
      ? 'sad'
      : /高兴|喜欢|谢谢|太好了|笑|爱/.test(text)
        ? 'happy'
        : 'calm'
    // Fixed order, so nobody swaps sides between lines.
    const order = [...PEOPLE, ...ANIMALS]
    const onStage = [...cast].sort((a, b) => order.indexOf(a) - order.indexOf(b))
    return { line, shown, speaker, actor, thought, cast: onStage, mood, place, sky, weather }
  })
}

function placeFromPremise(premise: string): Place {
  if (/escola|school|aula|colega/i.test(premise)) return 'school'
  if (/trem|train|viag|estação/i.test(premise)) return 'station'
  if (/casa|porta|home|quarto/i.test(premise)) return 'home'
  if (/loja|mercado|shop/i.test(premise)) return 'shop'
  if (/restaurante|comida|jantar/i.test(premise)) return 'restaurant'
  if (/hospital|médic/i.test(premise)) return 'hospital'
  return 'street'
}

/** A cover for a story known only by its premise. */
export function cover(premise: string) {
  const cast = ['小明', '小红', '猫', '狗'].filter((c) => premise.includes(c))
  if (/gat[oa]/i.test(premise) && !cast.includes('猫')) cast.push('猫')
  if (/cachorr/i.test(premise) && !cast.includes('狗')) cast.push('狗')
  return {
    place: placeFromPremise(premise),
    sky: (/noite|mist|estranh|caixa|segredo/i.test(premise) ? 'night' : 'day') as Sky,
    weather: (/chuva|chov/i.test(premise) ? 'rain' : /neve/i.test(premise) ? 'snow' : 'clear') as Weather,
    cast: cast.length ? cast : ['小明', '小红'],
  }
}

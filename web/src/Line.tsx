import type { Segment } from './api'

export interface Picked {
  segment: Segment
  sentence: string
  anchor: HTMLElement
}

interface Unit {
  before: string
  segment?: Segment
  index: number
  after: string
}

// Keeps punctuation on the same row as its word: opening marks stick to the
// next word, everything else to the previous one.
function units(line: Segment[]): Unit[] {
  const out: Unit[] = []
  let before = ''
  line.forEach((segment, index) => {
    if (segment.kind) {
      out.push({ before, segment, index, after: '' })
      before = ''
      return
    }
    const open = segment.text.search(/[“‘「『（《]/)
    const split = open === -1 ? segment.text.length : open
    if (out.length) out[out.length - 1].after += segment.text.slice(0, split)
    else before += segment.text.slice(0, split)
    before += segment.text.slice(split)
  })
  if (before) out.push({ before, index: line.length, after: '' })
  return out
}

interface Props {
  line: Segment[]
  sentence: string // the whole sentence, for the tutor
  pinyin: boolean
  active?: HTMLElement
  onPick: (p: Picked) => void
}

export function Line({ line, sentence, pinyin, active, onPick }: Props) {
  return (
    <span lang="zh-CN">
      {units(line).map(({ before, segment, index, after }) => {
        const key = `${sentence}-${index}`
        return (
          <span key={index} className="unit">
            {before}
            {segment && (
              <button
                className={`word ${segment.kind}`}
                aria-expanded={active?.dataset.key === key}
                data-key={key}
                onClick={(e) => {
                  e.stopPropagation()
                  onPick({ segment, sentence, anchor: e.currentTarget })
                }}
              >
                {pinyin ? (
                  <ruby>
                    {segment.text}
                    <rt>{segment.pinyin}</rt>
                  </ruby>
                ) : (
                  segment.text
                )}
              </button>
            )}
            {after}
          </span>
        )
      })}
    </span>
  )
}

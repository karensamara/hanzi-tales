import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { STATIONS } from './stations'
import { SPEAKING } from './voice'
import { ENDED, loadYouTube, PAUSED, PLAYING, type Player } from './youtube'

const VOLUME = 40
const UNDER_VOICE = 8

/** The site radio of 2003. Nothing is requested from YouTube until it is on. */
export function Radio() {
  const [on, setOn] = useState(false)
  if (!on) {
    return (
      <button className="radio-switch" onClick={() => setOn(true)}>♫ Ligar o rádio</button>
    )
  }
  return <Receiver onClose={() => setOn(false)} />
}

function Receiver({ onClose }: { onClose: () => void }) {
  const [at, setAt] = useState({ station: 0, track: 0 })
  const [playing, setPlaying] = useState(false)
  const [ready, setReady] = useState(false)
  const [problem, setProblem] = useState('')
  const [volume, setVolume] = useState(VOLUME)
  const [speaking, setSpeaking] = useState(false)
  const [moved, setMoved] = useState({ x: 0, y: 0 })
  const box = useRef<HTMLElement>(null)
  const slot = useRef<HTMLDivElement>(null)
  const player = useRef<Player | null>(null)
  const failures = useRef(0)
  const station = STATIONS[at.station]
  const track = station.tracks[at.track]

  function tune(stationIndex: number, trackIndex: number) {
    const { tracks } = STATIONS[stationIndex]
    const next = { station: stationIndex, track: (trackIndex + tracks.length) % tracks.length }
    setAt(next)
    player.current?.loadVideoById(tracks[next.track].id)
  }
  const skip = (step: number) => tune(at.station, at.track + step)

  // The player outlives renders, so its events go through the latest skip.
  const latest = useRef({ skip, count: station.tracks.length })
  useEffect(() => {
    latest.current = { skip, count: station.tracks.length }
  })

  useEffect(() => {
    let current = true
    let mine: Player | null = null
    loadYouTube().then(
      (YT) => {
        if (!current || !slot.current) return
        // YouTube replaces this element, so React must not own it.
        const place = document.createElement('div')
        slot.current.append(place)
        mine = new YT.Player(place, {
          host: 'https://www.youtube-nocookie.com',
          width: '100%',
          height: '200',
          videoId: STATIONS[0].tracks[0].id,
          playerVars: { autoplay: 1, playsinline: 1, rel: 0 },
          events: {
            onReady: () => {
              if (!current) return
              player.current = mine
              setReady(true)
            },
            onStateChange: ({ data }) => {
              if (!current) return
              if (data === PLAYING) {
                failures.current = 0
                setProblem('')
                setPlaying(true)
              } else if (data === PAUSED) setPlaying(false)
              else if (data === ENDED) latest.current.skip(1)
            },
            onError: () => {
              if (!current) return
              failures.current += 1
              setPlaying(false)
              if (failures.current >= latest.current.count) {
                setProblem('Nenhuma música desta estação está disponível agora.')
                return
              }
              setProblem('Essa não está disponível, pulando…')
              latest.current.skip(1)
            },
          },
        })
      },
      (e: Error) => current && setProblem(e.message),
    )
    return () => {
      current = false
      player.current = null
      mine?.destroy()
    }
  }, [])

  useEffect(() => {
    const listen = (e: Event) => setSpeaking((e as CustomEvent<boolean>).detail)
    addEventListener(SPEAKING, listen)
    return () => removeEventListener(SPEAKING, listen)
  }, [])

  // The Mandarin voice is the lesson, so the music steps back for it.
  useEffect(() => {
    if (ready) player.current?.setVolume(speaking ? Math.min(volume, UNDER_VOICE) : volume)
  }, [ready, speaking, volume])

  function drag(e: PointerEvent<HTMLElement>) {
    if ((e.target as Element).closest('button') || !box.current) return
    const handle = e.currentTarget
    const rect = box.current.getBoundingClientRect()
    const from = { x: e.clientX, y: e.clientY }
    handle.setPointerCapture(e.pointerId)
    const move = (m: globalThis.PointerEvent) => {
      const x = Math.max(-rect.left, Math.min(m.clientX - from.x, innerWidth - rect.right))
      const y = Math.max(-rect.top, Math.min(m.clientY - from.y, innerHeight - rect.bottom))
      setMoved({ x: moved.x + x, y: moved.y + y })
    }
    handle.addEventListener('pointermove', move)
    const stop = () => handle.removeEventListener('pointermove', move)
    handle.addEventListener('pointerup', stop, { once: true })
    handle.addEventListener('pointercancel', stop, { once: true })
  }

  return (
    <aside className="window radio" ref={box} aria-label="Rádio" style={{ translate: `${moved.x}px ${moved.y}px` }}>
      <p className="titlebar" onPointerDown={drag}>
        <span>Rádio HanziTales</span>
        <button className="close" aria-label="Desligar o rádio" onClick={onClose}>×</button>
      </p>
      <div className="tube" ref={slot} />
      <div className="display">
        <p lang="zh-CN">{track.title}</p>
        <p>{track.by}</p>
      </div>
      <div className="deck">
        <button aria-label="Música anterior" disabled={!ready} onClick={() => skip(-1)}>|◀</button>
        <button
          aria-label={playing ? 'Pausar' : 'Tocar'}
          disabled={!ready}
          onClick={() => (playing ? player.current?.pauseVideo() : player.current?.playVideo())}
        >
          {playing ? '❚❚' : '▶'}
        </button>
        <button aria-label="Próxima música" disabled={!ready} onClick={() => skip(1)}>▶|</button>
        <input
          type="range"
          min={0}
          max={100}
          value={volume}
          aria-label="Volume"
          onChange={(e) => setVolume(Number(e.target.value))}
        />
      </div>
      <label>
        Estação
        <select
          value={at.station}
          disabled={!ready}
          onChange={(e) => {
            failures.current = 0
            setProblem('')
            tune(Number(e.target.value), 0)
          }}
        >
          {STATIONS.map((s, i) => <option key={s.name} value={i}>{s.name}</option>)}
        </select>
      </label>
      <p className="quiet" role="status">{problem || station.note}</p>
    </aside>
  )
}

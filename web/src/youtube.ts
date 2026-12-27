/** The few parts of YouTube's player API that the radio uses. */
export interface Player {
  loadVideoById(id: string): void
  playVideo(): void
  pauseVideo(): void
  setVolume(percent: number): void
  destroy(): void
}

interface Options {
  host: string
  width: string
  height: string
  videoId: string
  playerVars: Record<string, string | number>
  events: {
    onReady: () => void
    onStateChange: (e: { data: number }) => void
    onError: () => void
  }
}

declare global {
  interface Window {
    YT?: { Player: new (at: HTMLElement, options: Options) => Player }
    onYouTubeIframeAPIReady?: () => void
  }
}

export const ENDED = 0
export const PLAYING = 1
export const PAUSED = 2

let loading: Promise<NonNullable<Window['YT']>> | null = null

/** Fetched only when somebody turns the radio on. */
export function loadYouTube() {
  loading ??= new Promise((resolve, reject) => {
    window.onYouTubeIframeAPIReady = () => resolve(window.YT!)
    const script = document.createElement('script')
    script.src = 'https://www.youtube.com/iframe_api'
    script.onerror = () => {
      loading = null
      script.remove()
      reject(new Error('Sem sinal: não consegui falar com o YouTube.'))
    }
    document.head.append(script)
  })
  return loading
}

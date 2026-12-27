import { useEffect, useState } from 'react'
import { api, type Story } from './api'
import { Home } from './Home'
import { Reader } from './Reader'

const storyInUrl = () => Number(location.hash.slice(1)) || null

export function App() {
  const [story, setStory] = useState<Story | null>(null)
  const [id, setId] = useState(storyInUrl)
  const [error, setError] = useState('')

  useEffect(() => {
    const onChange = () => setId(storyInUrl())
    addEventListener('hashchange', onChange)
    return () => removeEventListener('hashchange', onChange)
  }, [])

  useEffect(() => {
    if (id === null || story?.id === id) return
    let current = true
    api.story(id).then(
      (s) => current && setStory(s),
      (e: Error) => {
        if (!current) return
        setError(e.message)
        location.hash = ''
      },
    )
    return () => {
      current = false
    }
  }, [id, story])

  if (id === null) {
    return (
      <Home
        error={error}
        onStart={(s) => {
          setError('')
          setStory(s)
          location.hash = String(s.id)
        }}
      />
    )
  }
  if (story?.id !== id) return <p className="status page">Abrindo a história…</p>
  return <Reader key={story.id} story={story} onChange={setStory} />
}

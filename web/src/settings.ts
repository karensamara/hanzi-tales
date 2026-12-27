import { useState } from 'react'
import { LEVELS, type Level } from './api'

/** A yes/no preference that survives a reload. */
export function useSetting(name: string, initial: boolean) {
  const [value, setValue] = useState(() => {
    const saved = localStorage.getItem(name)
    return saved === null ? initial : saved === '1'
  })
  function set(next: boolean) {
    localStorage.setItem(name, next ? '1' : '0')
    setValue(next)
  }
  return [value, set] as const
}

/** The reading level for new stories. */
export function useLevel() {
  const [level, setLevel] = useState<Level>(
    () => LEVELS.find((l) => String(l) === localStorage.getItem('level')) ?? 1,
  )
  function set(next: Level) {
    localStorage.setItem('level', String(next))
    setLevel(next)
  }
  return [level, set] as const
}

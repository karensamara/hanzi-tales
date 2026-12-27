import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import { Radio } from './Radio'
import './index.css'

// Labels refuse to play on a bare IP address, but accept localhost.
if (location.hostname === '127.0.0.1') {
  location.replace(location.href.replace('127.0.0.1', 'localhost'))
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Radio />
    <App />
  </StrictMode>,
)

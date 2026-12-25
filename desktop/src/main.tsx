import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import './index.css'

import App from './App.tsx'
import VaultGate from './components/VaultGate'

createRoot(
  document.getElementById('root')!
).render(

  <StrictMode>

    <VaultGate>

      <App />

    </VaultGate>

  </StrictMode>
)
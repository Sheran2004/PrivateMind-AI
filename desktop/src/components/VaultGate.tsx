import {
  useEffect,
  useState,
  useSyncExternalStore
} from 'react'

import type {
  ReactNode,
  FormEvent
} from 'react'

import {
  ShieldCheck,
  LockKeyhole,
  Eye,
  EyeOff,
  LoaderCircle,
  Lock
} from 'lucide-react'

import {
  subscribe,
  getSession,
  clearSession,
  unlockVault,
  lockVault,
  apiFetch
} from '../lib/vaultClient'

import './VaultGate.css'


interface VaultGateProps {
  children: ReactNode
}


export default function VaultGate({
  children
}: VaultGateProps) {

  const session = useSyncExternalStore(
    subscribe,
    getSession
  )

  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {

  if (!session) {
    return
  }

  const token = session

  let active = true
  let monitoring = false
  let activityPending = false
  let lastActivitySent = -Infinity

  const controller = new AbortController()

  async function monitorVault() {

    if (!active || monitoring) {
      return
    }

    monitoring = true

    try {

      const response = await window.fetch(
        '/api/v1/vault/status',
        {
          headers: {
            'X-Vault-Token': token
          },
          cache: 'no-store',
          redirect: 'error',
          signal: controller.signal
        }
      )

      if (!response.ok) {
        throw new Error('Vault unavailable')
      }

      const data = await response.json()

      if (
        active &&
        (
          !data.unlocked ||
          data.session_valid !== true
        )
      ) {
        clearSession(token)
      }

    } catch {

      if (active) {
        clearSession(token)
      }

    } finally {

      monitoring = false

    }
  }

  async function reportActivity(event: Event) {

    if (
      !active ||
      !event.isTrusted ||
      document.visibilityState !== 'visible' ||
      getSession() !== token ||
      activityPending
    ) {
      return
    }

    const now = performance.now()

    if (now - lastActivitySent < 5000) {
      return
    }

    lastActivitySent = now
    activityPending = true

    try {

      await apiFetch('/api/v1/vault/activity', {
        method: 'POST',
        signal: controller.signal
      })

    } catch {

      // Vault status monitoring handles connection loss.

    } finally {

      activityPending = false

    }
  }

  window.addEventListener(
    'pointerdown',
    reportActivity
  )

  window.addEventListener(
    'keydown',
    reportActivity
  )

  window.addEventListener(
    'wheel',
    reportActivity,
    { passive: true }
  )

  monitorVault()

  const timer = window.setInterval(
    monitorVault,
    3000
  )

  return () => {

    active = false

    controller.abort()

    window.clearInterval(timer)

    window.removeEventListener(
      'pointerdown',
      reportActivity
    )

    window.removeEventListener(
      'keydown',
      reportActivity
    )

    window.removeEventListener(
      'wheel',
      reportActivity
    )
  }

}, [session])


  async function handleUnlock(event: FormEvent) {

    event.preventDefault()

    if (!password || loading) {
      return
    }

    setError('')
    setLoading(true)

    try {

      await unlockVault(password)

    } catch (err) {

      setError(
        err instanceof Error
          ? err.message
          : 'Unable to connect to Secure Vault.'
      )

    } finally {

      setPassword('')
      setShowPassword(false)
      setLoading(false)
    }
  }


  if (session) {
    return <>{children}</>
  }


  return (

    <div className="vault-screen">

      <div className="vault-brand">

        <div className="vault-brand-icon">
          <ShieldCheck size={28} />
        </div>

        <div>
          <h2>PrivateMind AI</h2>
          <p>Personal AI Workspace</p>
        </div>

      </div>

      <div className="vault-card">

        <div className="vault-lock-icon">
          <LockKeyhole size={42} strokeWidth={1.6} />
        </div>

        <h1>Unlock your workspace</h1>

        <p className="vault-description">
          Enter your master password to access your
          encrypted conversations and documents.
        </p>

        <form onSubmit={handleUnlock}>

          <label htmlFor="vault-password">
            Master password
          </label>

          <div className="vault-password-container">

            <input
              id="vault-password"
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={event =>
                setPassword(event.target.value)
              }
              placeholder="Enter your master password"
              autoComplete="current-password"
              disabled={loading}
              maxLength={1024}
              required
            />

            <button
              type="button"
              className="vault-password-toggle"
              onClick={() =>
                setShowPassword(!showPassword)
              }
              aria-label={
                showPassword
                  ? 'Hide password'
                  : 'Show password'
              }
            >
              {showPassword
                ? <EyeOff size={19} />
                : <Eye size={19} />}
            </button>

          </div>

          {error && (
            <div className="vault-error" role="alert">
              {error}
            </div>
          )}

          <button
            className="vault-unlock-button"
            disabled={loading || !password}
            type="submit"
          >

            {loading
              ? <LoaderCircle
                  size={21}
                  className="vault-spinner"
                />
              : <LockKeyhole size={20} />
            }

            {loading
              ? 'Unlocking Secure Vault...'
              : 'Unlock PrivateMind'
            }

          </button>

        </form>

        <div className="vault-security-info">
          <ShieldCheck size={17} />
          AES-256-GCM · Scrypt
        </div>

        <p className="vault-footer">
            Your AI workspace runs locally on this device.
            Secure Vault automatically locks after inactivity.
        </p>

      </div>

    </div>
  )
}


export function VaultLockButton() {

  const [loading, setLoading] = useState(false)

  async function handleLock() {

    setLoading(true)

    try {

      await lockVault()

    } catch {

      window.alert(
        'Unable to confirm backend lock. Retry or stop the backend.'
      )

    } finally {

      setLoading(false)
    }
  }

  return (

    <button
      className="vault-lock-button"
      onClick={handleLock}
      disabled={loading}
      title="Lock Secure Vault"
    >

      <Lock size={17} />

      {loading ? 'Locking...' : 'Lock Vault'}

    </button>
  )
}
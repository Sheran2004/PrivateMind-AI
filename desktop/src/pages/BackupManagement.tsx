import { useCallback, useEffect, useState } from 'react'
import { Database, ShieldCheck, RefreshCw } from 'lucide-react'
import { apiFetch } from '../lib/vaultClient'

interface Backup {
  filename: string
  size_bytes: number
  modified_at: number
}

export default function BackupManagement() {

  const [backups, setBackups] = useState<Backup[]>([])
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  const loadBackups = useCallback(async () => {

    try {

      const response = await apiFetch('/api/v1/backups')

      if (!response.ok) {
        throw new Error('Unable to load backups.')
      }

      const data = await response.json()

      setBackups(data.backups)

    } catch {

      setError('Unable to load backups.')

    }

  }, [])

  useEffect(() => {

  let active = true

  const controller = new AbortController()

  apiFetch('/api/v1/backups', {
    signal: controller.signal
  })
    .then(async response => {

      if (!response.ok) {
        throw new Error('Unable to load backups.')
      }

      return response.json()

    })
    .then(data => {

      if (active) {
        setBackups(data.backups)
      }

    })
    .catch(() => {

      if (active) {
        setError('Unable to load backups.')
      }

    })

  return () => {

    active = false
    controller.abort()

  }

}, [])

  async function operate(filename?: string) {

    if (!password || loading) return

    setLoading(true)
    setError('')
    setNotice('')

    try {

      const response = await apiFetch(
        filename
          ? '/api/v1/backups/verify'
          : '/api/v1/backups/create',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify(
            filename
              ? { password, filename }
              : { password }
          )
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          data.detail || 'Backup operation failed.'
        )
      }

      setNotice(
        filename
          ? `Backup verified: ${filename}`
          : 'Encrypted backup created successfully.'
      )

      await loadBackups()

    } catch (err) {

      setError(
        err instanceof Error
          ? err.message
          : 'Backup operation failed.'
      )

    } finally {

      setPassword('')
      setLoading(false)

    }
  }

  return (

    <div className="dashboard">

      <section className="panel">

        <h2>
          <Database size={24} /> Backup Management
        </h2>

        <p className="muted">
          Create and verify encrypted Secure Vault backups.
        </p>

        <div style={{
          display: 'flex',
          gap: 12,
          flexWrap: 'wrap',
          marginTop: 24
        }}>

          <input
            type="password"
            className="backup-password"
            placeholder="Enter master password"
            autoComplete="current-password"
            value={password}
            maxLength={1024}
            disabled={loading}
            onChange={event =>
              setPassword(event.target.value)
            }
          />

          <button
            className="primary-button"
            disabled={!password || loading}
            onClick={() => operate()}
          >
            {loading ? 'Processing...' : 'Create Backup'}
          </button>

          <button
            className="secondary-button"
            disabled={loading}
            onClick={loadBackups}
          >
            <RefreshCw size={16} /> Refresh
          </button>

        </div>

        {notice && (
          <p className="green" role="status">
            {notice}
          </p>
        )}

        {error && (
          <p className="red" role="alert">
            {error}
          </p>
        )}

      </section>

      <section className="panel">

        <h3>Saved Backups ({backups.length})</h3>

        {backups.length === 0 && (
          <p className="muted">
            No backups available.
          </p>
        )}

        {backups.map(backup => (

          <div
            className="model-row"
            key={backup.filename}
          >

            <div className="model-icon">
              <ShieldCheck size={22} />
            </div>

            <div className="model-info">

              <strong style={{
                overflowWrap: 'anywhere'
              }}>
                {backup.filename}
              </strong>

              <small>
                {(backup.size_bytes / 1024).toFixed(2)} KB
                {' · '}
                {new Date(
                  backup.modified_at * 1000
                ).toLocaleString()}
              </small>

            </div>

            <button
              className="secondary-button"
              disabled={!password || loading}
              onClick={() =>
                operate(backup.filename)
              }
            >
              Verify
            </button>

          </div>
        ))}

        <p className="muted">
          Backups remain encrypted. Active vault restoration
          must be performed with the backend stopped.
        </p>

      </section>

    </div>

  )
}
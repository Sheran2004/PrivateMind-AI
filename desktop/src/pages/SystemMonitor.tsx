import { useEffect, useState } from 'react'
import {
  Cpu,
  Activity,
  Server,
  Zap,
  Download,
  Clock
} from 'lucide-react'

import {
  apiFetch as fetch,
  downloadMetrics
} from '../lib/vaultClient'

interface Hardware {
  ram_total_gb: number
  ram_available_gb: number
  ram_usage_percent: number
  gpu_available: boolean
  gpu_name: string | null
  vram_total_gb: number | null
  vram_available_gb: number | null
  gpu_usage_percent: number | null
}

interface ExecutionPlan {
  status: string
  mode: string
  model: string | null
  reason: string
  resources: Hardware
}

interface InferenceRun {
  id: number
  requested_model: string
  selected_model: string | null
  execution_mode: string
  status: string
  duration_seconds: number | null
  tokens_generated: number | null
  tokens_per_second: number | null
  peak_ram_used_gb: number | null
  peak_vram_used_gb: number | null
}

interface Summary {
  total_runs: number
  successful_runs: number | null
  failed_runs: number | null
  paused_runs: number | null
  average_duration: number | null
  average_tokens_per_second: number | null
}

async function getData<T>(path: string): Promise<T> {

  const response = await fetch(`/api/v1${path}`)

  if (!response.ok) {
    throw new Error('Unable to retrieve metrics')
  }

  return response.json()
}

function format(
  value: number | null | undefined,
  suffix = ''
) {
  return typeof value === 'number'
    ? `${value.toFixed(2)}${suffix}`
    : '—'
}

export default function SystemMonitor() {

  const [plan, setPlan] =
    useState<ExecutionPlan | null>(null)

  const [runs, setRuns] =
    useState<InferenceRun[]>([])

  const [summary, setSummary] =
    useState<Summary | null>(null)

  const [error, setError] = useState('')

  useEffect(() => {

    let active = true
    let pending = false

    async function refresh() {

      if (pending) return
      pending = true

      try {

        const [p, r, s] = await Promise.all([
          getData<ExecutionPlan>(
            '/system/adaptive-plan'
          ),
          getData<InferenceRun[]>(
            '/metrics/runs'
          ),
          getData<Summary>(
            '/metrics/summary'
          )
        ])

        if (active) {
          setPlan(p)
          setRuns(r)
          setSummary(s)
          setError('')
        }

      } catch {
        if (active) {
          setError('Unable to refresh system monitoring data.')
        }
      } finally {
        pending = false
      }
    }

    refresh()

    const timer = setInterval(refresh, 5000)

    return () => {
      active = false
      clearInterval(timer)
    }

  }, [])

  const hardware = plan?.resources

  return (
    <div className="monitor-page">

      <div className="monitor-heading">

        <div>
          <h1>AI Resource Monitor</h1>
          <p>
            Live hardware statistics and inference benchmarks.
          </p>
        </div>

        <button
            className="primary-btn"
            onClick={() => {
                void downloadMetrics().catch(() => {
                window.alert('Unable to export benchmark data.')
                })
            }}
            >
            <Download size={18} />
            Export CSV
        </button>

      </div>

      {error && (
        <div className="error-banner">{error}</div>
      )}

      <div className="stats-grid">

        <div className="stat-card">
          <div className="stat-label">
            <Activity size={19} />
            RAM Available
          </div>

          <h2>
            {format(hardware?.ram_available_gb, ' GB')}
          </h2>

          <span className="muted">
            Total: {format(hardware?.ram_total_gb, ' GB')}
          </span>
        </div>

        <div className="stat-card">
          <div className="stat-label">
            <Cpu size={19} />
            GPU Usage
          </div>

          <h2>
            {format(hardware?.gpu_usage_percent, '%')}
          </h2>

          <span className="muted">
            {hardware?.gpu_name || 'GPU data unavailable'}
          </span>
        </div>

        <div className="stat-card">
          <div className="stat-label">
            <Server size={19} />
            VRAM Available
          </div>

          <h2>
            {format(hardware?.vram_available_gb, ' GB')}
          </h2>

          <span className="muted">
            Total: {format(hardware?.vram_total_gb, ' GB')}
          </span>
        </div>

        <div className="stat-card">
          <div className="stat-label">
            <Zap size={19} />
            Auto Recommendation
          </div>

          <h2 className="monitor-mode">
            {plan?.mode || 'Unavailable'}
          </h2>

          <span className="muted">
            {plan?.model || 'No model recommended'}
          </span>
        </div>

      </div>

      <section className="panel monitor-plan">

        <h3>Adaptive Execution Decision</h3>

        <div className="service-row">
          Current recommendation

          <span className={
            plan?.status === 'ready'
              ? 'green'
              : 'red'
          }>
            {plan?.status || 'Unknown'}
          </span>
        </div>

        <p>{plan?.reason || 'Waiting for hardware data.'}</p>

      </section>

      <div className="stats-grid">

        <div className="stat-card">
          <div className="stat-label">
            Total Inferences
          </div>
          <h2>{summary?.total_runs ?? '—'}</h2>
        </div>

        <div className="stat-card">
          <div className="stat-label">
            Successful Runs
          </div>
          <h2>{summary?.successful_runs ?? 0}</h2>
        </div>

        <div className="stat-card">
          <div className="stat-label">
            <Clock size={18} />
            Average Latency
          </div>
          <h2>
            {format(summary?.average_duration, 's')}
          </h2>
        </div>

        <div className="stat-card">
          <div className="stat-label">
            <Zap size={18} />
            Average Generation Speed
          </div>

          <h2>
            {format(summary?.average_tokens_per_second)}
          </h2>

          <span className="muted">Tokens / second</span>
        </div>

      </div>

      <section className="panel">

        <h3>Inference History</h3>

        <p className="muted">
          Failed: {summary?.failed_runs ?? 0}
          {' · '}
          Paused: {summary?.paused_runs ?? 0}
        </p>

        <div className="monitor-table-wrapper">

          <table className="monitor-table">

            <thead>
              <tr>
                <th>ID</th>
                <th>Requested</th>
                <th>Selected Model</th>
                <th>Mode</th>
                <th>Status</th>
                <th>Latency</th>
                <th>Tokens</th>
                <th>Tokens/s</th>
                <th>Peak RAM</th>
                <th>Peak VRAM</th>
              </tr>
            </thead>

            <tbody>

              {runs.map(run => (
                <tr key={run.id}>
                  <td>{run.id}</td>
                  <td>{run.requested_model}</td>
                  <td>{run.selected_model || '—'}</td>
                  <td>{run.execution_mode}</td>

                  <td className={
                    run.status === 'success'
                      ? 'green'
                      : run.status === 'paused'
                      ? 'monitor-warning'
                      : 'red'
                  }>
                    {run.status}
                  </td>

                  <td>
                    {format(run.duration_seconds, 's')}
                  </td>

                  <td>{run.tokens_generated ?? '—'}</td>

                  <td>
                    {format(run.tokens_per_second)}
                  </td>

                  <td>
                    {format(run.peak_ram_used_gb, ' GB')}
                  </td>

                  <td>
                    {format(run.peak_vram_used_gb, ' GB')}
                  </td>
                </tr>
              ))}

              {runs.length === 0 && (
                <tr>
                  <td colSpan={10}>
                    No inference records yet.
                    Generate an AI response to begin.
                  </td>
                </tr>
              )}

            </tbody>

          </table>

        </div>

        <p className="muted">
          Peak memory values are sampled system-wide
          measurements, not isolated AI process measurements.
        </p>

      </section>

    </div>
  )
}
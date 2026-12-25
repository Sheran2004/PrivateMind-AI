import { useState } from 'react'

import {
  ShieldCheck,
  ScanSearch,
  AlertTriangle,
  FileText,
  Copy,
  Check,
  Trash2,
  LoaderCircle,
  FlaskConical
} from 'lucide-react'

import { apiFetch } from '../lib/vaultClient'

import './PrivacyGuard.css'


interface Detection {

  category: string
  start: number
  end: number
}


interface ScanResult {

  sensitive_data_detected: boolean
  total_detections: number
  risk_score: number
  risk_level: string
  categories: Record<string, number>
  redacted_text: string
  detections: Detection[]
}


const CATEGORY_LABELS: Record<string, string> = {

  AADHAAR: 'Potential Aadhaar Number',
  PAN: 'Potential PAN Number',
  PHONE: 'Mobile Number',
  EMAIL: 'Email Address',
  CARD: 'Potential Payment Card',
  CREDENTIAL: 'Password or API Credential',
  TOKEN: 'Access Token',
  SENSITIVE: 'Overlapping Sensitive Data'
}


const SAMPLE_TEXT = `Email: demo@example.invalid
Phone: +91 9876543210
Aadhaar: 2345 6789 0123
PAN: ABCDE1234F
api_key=DEMO_SECRET_2026
Card: 4111 1111 1111 1111`


export default function PrivacyGuard() {

  const [input, setInput] = useState('')

  const [result, setResult] =
    useState<ScanResult | null>(null)

  const [loading, setLoading] = useState(false)

  const [error, setError] = useState('')

  const [copied, setCopied] = useState(false)


  async function scanContent() {

    if (!input.trim() || loading) {
      return
    }

    setLoading(true)
    setError('')
    setResult(null)
    setCopied(false)

    try {

      const response = await apiFetch(
        '/api/v1/privacy/scan',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            text: input
          })
        }
      )

      if (!response.ok) {

        throw new Error(
          'Unable to scan text. Check the local backend.'
        )
      }

      const data = await response.json()

      setResult(data)

    } catch (err) {

      setError(
        err instanceof Error
          ? err.message
          : 'Privacy scanning failed.'
      )

    } finally {

      setLoading(false)
    }
  }


  function clearContent() {

    setInput('')
    setResult(null)
    setError('')
    setCopied(false)
  }


  function loadSample() {

    setInput(SAMPLE_TEXT)
    setResult(null)
    setError('')
    setCopied(false)
  }


  async function copyRedacted() {

    if (!result) {
      return
    }

    try {

      await navigator.clipboard.writeText(
        result.redacted_text
      )

      setCopied(true)

    } catch {

      setError('Clipboard access unavailable.')
    }
  }


  return (

    <section className="pg-page">

      <div className="pg-heading">

        <div>

          <h1>PrivacyGuard Intelligence</h1>

          <p>
            Detect and redact sensitive information locally.
          </p>

        </div>

        <span className="pg-status">

          <ShieldCheck size={18} />

          Local Scanner

        </span>

      </div>


      <div className="pg-stats">

        <div className="pg-card">

          <div className="pg-stat-label">

            <ScanSearch size={20} />

            Total Detections

          </div>

          <strong>
            {result?.total_detections ?? '—'}
          </strong>

          <small>
            Sensitive spans in current scan
          </small>

        </div>


        <div className="pg-card">

          <div className="pg-stat-label">

            <AlertTriangle size={20} />

            Privacy Risk Score

          </div>

          <strong
            className={
              `pg-risk-${result?.risk_level ?? 'none'}`
            }
          >

            {result
              ? `${result.risk_score}/100`
              : '—'
            }

          </strong>

          <div className="pg-progress">

            <div
              className={
                `pg-fill-${result?.risk_level ?? 'none'}`
              }
              style={{
                width: `${result?.risk_score ?? 0}%`
              }}
            />

          </div>

        </div>


        <div className="pg-card">

          <div className="pg-stat-label">

            <ShieldCheck size={20} />

            Risk Classification

          </div>

          <strong
            className={
              `pg-capitalize pg-risk-${result?.risk_level ?? 'none'}`
            }
          >

            {result?.risk_level ?? 'Not scanned'}

          </strong>

          <small>Rule-based privacy assessment</small>

        </div>

      </div>


      {error && (

        <div className="pg-error" role="alert">

          {error}

        </div>

      )}


      <div className="pg-workspace">

        <div className="pg-card">

          <h2>

            <ScanSearch size={22} />

            Sensitive Information Scanner

          </h2>

          <p className="pg-description">

            Paste text to identify potentially sensitive
            information before using it with AI.

          </p>

          <textarea
            className="pg-textarea"
            value={input}
            onChange={event => {
              setInput(event.target.value)
              setResult(null)
              setCopied(false)
              setError('')
            }}
            placeholder="Paste text to scan..."
            disabled={loading}
            maxLength={100000}
          />

          <div className="pg-text-count">

            {input.length.toLocaleString()} / 100,000 characters

          </div>


          <div className="pg-actions">

            <button
              className="pg-primary"
              onClick={scanContent}
              disabled={loading || !input.trim()}
            >

              {loading

                ? <LoaderCircle
                    size={18}
                    className="pg-spinner"
                  />

                : <ShieldCheck size={18} />
              }

              {loading
                ? 'Scanning...'
                : 'Scan and Redact'
              }

            </button>


            <button
              className="pg-secondary"
              disabled={loading}
              onClick={loadSample}
            >

              <FlaskConical size={17} />

              Test Sample

            </button>


            <button
              className="pg-secondary"
              disabled={loading}
              onClick={clearContent}
            >

              <Trash2 size={17} />

              Clear

            </button>

          </div>

        </div>


        <div className="pg-card">

          <div className="pg-output-header">

            <h2>

              <FileText size={22} />

              Redacted Output

            </h2>

            <button
              className="pg-secondary"
              onClick={copyRedacted}
              disabled={!result}
            >

              {copied

                ? <Check size={17} />

                : <Copy size={17} />
              }

              {copied ? 'Copied' : 'Copy'}

            </button>

          </div>


          {result ? (

            <pre className="pg-output">

              {result.redacted_text}

            </pre>

          ) : (

            <div className="pg-empty">

              <ShieldCheck size={42} />

              <p>Scan text to view redacted output.</p>

            </div>

          )}

        </div>

      </div>


      <div className="pg-card pg-detections">

        <h2>

          <AlertTriangle size={22} />

          Detected Information Categories

        </h2>

        {result && result.total_detections > 0 ? (

          <div className="pg-table-wrapper">

            <table className="pg-table">

              <thead>

                <tr>

                  <th>Category</th>

                  <th>Occurrences</th>

                  <th>Action</th>

                </tr>

              </thead>

              <tbody>

                {Object.entries(result.categories).map(
                  ([category, count]) => (

                    <tr key={category}>

                      <td>

                        {CATEGORY_LABELS[category]
                          ?? category}

                      </td>

                      <td>{count}</td>

                      <td>

                        <span className="pg-redacted-badge">

                          Redacted

                        </span>

                      </td>

                    </tr>

                  )
                )}

              </tbody>

            </table>

          </div>

        ) : (

          <p className="pg-description">

            {result

              ? 'No supported sensitive patterns detected.'

              : 'No scan results yet.'
            }

          </p>

        )}

      </div>


      <div className="pg-notice">

        <ShieldCheck size={20} />

        <p>

          Scanning runs locally. Pattern-based detection
          may miss sensitive information or redact harmless
          values. Review the output before sharing it.

        </p>

      </div>

    </section>

  )
}
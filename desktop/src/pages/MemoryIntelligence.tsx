import { useEffect, useState } from 'react'
import {
  Brain,
  ShieldCheck,
  Save,
  Trash2,
  Search,
  Database
} from 'lucide-react'

import { apiFetch } from '../lib/vaultClient'
import './MemoryIntelligence.css'

interface MemoryItem {
  id: string
  content: string
  category: string
  created_at: string
}

interface MemoryStatus {
  enabled: boolean
  total_memories: number
  max_memories: number
  max_memory_length: number
}

interface IndexStatus {
  total_memories: number
  indexed_memories: number
  pending_memories: number
  progress_percent: number
  model: string
}

interface SearchResult extends MemoryItem {
  semantic_score: number
}

interface Snapshot {
  status: MemoryStatus
  index: IndexStatus
  memories: MemoryItem[]
}

const API = '/api/v1/memory'

async function request<T>(
  path: string,
  options?: RequestInit
): Promise<T> {

  const response = await apiFetch(
    `${API}${path}`,
    options
  )

  if (!response.ok) {

    const data = await response.json().catch(() => null)

    throw new Error(
      typeof data?.detail === 'string'
        ? data.detail
        : 'Memory request failed.'
    )
  }

  return response.json()
}

function jsonRequest(
  method: string,
  body: object
): RequestInit {

  return {
    method,
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(body)
  }
}

async function loadSnapshot(): Promise<Snapshot> {

  const [status, index, items] = await Promise.all([
    request<MemoryStatus>('/status'),
    request<IndexStatus>('/embeddings/status'),
    request<{ memories: MemoryItem[] }>('/items')
  ])

  return {
    status,
    index,
    memories: items.memories
  }
}

export default function MemoryIntelligence() {

  const [snapshot, setSnapshot] =
    useState<Snapshot | null>(null)

  const [content, setContent] = useState('')
  const [category, setCategory] = useState('general')
  const [query, setQuery] = useState('')

  const [results, setResults] =
    useState<SearchResult[] | null>(null)

  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const status = snapshot?.status
  const index = snapshot?.index
  const memories = snapshot?.memories ?? []

  useEffect(() => {

    let active = true

    loadSnapshot()
      .then(data => {
        if (active) setSnapshot(data)
      })
      .catch(err => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setBusy(false)
      })

    return () => {
      active = false
    }

  }, [])

  async function run(
    action: () => Promise<string>
  ) {

    if (busy) return

    setBusy(true)
    setError('')
    setNotice('')
    setResults(null)

    try {

      const message = await action()

      setNotice(message)

      setSnapshot(await loadSnapshot())

    } catch (err) {

      setError((err as Error).message)

    } finally {

      setBusy(false)
    }
  }

  async function toggleMemory() {

    await run(async () => {

      const enabled = !status?.enabled

      await request(
        '/settings',
        jsonRequest('PUT', { enabled })
      )

      return enabled
        ? 'Long-term memory enabled.'
        : 'Long-term memory disabled.'
    })
  }

  async function saveMemory() {

    if (!content.trim()) return

    await run(async () => {

      const result = await request<{
        created: boolean
      }>(
        '/items',
        jsonRequest('POST', {
          content,
          category
        })
      )

      setContent('')

      return result.created
        ? 'Memory saved. Index it to enable AI recall.'
        : 'This memory already exists.'
    })
  }

  async function deleteMemory(id: string) {

    if (!window.confirm('Delete this saved memory?')) {
      return
    }

    await run(async () => {

      await request(`/items/${id}`, {
        method: 'DELETE'
      })

      return 'Memory deleted.'
    })
  }

  async function indexMemories() {

    await run(async () => {

      const result = await request<{
        processed_memories: number
      }>(
        '/embeddings/index',
        jsonRequest('POST', { limit: 2 })
      )

      return `${result.processed_memories} memories indexed.`
    })
  }

  async function refresh() {

    await run(async () => {
      return 'Memory status refreshed.'
    })
  }

  async function search() {

    if (busy || !query.trim()) return

    setBusy(true)
    setError('')
    setNotice('')
    setResults(null)

    try {

      const data = await request<{
        results: SearchResult[]
        status: string
      }>(
        '/search',
        jsonRequest('POST', {
          query,
          limit: 3
        })
      )

      setResults(data.results)

    } catch (err) {

      setError((err as Error).message)

    } finally {

      setBusy(false)
    }
  }

  return (
    <div className="memory-page">

      <header className="memory-heading">
        <h1>
          <Brain size={30} />
          Memory Intelligence
        </h1>
        <p>Manage what PrivateMind remembers about you.</p>
      </header>

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}

      {notice && (
        <div className="memory-notice" role="status">
          {notice}
        </div>
      )}

      {busy && (
        <p className="muted" role="status">
          Processing locally...
        </p>
      )}

      <section className="panel memory-settings">

        <div>
          <h3>Long-Term Memory</h3>

          <p className="muted">
            Allow relevant saved memories to be used
            in new conversations.
          </p>
        </div>

        <button
          className={
            status?.enabled
              ? 'primary-button'
              : 'secondary-button'
          }
          disabled={busy || !status}
          aria-pressed={status?.enabled ?? false}
          onClick={toggleMemory}
        >
          {!status
            ? 'Unavailable'
            : status.enabled
              ? 'Memory ON'
              : 'Memory OFF'}
        </button>

      </section>

      <div className="memory-stats">

        <div className="panel">
          <span>Saved memories</span>
          <h2>{status?.total_memories ?? '--'}</h2>
          <small className="muted">
            Maximum {status?.max_memories ?? 500}
          </small>
        </div>

        <div className="panel">
          <span>Indexed memories</span>
          <h2>{index?.indexed_memories ?? '--'}</h2>
        </div>

        <div className="panel">
          <span>Pending memories</span>
          <h2>{index?.pending_memories ?? '--'}</h2>
        </div>

      </div>

      <div className="memory-grid">

        <div className="memory-column">

          <section className="panel">

            <h3>
              <Save size={20} />
              Save Memory
            </h3>

            <textarea
              className="memory-input"
              placeholder="Enter a fact or preference..."
              value={content}
              maxLength={1000}
              rows={4}
              disabled={busy || !status?.enabled}
              onChange={e => setContent(e.target.value)}
            />

            <small className="muted">
              {content.length} / 1000 characters
            </small>

            <select
              className="memory-input"
              value={category}
              aria-label="Memory category"
              disabled={busy || !status?.enabled}
              onChange={e => setCategory(e.target.value)}
            >
              <option value="general">General</option>
              <option value="preference">Preference</option>
              <option value="project">Project</option>
              <option value="learning">Learning</option>
              <option value="personal">Personal</option>
            </select>

            <button
              className="primary-button"
              disabled={
                busy ||
                !status?.enabled ||
                !content.trim()
              }
              onClick={saveMemory}
            >
              <Save size={17} />
              Save Memory
            </button>

            {!status?.enabled && (
              <p className="muted">
                Enable long-term memory to save new memories.
              </p>
            )}

          </section>

          <section className="panel">

            <h3>
              <Database size={20} />
              Semantic Index
            </h3>

            <p className="muted">
              {index?.model ?? 'Unavailable'}
            </p>

            <progress
              className="memory-progress"
              aria-label="Memory indexing progress"
              value={index?.progress_percent ?? 0}
              max={100}
            />

            <p className="muted">
              {index?.progress_percent ?? 0}% indexed
            </p>

            <div className="memory-actions">

              <button
                className="primary-button"
                disabled={
                  busy ||
                  !status?.enabled ||
                  !index?.pending_memories
                }
                onClick={indexMemories}
              >
                Index Pending Memories
              </button>

              <button
                className="secondary-button"
                disabled={busy}
                onClick={refresh}
              >
                Refresh
              </button>

            </div>

          </section>

        </div>

        <div className="memory-column">

          <section className="panel">

            <h3>
              <Search size={20} />
              Semantic Memory Search
            </h3>

            <div className="memory-search">

              <input
                className="memory-input"
                placeholder="Search your saved memories..."
                value={query}
                maxLength={1000}
                disabled={busy || !status?.enabled}
                onChange={e => setQuery(e.target.value)}
              />

              <button
                className="primary-button"
                disabled={
                  busy ||
                  !status?.enabled ||
                  !query.trim() ||
                  !index?.indexed_memories
                }
                onClick={search}
              >
                <Search size={17} />
                Search
              </button>

            </div>

            {results?.length === 0 && (
              <p className="muted">
                No relevant memory found.
              </p>
            )}

            {results?.map(item => (

              <div
                className="memory-card"
                key={item.id}
              >
                <p>{item.content}</p>

                <small className="muted">
                  Similarity: {item.semantic_score.toFixed(4)}
                </small>
              </div>

            ))}

          </section>

          <section className="panel">

            <h3>
              <Brain size={20} />
              Saved Memories ({memories.length})
            </h3>

            {memories.length === 0 && (
              <p className="muted">
                No saved memories yet.
              </p>
            )}

            {memories.map(memory => (

              <article
                className="memory-card"
                key={memory.id}
              >

                <div className="memory-card-header">

                  <span className="memory-category">
                    {memory.category}
                  </span>

                  <button
                    className="memory-delete"
                    disabled={busy}
                    aria-label="Delete saved memory"
                    onClick={() =>
                      deleteMemory(memory.id)
                    }
                  >
                    <Trash2 size={18} />
                  </button>

                </div>

                <p>{memory.content}</p>

                <small className="muted">
                  {memory.created_at} UTC
                </small>

              </article>
            ))}

          </section>

        </div>

      </div>

      <footer className="memory-footer">
        <ShieldCheck size={18} />

        <span>
          Memories are stored in Secure Vault.
          Disabling memory stops automatic recall
          but does not delete saved memories or chat history.
        </span>
      </footer>

    </div>
  )
}
import { useEffect, useRef, useState } from 'react'
import {
  FileText,
  Upload,
  Trash2,
  Search,
  Bot,
  BookOpen
} from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import {
  apiFetch as fetch,
  getSession
} from '../lib/vaultClient'

interface DocumentItem {
  id: string
  filename: string
  file_size: number
  total_chunks: number
  created_at: string
}

interface Source {
  source_id: string
  filename: string
  page_number: number
  chunk_id: number
  excerpt: string
}

type RetrievalMode = 'keyword' | 'semantic' | 'hybrid'

interface Answer {
  answer: string
  model: string
  evidence_status: string
  sources: Source[]
  retrieved_chunks: number
  evidence_chunks?: number
  retrieval_method?: string
  answer_mode?: string
  verified_extractions?: number
  semantic_status?: string
  retrieved_sources?: Source[]
}

interface SearchResult {
  chunk_id: number
  filename: string
  page_number: number
  content: string
  score?: number
  semantic_score?: number | null
  rrf_score?: number | null
  keyword_rank?: number | null
  semantic_rank?: number | null
}

interface SearchResponse {
  results: SearchResult[]
  retrieval_method?: string
  semantic_status?: string
}

interface EmbeddingStatus {
  model: string
  index_version: string
  total_chunks: number
  indexed_chunks: number
  pending_chunks: number
  progress_percent: number
  complete: boolean
}

const API = '/api/v1/documents'

async function fetchData<T>(
  path: string,
  options?: RequestInit
): Promise<T> {

  const response = await fetch(`${API}${path}`, options)

  if (!response.ok) {
    const data = await response.json().catch(() => null)

    throw new Error(
      typeof data?.detail === 'string'
        ? data.detail
        : 'Request failed'
    )
  }

  return response.json()
}

export default function Documents({
  model
}: {
  model: string
}) {

  const [documents, setDocuments] =
    useState<DocumentItem[]>([])

  const [file, setFile] = useState<File | null>(null)
  const [selected, setSelected] = useState('')
  const [retrievalMode, setRetrievalMode] = useState<RetrievalMode>('hybrid')
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<Answer | null>(null)

  const [results, setResults] =
    useState<SearchResult[]>([])

  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [fileKey, setFileKey] = useState(0)
  const [indexStatus, setIndexStatus] = useState<EmbeddingStatus | null>(null)

  const [indexing, setIndexing] = useState(false)

  const mounted = useRef(false)

  useEffect(() => {

    let active = true
    mounted.current = true

    fetchData<DocumentItem[]>('/')
      .then(data => {
        if (active) setDocuments(data)
      })
      .catch(() => {
        if (active) {
          setError('Unable to load documents.')
        }
      })

    fetchData<EmbeddingStatus>('/embeddings/status')
      .then(data => {
        if (active) setIndexStatus(data)
      })
      .catch(() => {
        if (active) {
          setError('Unable to load semantic index status.')
        }
      })

    return () => {
      active = false
      mounted.current = false
    }

  }, [])

  async function refreshDocuments() {
    const data = await fetchData<DocumentItem[]>('/')
    setDocuments(data)
  }

    async function refreshIndexStatus() {

    const token = getSession()

    const data = await fetchData<EmbeddingStatus>(
      '/embeddings/status'
    )

    if (
      mounted.current &&
      token === getSession()
    ) {
      setIndexStatus(data)
    }

    return data
  }


  async function runEmbeddingIndex(
    documentId?: string
  ) {

    const token = getSession()

    function ensureActive() {

      if (
        !token ||
        token !== getSession() ||
        !mounted.current
      ) {
        throw new Error('Indexing paused.')
      }
    }

    ensureActive()

    const path = documentId
      ? `/embeddings/status?document_id=${encodeURIComponent(documentId)}`
      : '/embeddings/status'

    let status = await fetchData<EmbeddingStatus>(path)

    ensureActive()

    while (status.pending_chunks > 0) {

      const previousPending = status.pending_chunks

      ensureActive()

      status = await fetchData<EmbeddingStatus>(
        '/embeddings/index',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            document_id: documentId || null,
            limit: 2
          })
        }
      )

      ensureActive()

      await refreshIndexStatus()

      ensureActive()

      if (status.pending_chunks >= previousPending) {

        throw new Error(
          'Indexing made no progress. Please resume later.'
        )
      }
    }

    await refreshIndexStatus()
  }


  async function indexPendingDocuments() {

    if (busy || indexing) return

    setBusy(true)
    setIndexing(true)
    setError('')
    setNotice('')

    try {

      await runEmbeddingIndex()

      setNotice('Semantic indexing completed.')

    } catch (err) {

      setError((err as Error).message)

    } finally {

      setBusy(false)
      setIndexing(false)
    }
  }

    async function uploadDocument() {

    if (!file || busy || indexing) return

    const token = getSession()

    setBusy(true)
    setError('')
    setNotice('')

    let imported = false

    try {

      const formData = new FormData()
      formData.append('file', file)

      const result = await fetchData<{
        document_id: string
      }>('/upload', {
        method: 'POST',
        body: formData
      })

      imported = true

      if (
        !mounted.current ||
        token !== getSession()
      ) {
        return
      }

      setSelected(result.document_id)
      setFile(null)
      setFileKey(value => value + 1)
      setAnswer(null)
      setResults([])

      setNotice(
        'Document imported. Generating semantic embeddings...'
      )

      await refreshDocuments()

      if (
        !mounted.current ||
        token !== getSession()
      ) {
        return
      }

      setIndexing(true)

      await runEmbeddingIndex(result.document_id)

      if (
        mounted.current &&
        token === getSession()
      ) {

        setNotice(
          'Document imported and semantically indexed successfully.'
        )
      }

    } catch (err) {

      if (
        mounted.current &&
        token === getSession()
      ) {

        setError((err as Error).message)

        if (imported) {

          setNotice(
            'Document imported. Resume pending semantic indexing from the Semantic Index panel.'
          )
        }
      }

    } finally {

      if (mounted.current) {

        setBusy(false)
        setIndexing(false)
      }
    }
  }

  async function deleteDocument(id: string) {

    if (busy) return

    if (!window.confirm('Delete this indexed document?')) {
      return
    }

    setBusy(true)
    setError('')
    setNotice('')

    try {

      await fetchData(`/${id}`, {
        method: 'DELETE'
      })

      if (selected === id) {
        setSelected('')
      }

      setAnswer(null)
      setResults([])

      await refreshDocuments()

      setNotice('Document deleted.')

      await refreshIndexStatus().catch(() => {
        setIndexStatus(null)
        setError('Unable to refresh semantic index status.')
      })

    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

    async function askAI() {

    if (!question.trim() || busy) return

    setBusy(true)
    setError('')
    setNotice('')
    setAnswer(null)
    setResults([])

    try {

      const result = await fetchData<Answer>('/ask', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          question,
          document_id: selected || null,
          model,
          retrieval_mode: retrievalMode
        })
      })

      setAnswer(result)

    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

    async function searchDocuments() {

    if (!question.trim() || busy) return

    setBusy(true)
    setError('')
    setNotice('')
    setAnswer(null)
    setResults([])

    try {

      const endpoints: Record<RetrievalMode, string> = {
        keyword: '/search',
        semantic: '/semantic-search',
        hybrid: '/hybrid-search'
      }

      const data = await fetchData<SearchResponse>(
        endpoints[retrievalMode],
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            query: question,
            document_id: selected || null,
            limit: 5
          })
        }
      )

      setResults(data.results)

      const method = data.retrieval_method || {
        keyword: 'BM25',
        semantic: 'Semantic Similarity',
        hybrid: 'Hybrid Search'
      }[retrievalMode]

      const status = data.semantic_status
        ? ` Semantic status: ${data.semantic_status}.`
        : ''

      if (!data.results.length) {

        setNotice(
          `${method}: No matching content found.${status}`
        )

      } else {

        setNotice(
          `${method}: ${data.results.length} results found.${status}`
        )
      }

    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="documents-page">

      <div className="documents-heading">
        <h1>Document Intelligence</h1>
        <p>
          Import, search and ask questions about your documents.
        </p>
      </div>

      {error && (
        <div className="error-banner">{error}</div>
      )}

      {notice && (
        <div className="document-notice">{notice}</div>
      )}

      <div className="document-grid">

        <div>

          <section className="panel document-panel">
            <h3>Import Document</h3>

            <div className="upload-box">
              <Upload size={32} />

              <p>Select a PDF or TXT document</p>

              <small>Maximum file size: 10 MB</small>

              <input
                key={fileKey}
                type="file"
                accept=".pdf,.txt"
                disabled={busy}
                onChange={e =>
                  setFile(e.target.files?.[0] || null)
                }
              />

              <button
                className="primary-button"
                disabled={!file || busy}
                onClick={uploadDocument}
              >
                <Upload size={17} />
                Import and Index
              </button>
            </div>
          </section>

          <section className="panel document-panel">

            <h3>Indexed Documents ({documents.length})</h3>

            {documents.length === 0 && (
              <p className="muted">
                No documents imported yet.
              </p>
            )}

            {documents.map(doc => (
              <div
                key={doc.id}
                className={`document-row ${
                  selected === doc.id ? 'doc-selected' : ''
                }`}
              >
                <FileText size={23} />

                <button
                  className="document-file"
                  disabled={busy}
                  onClick={() => {
                    setSelected(doc.id)
                    setAnswer(null)
                    setResults([])
                  }}
                >
                  <strong>{doc.filename}</strong>
                  <small>
                    {doc.total_chunks} chunks · {' '}
                    {(doc.file_size / 1024).toFixed(1)} KB
                  </small>
                </button>

                <button
                  className="delete-file"
                  disabled={busy}
                  onClick={() => deleteDocument(doc.id)}
                  aria-label={`Delete ${doc.filename}`}
                >
                  <Trash2 size={17} />
                </button>
              </div>
            ))}
          </section>

          <section className="panel document-panel">

            <h3>Semantic Index</h3>

            {indexStatus ? (

              <>

                <p className="muted">
                  Model: {indexStatus.model}
                </p>

                <div className="source-card">

                  <p>
                    Total chunks: {indexStatus.total_chunks}
                  </p>

                  <p>
                    Indexed: {indexStatus.indexed_chunks}
                  </p>

                  <p>
                    Pending: {indexStatus.pending_chunks}
                  </p>

                  <progress
                    aria-label="Semantic indexing progress"
                    value={indexStatus.indexed_chunks}
                    max={Math.max(
                      indexStatus.total_chunks,
                      1
                    )}
                    style={{
                      width: '100%',
                      accentColor: '#2dd4bf',
                      height: '12px'
                    }}
                  />

                  <p className="muted">
                    {indexStatus.progress_percent.toFixed(1)}%
                    {' · '}
                    {indexing
                      ? 'Indexing locally...'
                      : indexStatus.total_chunks === 0
                        ? 'No document chunks'
                        : indexStatus.complete
                          ? 'Complete'
                          : 'Pending indexing'}
                  </p>

                </div>

              </>

            ) : (

              <p className="muted">
                Semantic index status unavailable.
              </p>

            )}

            <button
              className="primary-button"
              onClick={indexPendingDocuments}
              disabled={
                busy ||
                indexing ||
                documents.length === 0 ||
                Boolean(indexStatus?.complete)
              }
            >
              {indexing
                ? 'Generating embeddings...'
                : 'Index Pending Chunks'}
            </button>

          </section>

          </div>

        <section className="panel document-panel">

          <div className="document-assistant-title">
            <Bot size={26} />
            <h3>Document Assistant</h3>
          </div>

          <p className="muted">
            Selected model: {model}
          </p>

          <select
            className="document-select"
            value={selected}
            disabled={busy}
            onChange={e => {
              setSelected(e.target.value)
              setAnswer(null)
              setResults([])
            }}
          >
            <option value="">All indexed documents</option>

            {documents.map(doc => (
              <option key={doc.id} value={doc.id}>
                {doc.filename}
              </option>
            ))}
          </select>

                      <label
            htmlFor="retrieval-mode"
            className="muted"
          >
            Retrieval mode
          </label>

          <select
            id="retrieval-mode"
            className="document-select"
            value={retrievalMode}
            disabled={busy}
            onChange={e => {
              setRetrievalMode(
                e.target.value as RetrievalMode
              )
              setAnswer(null)
              setResults([])
              setError('')
              setNotice('')
            }}
          >
            <option value="hybrid">
              Hybrid Search (Recommended)
            </option>

            <option value="semantic">
              Semantic Search
            </option>

            <option value="keyword">
              Keyword Search (BM25)
            </option>

          </select>
          <textarea
            className="document-question"
            placeholder="Ask a question about your document..."
            value={question}
            maxLength={500}
            disabled={busy}
            onChange={e => setQuestion(e.target.value)}
            rows={4}
          />

          <div className="document-actions">

            <button
              className="primary-button"
              onClick={askAI}
              disabled={
                busy ||
                !question.trim() ||
                documents.length === 0
              }
            >
              <Bot size={18} />
              Ask AI
            </button>

            <button
              className="secondary-button"
              onClick={searchDocuments}
              disabled={
                busy ||
                !question.trim() ||
                documents.length === 0
              }
            >
              <Search size={17} />
              Search
            </button>
          </div>

          {busy && (
            <p className="muted">Processing locally...</p>
          )}

          {answer && (

            <div className="document-answer">
              <h3>PrivateMind AI</h3>

              <ReactMarkdown
                components={{
                  img: () => null,
                  a: ({ children }) =>
                    <span>{children}</span>
                }}
              >
                {answer.answer}
              </ReactMarkdown>

                            <div className="source-card">

                <strong>
                  {answer.evidence_status === 'citation_ids_valid'
                  ? 'Source Evidence Verified'
                  : answer.answer_mode === 'retrieved_evidence'
                    ? 'Relevant Evidence Found - Answer Unverified'
                    : 'Insufficient Evidence'}
                </strong>

                <p className="muted">
                  Retrieval: {answer.retrieval_method || 'Document Search'}
                </p>

                <p className="muted">
                  Retrieved chunks: {answer.retrieved_chunks}
                </p>

                <p className="muted">
                  Relevant evidence: {answer.evidence_chunks ?? 0}
                </p>

                {answer.verified_extractions !== undefined && (
                  <p className="muted">
                    Verified extractions: {answer.verified_extractions}
                  </p>
                )}

                {answer.answer_mode && (
                  <p className="muted">
                    Answer mode: {answer.answer_mode}
                  </p>
                )}

                {answer.semantic_status && (
                  <p className="muted">
                    Semantic status: {answer.semantic_status}
                  </p>
                )}

                {answer.evidence_status === 'citation_ids_valid' && (
                  <small>
                    Extracted text matches the cited document evidence.
                  </small>
                )}

              </div>
                              {answer.retrieved_sources &&
                answer.retrieved_sources.length > 0 && (

                <div className="source-card">

                  <h4>Retrieved Evidence</h4>

                  <p className="muted">
                    These passages were retrieved from your
                    documents but are not a verified AI answer.
                  </p>

                  {answer.retrieved_sources.map(source => (

                    <div
                      className="source-card"
                      key={`fallback-${source.source_id}`}
                    >

                      <div className="source-title">
                        <BookOpen size={18} />
                        {source.source_id} {' · '}
                        {source.filename}
                      </div>

                      <small>
                        Page {source.page_number}
                        {' · '}
                        Chunk {source.chunk_id}
                      </small>

                      <details>
                        <summary>
                          View retrieved evidence
                        </summary>

                        <p>{source.excerpt}</p>
                      </details>

                    </div>

                  ))}

                </div>

              )}

              {answer.sources.length > 0 && (
                <h4>Supporting sources</h4>
              )}

              {answer.sources.map(source => (

                <div
                  className="source-card"
                  key={source.source_id}
                >
                  <div className="source-title">
                    <BookOpen size={18} />
                    {source.source_id} · {source.filename}
                  </div>

                  <small>Page {source.page_number}</small>

                  <details>
                    <summary>View source excerpt</summary>
                    <p>{source.excerpt}</p>
                  </details>
                </div>

              ))}
            </div>

          )}

                    {results.map(result => (
            <div
              className="source-card"
              key={result.chunk_id}
            >

              <strong>{result.filename}</strong>

              <p className="muted">
                Page {result.page_number}
                {' · '}
                Chunk {result.chunk_id}
              </p>

              {typeof result.semantic_score === 'number' && (
                <p className="muted">
                  Semantic similarity: {result.semantic_score.toFixed(4)}
                </p>
              )}

              {typeof result.rrf_score === 'number' && (
                <p className="muted">
                  RRF score: {result.rrf_score.toFixed(6)}
                </p>
              )}

              {typeof result.keyword_rank === 'number' && (
                <p className="muted">
                  Keyword rank: #{result.keyword_rank}
                </p>
              )}

              {typeof result.semantic_rank === 'number' && (
                <p className="muted">
                  Semantic rank: #{result.semantic_rank}
                </p>
              )}

              <p>{result.content}</p>

            </div>
          ))}

          <p className="muted">
            Indexed document text is stored in the encrypted Secure Vault.
          </p>

        </section>

      </div>
    </div>
  )
}
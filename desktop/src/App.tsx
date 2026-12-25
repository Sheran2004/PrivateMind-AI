import { useEffect, useState, useRef } from 'react'
import {
  LayoutDashboard,
  MessageSquare,
  Shield,
  Cpu,
  Plus,
  Send,
  Bot,
  User,
  Activity,
  Database,
  Server,
  Menu,
  X,
  Clock,
  Brain,
  Trash2,
  ListChecks
} from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import './App.css'
import Documents from './pages/Documents'
import { FileText } from 'lucide-react'
import SystemMonitor from './pages/SystemMonitor'
import { apiFetch as fetch } from './lib/vaultClient'
import { VaultLockButton } from './components/VaultGate'
import PrivacyGuard from './pages/PrivacyGuard'
import { ShieldCheck } from 'lucide-react'
import MemoryIntelligence from './pages/MemoryIntelligence'
import BackupManagement from './pages/BackupManagement'

interface Message {
  role: 'user' | 'assistant'
  content: string
}

interface Conversation {
  id: string
  title: string
  created_at: string
}

interface Resources {
  cpu_percent: number
  ram_total_gb: number
  ram_available_gb: number
  ram_usage_percent: number
}

interface ContextReport {
  context_window: number
  output_token_reserve: number
  system_token_reserve: number
  input_token_budget: number
  estimated_input_tokens: number
  available_history_messages: number
  included_history_messages: number
  excluded_history_messages: number
  context_trimmed: boolean
}

interface MemoryReport {
  status: string
  retrieved_memories: number
  included_memories: number
  excluded_memories: number
  estimated_memory_tokens: number
  memory_token_budget: number
  memory_ids: string[]
}

interface ChatResult {
  conversation_id: string
  answer: string
  model: string
  tokens_generated: number
  duration_seconds: number
  execution_mode?: string
  execution_reason?: string
  context?: ContextReport
  memory?: MemoryReport
}

async function request<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const response = await fetch(`/api/v1${path}`, options)

  if (!response.ok) {
    const data = await response.json().catch(() => null)

    throw new Error(
      typeof data?.detail === 'string'
        ? data.detail
        : `Request failed: ${response.status}`
    )
  }

  return response.json()
}

function App() {
  const [page, setPage] = useState('Dashboard')
  const [model, setModel] = useState('auto')
  const [messages, setMessages] = useState<Message[]>([])
  const [conversations, setConversations] =
    useState<Conversation[]>([])

  const [conversationId, setConversationId] =
    useState<string | null>(null)

  const [resources, setResources] =
    useState<Resources | null>(null)

  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [connected, setConnected] = useState(false)
  const [error, setError] = useState('')
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [selectionMode, setSelectionMode] =
    useState(false)

  const [selectedIds, setSelectedIds] =
    useState<string[]>([])

  const [metrics, setMetrics] =
    useState<ChatResult | null>(null)

  const chatEnd = useRef<HTMLDivElement>(null)
  const context = metrics?.context

  const memory = metrics?.memory

  const memoryStatusLabels: Record<string, string> = {
    included: 'Memory included',
    disabled: 'Long-term memory disabled',
    not_indexed: 'No indexed memories',
    no_relevant_memory: 'No relevant memory found',
    context_budget_limited: 'Memory excluded by context budget',
    query_too_long: 'Memory search skipped: long query',
    retrieval_unavailable: 'Memory retrieval unavailable'
  }

  const contextUsage =
  context && context.input_token_budget > 0
    ? Math.min(
        100,
        Math.max(
          0,
          (
            context.estimated_input_tokens /
            context.input_token_budget
          ) * 100
        )
      )
    : 0

  async function loadConversations() {
    const data = await request<Conversation[]>(
      '/conversations'
    )
    setConversations(data)
  }

  useEffect(() => {
    let active = true
    let pending = false

    async function monitor() {
      if (pending) return
      pending = true

      try {
        const data = await request<Resources>(
          '/system/resources'
        )

        if (active) {
          setResources(data)
          setConnected(true)
        }
      } catch {
        if (active) {
          setConnected(false)
          setResources(null)
        }
      } finally {
        pending = false
      }
    }

    monitor()

    const timer = setInterval(monitor, 3000)

    request<Conversation[]>('/conversations')
      .then(data => {
        if (active) {
          setConversations(data)
        }
      })
      .catch(() => {
        if (active) {
          setError('Unable to load conversations.')
        }
      })

    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])

  useEffect(() => {
    chatEnd.current?.scrollIntoView({
      behavior: 'smooth'
    })
  }, [messages, loading, page])

  function toggleHistorySelection(id: string) {

  setSelectedIds(previous =>
    previous.includes(id)
      ? previous.filter(item => item !== id)
      : [...previous, id]
  )
}

function toggleSelectAll() {

  if (selectedIds.length === conversations.length) {

    setSelectedIds([])

  } else {

    setSelectedIds(
      conversations.map(item => item.id)
    )

  }
}

async function deleteHistory(
  ids: string[],
  deleteAll = false
) {

  if (loading) return

  if (!deleteAll && ids.length === 0) return

  if (!deleteAll && ids.length > 500) {
    setError('Select up to 500 conversations.')
    return
  }

  const confirmation = window.confirm(
    deleteAll
      ? 'Delete ALL conversations and their messages? Existing backups and saved memories will not be deleted.'
      : `Delete ${ids.length} selected conversation(s)? Existing backups and saved memories will not be deleted.`
  )

  if (!confirmation) return

  setLoading(true)
  setError('')

  try {

    await request<{
      status: string
      deleted: number
    }>('/conversations/delete', {

      method: 'POST',

      headers: {
        'Content-Type': 'application/json'
      },

      body: JSON.stringify({
        conversation_ids: deleteAll ? [] : ids,
        delete_all: deleteAll
      })

    })

    if (
      deleteAll ||
      (conversationId && ids.includes(conversationId))
    ) {

      setConversationId(null)
      setMessages([])
      setMetrics(null)
      setInput('')

    }

    setConversations(previous =>
      deleteAll
        ? []
        : previous.filter(
            item => !ids.includes(item.id)
          )
    )

    setSelectedIds([])
    setSelectionMode(false)

    await loadConversations()

  } catch (err) {

    setError(
      err instanceof Error
        ? err.message
        : 'Unable to update conversation history.'
    )

  } finally {

    setLoading(false)

  }
}

  function newChat() {
    if (loading) return

    setConversationId(null)
    setMessages([])
    setMetrics(null)
    setInput('')
    setError('')
    setPage('AI Chat')
  }

  async function openConversation(id: string) {
    if (loading) return

    setLoading(true)
    setError('')

    try {
      const data = await request<Message[]>(
        `/conversations/${id}/messages`
      )

      setConversationId(id)
      setMessages(data)
      setMetrics(null)
      setPage('AI Chat')
    } catch {
      setError('Unable to open conversation.')
    } finally {
      setLoading(false)
    }
  }

  async function sendMessage() {
    const text = input.trim()

    if (!text || loading) return

    setLoading(true)
    setError('')
    setInput('')
    setMetrics(null)

    const previousMessages = messages

    setMessages([
      ...previousMessages,
      { role: 'user', content: text }
    ])

    try {
      const data = await request<ChatResult>('/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          message: text,
          conversation_id: conversationId,
          model
        })
      })

      setConversationId(data.conversation_id)

      setMessages([
        ...previousMessages,
        { role: 'user', content: text },
        { role: 'assistant', content: data.answer }
      ])

      setMetrics(data)

      loadConversations().catch(() => {
        setError('Chat saved, but history could not refresh.')
      })

    } catch (err) {
        setMessages(previousMessages)
        setInput(text)
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to generate a response.'
        )
      } finally {
          setLoading(false)
        }
  }

  return (
    <div className={`app ${sidebarOpen ? '' : 'collapsed'}`}>

      {sidebarOpen && (
        <aside className="sidebar">

          <div className="brand">
            <div className="brand-icon">
              <Shield size={24} />
            </div>

            <div>
              <h2>PrivateMind</h2>
              <span>Personal AI Workspace</span>
            </div>

            <button
              className="icon-button close-sidebar"
              onClick={() => setSidebarOpen(false)}
              aria-label="Close sidebar"
            >
              <X size={18} />
            </button>
          </div>

          <button
            className="new-chat"
            onClick={newChat}
            disabled={loading}
          >
            <Plus size={18} />
            New Conversation
          </button>

          <div className="nav-section">
            <p>WORKSPACE</p>

            <button
              className={`nav-item ${
                page === 'Dashboard' ? 'active' : ''
              }`}
              onClick={() => setPage('Dashboard')}
            >
              <LayoutDashboard size={19} />
              Dashboard
            </button>

            <button
              className={`nav-item ${
                page === 'AI Chat' ? 'active' : ''
              }`}
              onClick={() => setPage('AI Chat')}
            >
              <MessageSquare size={19} />
              AI Chat
            </button>

            <button
              className={`nav-item ${
                page === 'Documents' ? 'active' : ''
              }`}
              onClick={() => setPage('Documents')}
            >
              <FileText size={19} />
              Document Intelligence
            </button>

            <button
              className={`nav-item ${
                page === 'System Monitor' ? 'active' : ''
              }`}
              onClick={() => setPage('System Monitor')}
            >
              <Cpu size={19} />
              System Monitor
            </button>
            <button
              className={`nav-item ${
                page === 'PrivacyGuard' ? 'active' : ''
              }`}
              onClick={() => setPage('PrivacyGuard')}
            >
              <ShieldCheck size={19} />
              PrivacyGuard
            </button>
            <button
              className={`nav-item ${
                page === 'Memory Intelligence' ? 'active' : ''
              }`}
              onClick={() => setPage('Memory Intelligence')}
            >
              <Brain size={19} />
              Memory Intelligence
            </button>
            <button
              className={`nav-item ${
                page === 'Backup Management' ? 'active' : ''
              }`}
              onClick={() => setPage('Backup Management')}
            >
              <Database size={19} />
              Backup Management
            </button>
          </div>

          <div className="history">

  <div className="history-heading">

    <p>RECENT CONVERSATIONS</p>

    <button
      className="history-action"
      title="Select conversations"
      aria-label="Select conversations"
      disabled={loading}
      onClick={() => {

        setSelectionMode(!selectionMode)
        setSelectedIds([])

      }}
    >
      <ListChecks size={17} />
    </button>

    <button
      className="history-action danger"
      title="Delete all conversations"
      aria-label="Delete all conversations"
      disabled={loading || conversations.length === 0}
      onClick={() => deleteHistory([], true)}
    >
      <Trash2 size={17} />
    </button>

  </div>

  {selectionMode && (

    <div className="history-selection-tools">

      <label>

        <input
          type="checkbox"
          checked={
            conversations.length > 0 &&
            selectedIds.length === conversations.length
          }
          disabled={loading || conversations.length === 0}
          onChange={toggleSelectAll}
        />

        Select All

      </label>

      <button
        className="history-delete-selected"
        disabled={
          loading || selectedIds.length === 0
        }
        onClick={() =>
          deleteHistory(selectedIds)
        }
      >
        Delete ({selectedIds.length})
      </button>

    </div>

  )}

  {conversations.length === 0 && (

    <span className="muted">
      No conversations yet
    </span>

  )}

  {conversations.map(conversation => (

    <div
      key={conversation.id}
      className="history-row"
    >

      {selectionMode && (

        <input
          type="checkbox"
          className="history-checkbox"
          aria-label={`Select ${conversation.title}`}
          checked={
            selectedIds.includes(conversation.id)
          }
          disabled={loading}
          onChange={() =>
            toggleHistorySelection(conversation.id)
          }
        />

      )}

      <button
        disabled={loading}
        className={`history-item ${
          conversationId === conversation.id
            ? 'selected'
            : ''
        }`}
        onClick={() => {

          if (selectionMode) {

            toggleHistorySelection(conversation.id)

          } else {

            void openConversation(conversation.id)

          }

        }}
      >
        <MessageSquare size={15} />

        <span>{conversation.title}</span>

      </button>

      {!selectionMode && (

        <button
          className="history-action danger"
          title="Delete conversation"
          aria-label={`Delete ${conversation.title}`}
          disabled={loading}
          onClick={() =>
            deleteHistory([conversation.id])
          }
        >
          <Trash2 size={15} />
        </button>

      )}

    </div>

  ))}

</div>

          <div className="sidebar-footer">
            <div>
              <span
                className={`status-dot ${
                  connected ? 'online' : 'offline'
                }`}
              />
              {connected
                ? 'Local backend connected'
                : 'Backend unavailable'}
            </div>

            <small>Version 0.2.0</small>
          </div>
        </aside>
      )}

      <main className="main">

        <header className="topbar">
          <div className="topbar-title">
            {!sidebarOpen && (
              <button
                className="icon-button"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open sidebar"
              >
                <Menu size={21} />
              </button>
            )}

            <span>{page}</span>
          </div>
            <VaultLockButton />
          <div className="local-label">
            <Shield size={16} />
            Local inference
          </div>
        </header>

        {error && (
          <div className="error-banner" role="alert">
            {error}
            <button
              className="icon-button"
              onClick={() => setError('')}
              aria-label="Dismiss error"
            >
              <X size={16} />
            </button>
          </div>
        )}

        {page === 'Dashboard' && (

          <div className="dashboard">

            <section className="welcome">
              <div>
                <p className="eyebrow">
                  PRIVATE INTELLIGENCE
                </p>

                <h1>
                  {page === 'Dashboard'
                    ? 'Welcome to PrivateMind'
                    : 'System performance'}
                </h1>

                <p>
                  Local AI conversations and real-time
                  resource monitoring.
                </p>

                {page === 'Dashboard' && (
                  <button
                    className="primary-button"
                    onClick={newChat}
                    disabled={loading}
                  >
                    <Plus size={18} />
                    Start a conversation
                  </button>
                )}
              </div>

              <div className="welcome-graphic">
                <Shield size={94} strokeWidth={0.8} />
              </div>
            </section>

            <div className="stats-grid">

              <div className="stat-card">
                <div className="stat-label">
                  <Cpu size={19} />
                  CPU Usage
                </div>

                <h2>
                  {resources
                    ? `${resources.cpu_percent.toFixed(1)}%`
                    : '—'}
                </h2>

                <div className="progress-track">
                  <div style={{
                    width: `${resources?.cpu_percent ?? 0}%`
                  }} />
                </div>

                <span className="muted">
                  Real-time utilisation
                </span>
              </div>

              <div className="stat-card">
                <div className="stat-label">
                  <Activity size={19} />
                  RAM Usage
                </div>

                <h2>
                  {resources
                    ? `${resources.ram_usage_percent}%`
                    : '—'}
                </h2>

                <div className="progress-track">
                  <div style={{
                    width:
                      `${resources?.ram_usage_percent ?? 0}%`
                  }} />
                </div>

                <span className="muted">
                  {resources
                    ? `${resources.ram_available_gb} GB available`
                    : 'Unavailable'}
                </span>
              </div>

              <div className="stat-card">
                <div className="stat-label">
                  <Server size={19} />
                  Total RAM
                </div>

                <h2>
                  {resources
                    ? `${resources.ram_total_gb} GB`
                    : '—'}
                </h2>

                <span className="muted">
                  Installed system memory
                </span>
              </div>

              <div className="stat-card">
                <div className="stat-label">
                  <Database size={19} />
                  Conversations
                </div>

                <h2>{conversations.length}</h2>

                <span className="muted">
                  Saved chat sessions
                </span>
              </div>
            </div>

            <div className="dashboard-grid">

              <section className="panel">
                <h3>Available AI configurations</h3>

                {[
                  {
                    id: 'qwen2.5:1.5b',
                    name: 'Qwen 2.5 1.5B',
                    desc: 'Lightweight model · 986 MB'
                  },
                  {
                    id: 'auto',
                    name: 'Adaptive Intelligence',
                    desc: 'Automatic resource-aware model selection'
                  },
                  {
                    id: 'qwen2.5:3b',
                    name: 'Qwen 2.5 3B',
                    desc: 'Balanced model · 1.9 GB'
                  }
                ].map(item => (
                  <div className="model-row" key={item.id}>
                    <div className="model-icon">
                      <Bot size={22} />
                    </div>

                    <div className="model-info">
                      <strong>{item.name}</strong>
                      <small>{item.desc}</small>
                    </div>

                    <button
                      className={
                        model === item.id
                          ? 'model-selected'
                          : 'secondary-button'
                      }
                      disabled={loading}
                      onClick={() => setModel(item.id)}
                    >
                      {model === item.id
                        ? 'Selected'
                        : 'Select'}
                    </button>
                  </div>
                ))}
              </section>

              <section className="panel">
                <h3>System status</h3>

                <div className="service-row">
                  FastAPI backend
                  <span className={
                    connected ? 'green' : 'red'
                  }>
                    {connected
                      ? 'Connected'
                      : 'Disconnected'}
                  </span>
                </div>

                <div className="service-row">
                  AI provider
                  <span>Local Ollama</span>
                </div>

                <div className="service-row">
                  Storage
                  <span>SQLite</span>
                </div>

                <div className="service-row">
                  Vault encryption
                  <span className="green">
                    AES-256-GCM
                  </span>
                </div>
              </section>

            </div>
          </div>
        )}

        {page === 'Documents' && (
          <Documents model={model} />
        )}
        {page === 'System Monitor' && (
          <SystemMonitor />
        )}
        {page === 'PrivacyGuard' && (
          <PrivacyGuard />
        )}
        {page === 'Memory Intelligence' && (
          <MemoryIntelligence />
        )}
        {page === 'Backup Management' && (
          <BackupManagement />
        )}
        {page === 'AI Chat' && (
          <div className="chat-page">

            <div className="chat-toolbar">
              <div>
                <h3>AI Conversation</h3>
                <span className="muted">
                  Local language model
                </span>
              </div>

              <select
                value={model}
                disabled={loading}
                onChange={e => setModel(e.target.value)}
              >
                <option value="auto">
                  Auto · Resource Adaptive
                </option>
                <option value="qwen2.5:1.5b">
                  Qwen 2.5 · 1.5B
                </option>
                <option value="qwen2.5:3b">
                  Qwen 2.5 · 3B
                </option>
              </select>
            </div>

            <div className="messages">

              {messages.length === 0 && (
                <div className="empty-chat">
                  <div className="assistant-symbol">
                    <Bot size={46} />
                  </div>

                  <h1>How can I help you?</h1>

                  <p>
                    Start a conversation with your local AI.
                  </p>

                  <div className="suggestions">
                    {[
                      'Explain quantum computing',
                      'Help me learn Python',
                      'Give me a project idea',
                      'Explain machine learning'
                    ].map(prompt => (
                      <button
                        key={prompt}
                        disabled={loading}
                        onClick={() => setInput(prompt)}
                      >
                        {prompt}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((message, index) => (
                <div
                  key={index}
                  className={`message ${message.role}`}
                >
                  <div className="avatar">
                    {message.role === 'assistant'
                      ? <Bot size={21} />
                      : <User size={21} />}
                  </div>

                  <div className="message-content">
                    <strong>
                      {message.role === 'assistant'
                        ? 'PrivateMind AI'
                        : 'You'}
                    </strong>

                    <ReactMarkdown
                      components={{
                        img: () => null,
                        a: ({ children }) =>
                          <span>{children}</span>
                      }}
                    >
                      {message.content}
                    </ReactMarkdown>
                  </div>
                </div>
              ))}

              {loading && (
                <div className="message assistant">
                  <div className="avatar">
                    <Bot size={21} />
                  </div>

                  <div className="message-content">
                    <div className="thinking">
                      <span />
                      <span />
                      <span />
                    </div>
                    <small>Processing...</small>
                  </div>
                </div>
              )}
            {memory && (
  <div className="chat-memory-indicator">

    <div
      className={`chat-memory-title ${
        memory.included_memories > 0
          ? 'chat-memory-active'
          : 'chat-memory-inactive'
      }`}
    >
      <Brain size={17} />

      <strong>
        {memoryStatusLabels[memory.status]
          ?? 'Memory status unavailable'}
      </strong>
    </div>

    <div className="chat-memory-stats">

      <span>
        Memories included:
        {' '}
        {memory.included_memories}
        {' / '}
        {memory.retrieved_memories}
      </span>

      <span>
        Estimated tokens:
        {' '}
        {memory.estimated_memory_tokens}
        {' / '}
        {memory.memory_token_budget}
      </span>

    </div>

  </div>
)}

              {context && (
  <details className="context-panel">

    <summary className="context-header">
      <Brain size={19} />

      <strong>Context Intelligence</strong>

      <span className="context-usage">
        {contextUsage.toFixed(1)}%
      </span>
    </summary>

    <div className="context-body">

      <p className="context-description">
        Context statistics for the latest response
      </p>

      <div className="context-stats-grid">

        <div className="context-stat">
          <small>Context window</small>
          <strong>
            {context.context_window.toLocaleString()}
          </strong>
        </div>

        <div className="context-stat">
          <small>Input token budget</small>
          <strong>
            {context.input_token_budget.toLocaleString()}
          </strong>
        </div>

        <div className="context-stat">
          <small>Output reserve</small>
          <strong>{context.output_token_reserve}</strong>
        </div>

        <div className="context-stat">
          <small>System reserve</small>
          <strong>{context.system_token_reserve}</strong>
        </div>

      </div>

      <div className="context-progress-label">
        <span>Estimated input usage</span>
        <strong>{contextUsage.toFixed(1)}%</strong>
      </div>

      <progress
        className="context-progress"
        aria-label="Estimated context usage"
        value={contextUsage}
        max={100}
      />

      <p className="context-description">
        {context.estimated_input_tokens.toLocaleString()}
        {' / '}
        {context.input_token_budget.toLocaleString()}
        {' estimated tokens'}
      </p>

      <div className="context-history">

        <div>
          <span>Available history</span>
          <strong>
            {context.available_history_messages}
          </strong>
        </div>

        <div>
          <span>Included messages</span>
          <strong>
            {context.included_history_messages}
          </strong>
        </div>

        <div>
          <span>Excluded messages</span>
          <strong>
            {context.excluded_history_messages}
          </strong>
        </div>

      </div>

      <div
        className={`context-status ${
          context.context_trimmed
            ? 'context-trimmed'
            : 'context-ready'
        }`}
      >
        {context.context_trimmed
          ? 'Older history excluded to fit the context budget.'
          : 'No context trimming required.'}
      </div>

      <p className="context-description">
        Token counts are approximate. Excluded messages
        remain in conversation history.
      </p>

    </div>

  </details>
)}

              <div ref={chatEnd} />
            </div>

            <div className="composer-container">

              {metrics && (
                <div className="response-metrics">
                  <Clock size={14} />
                  {metrics.duration_seconds}s

                  <span>·</span>

                  {metrics.tokens_generated} tokens

                  <span>·</span>

                  {metrics.model}
                  {metrics.execution_mode && (
                    <span>
                      · {metrics.execution_mode}
                    </span>
                  )}
                </div>
              )}

              <div className="composer">
                <textarea
                  placeholder="Ask PrivateMind AI..."
                  value={input}
                  disabled={loading}
                  onChange={e => setInput(e.target.value)}
                  onKeyDown={e => {
                    if (
                      e.key === 'Enter' &&
                      !e.shiftKey &&
                      !e.nativeEvent.isComposing
                    ) {
                      e.preventDefault()
                      sendMessage()
                    }
                  }}
                  rows={2}
                  maxLength={12000}
                />

                <button
                  className="send-button"
                  onClick={sendMessage}
                  disabled={loading || !input.trim()}
                  aria-label="Send message"
                >
                  <Send size={19} />
                </button>
              </div>

              <p className="chat-note">
                AI responses may contain errors. Active chat storage uses AES-256-GCM encryption.
              </p>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

export default App
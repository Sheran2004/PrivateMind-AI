let sessionToken: string | null = null

const listeners = new Set<() => void>()

function updateSession(token: string | null) {
  sessionToken = token
  listeners.forEach(listener => listener())
}

export function subscribe(listener: () => void) {
  listeners.add(listener)

  return () => {
    listeners.delete(listener)
  }
}

export function getSession() {
  return sessionToken
}

export function clearSession(expected?: string) {
  if (expected !== undefined && sessionToken !== expected) {
    return
  }

  updateSession(null)
}

export async function apiFetch(
  input: string,
  options: RequestInit = {}
): Promise<Response> {

  const url = new URL(input, window.location.origin)

  if (
    url.origin !== window.location.origin ||
    !url.pathname.startsWith('/api/v1/')
  ) {
    throw new Error('Invalid local API endpoint.')
  }

  const token = sessionToken

  const headers = new Headers(options.headers)

  if (token) {
    headers.set('X-Vault-Token', token)
  }

  const response = await window.fetch(url, {
    ...options,
    headers,
    cache: 'no-store',
    redirect: 'error'
  })

  if (
    token &&
    (response.status === 401 || response.status === 423)
  ) {
    clearSession(token)
  }

  return response
}

export async function unlockVault(password: string) {

  const response = await window.fetch(
    '/api/v1/vault/unlock',
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ password }),
      cache: 'no-store',
      redirect: 'error'
    }
  )

  if (!response.ok) {

    if (response.status === 429) {
      throw new Error('Please wait before retrying.')
    }

    if (response.status === 401) {
      throw new Error('Incorrect password or invalid vault.')
    }

    throw new Error('Unable to unlock Secure Vault.')
  }

  const data = await response.json()

  if (typeof data.token !== 'string' || !data.token) {
    throw new Error('Invalid vault session response.')
  }

  updateSession(data.token)
}

export async function lockVault() {

  const token = sessionToken

  if (!token) {
    return
  }

  const response = await apiFetch('/api/v1/vault/lock', {
    method: 'POST'
  })

  if (
    !response.ok &&
    response.status !== 423 &&
    response.status !== 401
  ) {
    throw new Error('Unable to lock the backend vault.')
  }

  clearSession(token)
}

export async function downloadMetrics() {

  const response = await apiFetch(
    '/api/v1/metrics/export'
  )

  if (!response.ok) {
    throw new Error('Unable to export benchmark data.')
  }

  const blob = await response.blob()

  const url = URL.createObjectURL(blob)

  const link = document.createElement('a')

  link.href = url
  link.download = 'privatemind_benchmarks.csv'

  document.body.appendChild(link)
  link.click()
  link.remove()

  window.setTimeout(() => {
    URL.revokeObjectURL(url)
  }, 1000)
}
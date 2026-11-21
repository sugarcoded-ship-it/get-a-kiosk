// Staff login API helpers. The session token is kept in localStorage (shop tablet, 8-hour expiry).
import { API_URL } from './apiBase.js'
const TOKEN_KEY = 'geta.staffToken'

export class UnauthorizedError extends Error {}
// Login refused because of too many wrong attempts (HTTP 429). The message comes from the server.
export class TooManyAttemptsError extends Error {}

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

function saveToken(token) {
  try {
    localStorage.setItem(TOKEN_KEY, token)
  } catch {
    // Storage blocked (e.g. private mode): the login still works until the page is reloaded.
  }
}

export function clearToken() {
  try {
    localStorage.removeItem(TOKEN_KEY)
  } catch {
    // nothing to clear
  }
}

// Calls a staff endpoint with the saved token. ANY 401 clears the token and throws
// UnauthorizedError, so the caller can send the user back to the login page.
export async function staffFetch(path, options = {}) {
  const token = getToken()
  const headers = { ...options.headers }
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(`${API_URL}${path}`, { ...options, headers })
  if (res.status === 401) {
    clearToken()
    throw new UnauthorizedError('Not logged in')
  }
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

// Returns the username on success. Wrong username or password throws UnauthorizedError.
export async function login(username, password) {
  const res = await fetch(`${API_URL}/staff/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  if (res.status === 401) throw new UnauthorizedError('Invalid username or password')
  if (res.status === 429) {
    const body = await res.json().catch(() => ({}))
    throw new TooManyAttemptsError(body.detail ?? 'Too many attempts. Try again in a few minutes.')
  }
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const data = await res.json()
  saveToken(data.token)
  return data.username
}

export async function fetchMe() {
  const data = await staffFetch('/staff/me')
  return data.username
}

// Order history for one Bangkok day (YYYY-MM-DD). status is optional (null = all states).
// Read-only. Returns { date, status, orders: [...] }.
export async function fetchHistory(date, status) {
  const params = new URLSearchParams({ date })
  if (status) params.set('status', status)
  return staffFetch(`/staff/orders?${params}`)
}

// Logout always "succeeds" for the UI: the token is cleared even if the request fails.
export async function logout() {
  try {
    await staffFetch('/staff/logout', { method: 'POST' })
  } catch {
    // ignore: we are logging out anyway
  } finally {
    clearToken()
  }
}

// Customer API helpers. No login: the order's random token (customer_token) is the only key.
// Prices always come from the backend; nothing is hard-coded here.
import { API_URL } from '../shared/apiBase.js'

export class OrderNotFoundError extends Error {}

// A refused request. `reason` is the server's {"detail": "..."} text when it sent one, else null.
export class ApiError extends Error {
  constructor(status, reason) {
    super(reason ?? `HTTP ${status}`)
    this.status = status
    this.reason = reason
  }
}

// Build the error for a response that is not ok: use its string detail if there is one.
async function apiError(res) {
  let reason = null
  try {
    const body = await res.json()
    if (typeof body?.detail === 'string' && body.detail) reason = body.detail
  } catch {
    // no JSON body: fall back to "HTTP <code>"
  }
  return new ApiError(res.status, reason)
}

export async function fetchMenu() {
  const res = await fetch(`${API_URL}/menu`)
  if (!res.ok) throw await apiError(res)
  return res.json()
}

// items: [{ variant_id, quantity, sweetness_percent }]. Returns the server's order summary
// (including customer_token and the server-calculated total_baht).
export async function createOrder(customerName, items) {
  const res = await fetch(`${API_URL}/orders`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ customer_name: customerName, items }),
  })
  if (!res.ok) throw await apiError(res)
  return res.json()
}

export async function fetchOrder(token) {
  const res = await fetch(`${API_URL}/orders/${encodeURIComponent(token)}`)
  if (res.status === 404) throw new OrderNotFoundError('Order not found')
  if (!res.ok) throw await apiError(res)
  return res.json()
}

// Simulated payment: result is "success" or "failure". Returns the updated order.
export async function payOrder(token, result) {
  const res = await fetch(`${API_URL}/orders/${encodeURIComponent(token)}/pay`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ result }),
  })
  if (res.status === 404) throw new OrderNotFoundError('Order not found')
  if (!res.ok) throw await apiError(res)
  return res.json()
}

// The orders this browser placed are remembered in orderStorage.js.

// The orders this browser placed, so the customer can get back to every one of them (not only the
// latest). Stored in localStorage as a JSON list of { token, addedAt }, newest first. The token
// (customer_token) is the only key to an order; everything else comes from GET /orders/{token}.
// Every storage call is wrapped in try/catch: in private mode or with full storage the list is
// simply empty, and the link in the address bar still works.

const KEY = 'geta.orders'
const OLD_KEY = 'geta.orderToken' // before step 21: only the latest order's token
const MAX_ORDERS = 10
const MAX_AGE_MS = 24 * 60 * 60 * 1000 // one shop day; queue numbers restart every day

function read() {
  try {
    const list = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    if (!Array.isArray(list)) return []
    return list.filter((e) => typeof e?.token === 'string' && e.token && Number.isFinite(e.addedAt))
  } catch {
    return [] // blocked storage or broken JSON
  }
}

function write(list) {
  try {
    localStorage.setItem(KEY, JSON.stringify(list))
  } catch {
    // storage blocked or full: nothing more we can do
  }
}

// Move the old single saved order into the list once, so nobody loses an order placed before.
function migrate(list) {
  let old = null
  try {
    old = localStorage.getItem(OLD_KEY)
    localStorage.removeItem(OLD_KEY)
  } catch {
    return list
  }
  if (!old || list.some((e) => e.token === old)) return list
  return [{ token: old, addedAt: Date.now() }, ...list]
}

// Saved orders, newest first: at most 10, none older than 24 hours.
export function listOrders() {
  const stored = read()
  const now = Date.now()
  const list = migrate(stored)
    .filter((e) => now - e.addedAt < MAX_AGE_MS)
    .sort((a, b) => b.addedAt - a.addedAt)
    .slice(0, MAX_ORDERS)
  if (JSON.stringify(list) !== JSON.stringify(stored)) write(list)
  return list
}

// Remember a newly placed order (newest first; the oldest drops off past 10).
export function addOrder(token) {
  const list = listOrders().filter((e) => e.token !== token)
  write([{ token, addedAt: Date.now() }, ...list].slice(0, MAX_ORDERS))
}

// Forget one order (finished, cancelled, unknown to the server, or given up on).
export function removeOrder(token) {
  const list = read()
  const kept = list.filter((e) => e.token !== token)
  if (kept.length !== list.length) write(kept)
}

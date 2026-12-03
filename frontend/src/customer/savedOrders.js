// The customer's saved orders, loaded from the server: shared by the menu ("View active orders"),
// the "Your orders" page (rows: OrderRows.jsx) and the status page's "your order #n" text.
import { useCallback, useEffect, useState } from 'react'
import { fetchOrder, OrderNotFoundError } from './orderApi.js'
import { listOrders, removeOrder } from './orderStorage.js'

// Saved orders are refreshed as often as the order on a status page: 2 s (was 30 s until
// 2026-12-03), so the menu and /orders keep up with staff. Each refresh asks for every saved order
// (up to 10). The status page turns this off (poll: false).
const SAVED_POLL_MS = 2000

// A cancelled order whose (simulated) refund hasn't been marked done yet (step 22). It stays saved
// so the menu can show "Refund pending" until staff press Mark refunded.
export function isRefundPending(order) {
  return order?.status === 'CANCELLED' && order.refund_status === 'PENDING'
}

// Finished orders are forgotten: COLLECTED, or CANCELLED with no refund pending (step 22; before
// step 22 every CANCELLED order was forgotten at once).
export function isFinished(order) {
  if (!order) return false
  if (order.status === 'COLLECTED') return true
  return order.status === 'CANCELLED' && !isRefundPending(order)
}

// The saved orders as [{ token, order }], newest first, leaving out `excludeToken`:
// `orders` are the active ones, `refunds` the cancelled ones with a refund pending (step 22).
// Loaded when the page opens, every 2 s while the tab is visible (unless poll is false), and
// whenever `refreshKey` changes. Removal rules: the server doesn't know it (404) or it is finished
// (see isFinished) -> forgotten. After a network error the order is kept, with its last known data,
// or with order = null if it was never loaded. `loaded` is false until the first load finishes.
export function useSavedOrders(excludeToken = null, refreshKey = null, { poll = true } = {}) {
  const [saved, setSaved] = useState([]) // every kept order: active ones and refunds pending
  const [loaded, setLoaded] = useState(false)

  const refresh = useCallback(() => {
    const tokens = listOrders()
      .map((e) => e.token)
      .filter((t) => t !== excludeToken)
    return Promise.all(
      tokens.map((t) =>
        fetchOrder(t)
          .then((order) => ({ token: t, order }))
          .catch((err) => {
            if (err instanceof OrderNotFoundError) removeOrder(t)
            return { token: t, order: null, gone: err instanceof OrderNotFoundError }
          }),
      ),
    ).then((results) => {
      for (const r of results) if (isFinished(r.order)) removeOrder(r.token)
      setSaved((prev) =>
        results.flatMap((r) => {
          if (r.gone) return []
          const order = r.order ?? prev.find((p) => p.token === r.token)?.order ?? null
          return isFinished(order) ? [] : [{ token: r.token, order }]
        }),
      )
      setLoaded(true)
    })
  }, [excludeToken])

  useEffect(() => {
    refresh()
  }, [refresh, refreshKey])

  useEffect(() => {
    if (!poll) return undefined
    const id = setInterval(() => {
      if (!document.hidden) refresh()
    }, SAVED_POLL_MS)
    return () => clearInterval(id)
  }, [refresh, poll])

  return {
    orders: saved.filter((s) => !isRefundPending(s.order)),
    refunds: saved.filter((s) => isRefundPending(s.order)),
    loaded,
  }
}

// The customer's saved orders, loaded from the server: shared by the menu ("View active orders"),
// the "Your orders" page (rows: OrderRows.jsx) and the status page's "your order #n" text.
import { useCallback, useEffect, useState } from 'react'
import { fetchOrder, OrderNotFoundError } from './orderApi.js'
import { listOrders, removeOrder } from './orderStorage.js'

// Saved orders are refreshed less often than the order on a status page: they only need to be
// roughly current, and there can be up to 10 of them. The status page turns this off (poll: false).
const SAVED_POLL_MS = 30000
export const FINISHED = ['COLLECTED', 'CANCELLED']

// The active saved orders as [{ token, order }], newest first, leaving out `excludeToken`.
// Loaded when the page opens, every 30 s while the tab is visible (unless poll is false), and
// whenever `refreshKey` changes. Removal rules: the server doesn't know it (404) or it is finished (COLLECTED /
// CANCELLED) -> forgotten. After a network error the order is kept, with its last known data, or
// with order = null if it was never loaded. `loaded` is false until the first load finishes.
export function useSavedOrders(excludeToken = null, refreshKey = null, { poll = true } = {}) {
  const [orders, setOrders] = useState([])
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
      for (const r of results) if (r.order && FINISHED.includes(r.order.status)) removeOrder(r.token)
      setOrders((prev) =>
        results.flatMap((r) => {
          if (r.gone) return []
          const order = r.order ?? prev.find((p) => p.token === r.token)?.order ?? null
          return order && FINISHED.includes(order.status) ? [] : [{ token: r.token, order }]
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

  return { orders, loaded }
}

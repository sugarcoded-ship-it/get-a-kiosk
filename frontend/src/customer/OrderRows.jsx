// One row per saved order, for the "Your orders" page (data from useSavedOrders in savedOrders.js).

const LABELS = {
  PENDING_PAYMENT: 'Not paid yet',
  PAYMENT_FAILED: 'Not paid yet · payment failed',
  PAID: 'Paid — in the queue',
  PREPARING: 'Making',
  READY: 'Ready for pickup',
}

// One tappable row per order: queue number (or "–" if not paid), short status, drink names.
export function OrderRows({ orders }) {
  return (
    <ul className="space-y-2">
      {orders.map(({ token, order }) => (
        <li key={token}>
          <a
            href={`/order/${encodeURIComponent(token)}`}
            className="flex min-h-11 items-center gap-3 rounded-[18px] border border-[#E7DED2] bg-white p-3 text-left"
          >
            <span className="w-14 shrink-0 text-center text-2xl font-extrabold">
              {order?.queue_number != null ? `#${order.queue_number}` : '–'}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block font-bold">
                {order ? (LABELS[order.status] ?? order.status) : 'Couldn’t load right now'}
              </span>
              <span className="block truncate text-sm text-[#6E6257]">
                {order
                  ? `Order #${order.order_number} · ${order.items.map((i) => i.name).join(', ')}`
                  : 'Tap to open'}
              </span>
            </span>
            <span aria-hidden="true" className="text-xl">
              →
            </span>
          </a>
        </li>
      ))}
    </ul>
  )
}

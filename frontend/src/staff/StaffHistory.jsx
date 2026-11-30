import { useEffect, useState } from 'react'
import { fetchHistory, markRefunded, UnauthorizedError } from './staffApi.js'
import { FONT } from '../shared/ui.jsx'
import { shortReason } from './cancelReasons.js'

// Staff order history (/staff/history). No status buttons here; the only action is "Mark
// refunded" on a cancelled order whose refund is pending (step 22).
// Every price and total shown comes from the server.
// Wide screens (>= 768px) get a table; phones get one card per order.

const STATUSES = [
  'PENDING_PAYMENT',
  'PAYMENT_FAILED',
  'PAID',
  'PREPARING',
  'READY',
  'COLLECTED',
  'CANCELLED',
]

// One place for every badge's label and colours (used by the table, the cards and the filter).
const STATUS_BADGES = {
  PAID: { label: 'PAID', className: 'bg-[#FBEBDC] text-[#9A4F17]' },
  PREPARING: { label: 'PREPARING', className: 'bg-[#EFE6DC] text-[#2B1D14]' },
  READY: { label: 'READY', className: 'bg-[#E3F0E8] text-[#1D4A35]' },
  COLLECTED: { label: 'COLLECTED', className: 'bg-[#EFEBE5] text-[#4A4038]' },
  PENDING_PAYMENT: { label: 'PENDING PAYMENT', className: 'bg-[#EFEBE5] text-[#4A4038]' },
  PAYMENT_FAILED: { label: 'PAYMENT FAILED', className: 'bg-[#FBE9E7] text-[#8A2A24]' },
  CANCELLED: { label: 'CANCELLED', className: 'bg-[#FBE9E7] text-[#8A2A24]' },
}

const TEMPERATURE_LABELS = { HOT: 'Hot', ICED: 'Iced', BLENDED: 'Blended' }

const FIELD =
  'min-h-11 rounded-[12px] border border-[#E7DED2] bg-white px-3 text-sm font-normal text-[#241A12]'
const BOX = 'rounded-[20px] border border-[#E7DED2] bg-white'

// Today's date in Bangkok as YYYY-MM-DD (en-CA formats dates that way).
function bangkokToday() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Bangkok' }).format(new Date())
}

// Stored times are UTC; show them as Bangkok HH:MM.
function bangkokTime(iso) {
  if (!iso) return null
  return new Date(iso).toLocaleTimeString('en-GB', {
    timeZone: 'Asia/Bangkok',
    hour: '2-digit',
    minute: '2-digit',
  })
}

// "Latte · Iced · 50% × 1" or "Milk Tea · Iced L · 25% × 2"
function itemLabel(item) {
  const temp = TEMPERATURE_LABELS[item.temperature] ?? item.temperature
  const options = item.size === 'ONE' ? temp : `${temp} ${item.size}`
  return `${item.name} · ${options} · ${item.sweetness_percent}% × ${item.quantity}`
}

function itemsLabel(items) {
  return items.map(itemLabel).join(', ')
}

// "Created 08:41 · Collected 08:50" — only the times that exist.
function otherTimes(order) {
  return [
    ['Created', order.created_at],
    ['Ready', order.ready_at],
    ['Collected', order.collected_at],
    ['Cancelled', order.cancelled_at],
  ]
    .filter(([, value]) => value)
    .map(([label, value]) => `${label} ${bangkokTime(value)}`)
    .join(' · ')
}

function queueLabel(order) {
  return order.queue_number != null ? `#${order.queue_number}` : '—'
}

function StatusBadge({ status }) {
  const badge = STATUS_BADGES[status] ?? { label: status, className: 'bg-[#EFEBE5] text-[#4A4038]' }
  return (
    <span
      className={`inline-block whitespace-nowrap rounded-full px-2.5 py-1 text-[11px] font-extrabold tracking-[0.03em] ${badge.className}`}
    >
      {badge.label}
    </span>
  )
}

function PaidAt({ order }) {
  return (
    <>
      <span className="text-[#6E6257]">{bangkokTime(order.paid_at) ?? '—'}</span>
      <span className="mt-0.5 block text-xs text-[#6E6257]">{otherTimes(order)}</span>
    </>
  )
}

// Step 22: on a cancelled order, why it was cancelled and where the refund stands, plus the
// "Mark refunded" button while the refund is pending. Nothing for other statuses.
function RefundLine({ order, busy, onRefund }) {
  if (order.status !== 'CANCELLED') return null
  const reason = shortReason(order.cancel_reason)
  const refund =
    order.refund_status === 'REFUNDED'
      ? `Refunded ${bangkokTime(order.refunded_at)}`
      : order.refund_status === 'PENDING'
        ? 'Refund pending'
        : null
  const text = [reason, refund].filter(Boolean).join(' · ')
  return (
    <div className="mt-1.5 flex flex-col items-start gap-1.5">
      {text && <span className="text-xs font-semibold text-[#8A2A24]">{text}</span>}
      {order.refund_status === 'PENDING' && (
        <button
          type="button"
          disabled={busy}
          onClick={() => onRefund(order)}
          className="min-h-11 rounded-[10px] border border-[#E7DED2] bg-white px-3 text-xs font-bold text-[#2B1D14] disabled:opacity-50 md:min-h-9"
        >
          Mark refunded
        </button>
      )}
    </div>
  )
}

const TH = 'border-b border-[#E7DED2] bg-[#FBF8F4] px-4 py-3 text-xs font-bold uppercase tracking-[0.04em] text-[#6E6257]'
const TD = 'border-b border-[#E7DED2] px-4 py-3.5 align-top'

function OrdersTable({ orders, busyId, onRefund }) {
  return (
    <div className={`${BOX} hidden overflow-x-auto md:block`}>
      <table className="w-full min-w-[860px] border-collapse text-left text-sm">
        <thead>
          <tr>
            <th scope="col" className={TH}>Queue</th>
            <th scope="col" className={TH}>Order</th>
            <th scope="col" className={TH}>Name</th>
            <th scope="col" className={TH}>Items</th>
            <th scope="col" className={TH}>Total</th>
            <th scope="col" className={TH}>Status</th>
            <th scope="col" className={TH}>Paid at</th>
          </tr>
        </thead>
        <tbody className="[&>tr:last-child>td]:border-b-0">
          {orders.map((order) => (
            <tr key={order.id}>
              <td className={`${TD} font-extrabold`}>{queueLabel(order)}</td>
              <td className={`${TD} text-[#6E6257]`}>{order.id}</td>
              <td className={`${TD} font-bold`}>{order.customer_name}</td>
              <td className={TD}>{itemsLabel(order.items)}</td>
              <td className={`${TD} whitespace-nowrap font-semibold`}>{order.total_baht} ฿</td>
              <td className={TD}>
                <StatusBadge status={order.status} />
                <RefundLine order={order} busy={busyId === order.id} onRefund={onRefund} />
              </td>
              <td className={`${TD} whitespace-nowrap`}>
                <PaidAt order={order} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function OrderCards({ orders, busyId, onRefund }) {
  return (
    <ul className="flex flex-col gap-3 md:hidden">
      {orders.map((order) => (
        <li key={order.id} className="rounded-[16px] border border-[#E7DED2] bg-white p-4">
          <div className="flex items-center justify-between gap-3">
            <span className="text-2xl font-extrabold">{queueLabel(order)}</span>
            <StatusBadge status={order.status} />
          </div>
          <p className="mt-1 font-bold">
            {order.customer_name} <span className="text-xs font-normal text-[#6E6257]">Order {order.id}</span>
          </p>
          <p className="mt-1 text-sm">{itemsLabel(order.items)}</p>
          <RefundLine order={order} busy={busyId === order.id} onRefund={onRefund} />
          <div className="mt-3 flex items-end justify-between gap-3 text-sm">
            <div>
              <span className="text-[#6E6257]">Paid </span>
              <PaidAt order={order} />
            </div>
            <span className="shrink-0 font-semibold">{order.total_baht} ฿</span>
          </div>
        </li>
      ))}
    </ul>
  )
}

const NAV_LINK =
  'flex min-h-11 items-center rounded-[10px] px-4 text-sm font-bold md:min-h-10'

function Header({ username, onLogout }) {
  return (
    <header className="bg-[#2B1D14] text-white">
      <div className="mx-auto flex min-h-[68px] max-w-[1240px] flex-wrap items-center justify-between gap-x-6 gap-y-3 px-6 py-3">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          <div className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-white font-extrabold text-[#2B1D14]"
            >
              A
            </span>
            <span className="text-[17px] font-extrabold">
              Get A<span className="font-medium text-[#D9CBBE]"> · Shop</span>
            </span>
          </div>
          <nav aria-label="Staff pages" className="flex gap-1.5 rounded-[12px] bg-[#3E2C20] p-1">
            <a href="/staff" className={`${NAV_LINK} text-[#E9DFD4]`}>
              Queue
            </a>
            <a href="/staff/history" aria-current="page" className={`${NAV_LINK} bg-white text-[#2B1D14]`}>
              Order history
            </a>
            <a href="/staff/menu" className={`${NAV_LINK} text-[#E9DFD4]`}>
              Menu
            </a>
          </nav>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {username && (
            <span className="text-[13px] text-[#D9CBBE]">
              Signed in as <strong className="font-bold text-white">{username}</strong>
            </span>
          )}
          <button
            type="button"
            onClick={onLogout}
            className="min-h-11 rounded-[10px] border border-[#5A4535] px-3.5 text-[13px] font-semibold text-white md:min-h-10"
          >
            Log out
          </button>
        </div>
      </div>
    </header>
  )
}

export default function StaffHistory({ username, onLogout, onUnauthorized }) {
  const [date, setDate] = useState(bangkokToday)
  const [status, setStatus] = useState('')
  const [reloadCount, setReloadCount] = useState(0)
  // The last finished request: which filters it was for, plus its orders or error.
  const [result, setResult] = useState(null)
  const [busyId, setBusyId] = useState(null) // the order whose Mark refunded is being sent
  const [message, setMessage] = useState(null)

  const key = `${date}|${status}|${reloadCount}`
  const loading = result?.key !== key

  useEffect(() => {
    if (!date) return
    let cancelled = false
    fetchHistory(date, status || null)
      .then((data) => {
        if (!cancelled) setResult({ key, orders: data.orders, error: null })
      })
      .catch((err) => {
        if (cancelled) return
        if (err instanceof UnauthorizedError) {
          onUnauthorized() // staffFetch already cleared the stored token
        } else {
          setResult({ key, orders: [], error: 'Could not load the order history. Please try again.' })
        }
      })
    return () => {
      cancelled = true
    }
  }, [key, date, status, onUnauthorized])

  async function handleRefund(order) {
    setBusyId(order.id)
    setMessage(null)
    try {
      await markRefunded(order.id)
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        onUnauthorized()
        return
      }
      setMessage(
        err.status === 409 || err.status === 404
          ? `Order ${order.id} was already changed (maybe in another tab). The list has been refreshed.`
          : 'Could not mark the refund. Please try again.',
      )
    } finally {
      setBusyId(null)
      setReloadCount((n) => n + 1)
    }
  }

  let content
  if (!date) {
    content = <p className={`${BOX} p-6 text-center text-sm text-[#6E6257]`}>Pick a date.</p>
  } else if (loading) {
    content = (
      <p className={`${BOX} p-6 text-center text-sm text-[#6E6257]`} aria-live="polite">
        Loading orders…
      </p>
    )
  } else if (result.error) {
    content = (
      <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-[20px] border border-[#F1C9C4] bg-[#FBE9E7] p-4 text-sm text-[#8A2A24]">
        <span>{result.error}</span>
        <button
          type="button"
          onClick={() => setReloadCount((n) => n + 1)}
          className="min-h-11 rounded-[10px] border border-[#8A2A24] bg-white px-3.5 font-semibold md:min-h-10"
        >
          Try again
        </button>
      </div>
    )
  } else if (result.orders.length === 0) {
    content = <p className={`${BOX} p-8 text-center text-sm text-[#6E6257]`}>No orders on this day</p>
  } else {
    content = (
      <>
        <OrdersTable orders={result.orders} busyId={busyId} onRefund={handleRefund} />
        <OrderCards orders={result.orders} busyId={busyId} onRefund={handleRefund} />
      </>
    )
  }

  return (
    <div className={`min-h-screen bg-[#F5EFE6] ${FONT} text-[#241A12]`}>
      <Header username={username} onLogout={onLogout} />

      <main className="mx-auto flex max-w-[1240px] flex-col gap-[18px] px-6 py-7">
        <div>
          <h1 className="text-[28px] font-extrabold tracking-[-0.02em]">Order history</h1>
          <p className="text-sm text-[#6E6257]">Every order and status, newest first · read-only</p>
        </div>

        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Date
            <input
              type="date"
              value={date}
              max={bangkokToday()}
              onChange={(e) => setDate(e.target.value)}
              className={FIELD}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Status
            <select value={status} onChange={(e) => setStatus(e.target.value)} className={FIELD}>
              <option value="">All</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {STATUS_BADGES[s].label}
                </option>
              ))}
            </select>
          </label>
          {!loading && !result.error && (
            <p className="min-h-11 content-center text-sm text-[#6E6257]" aria-live="polite">
              {result.orders.length} order{result.orders.length === 1 ? '' : 's'}
            </p>
          )}
        </div>

        {message && (
          <p role="status" className="rounded-[12px] bg-[#FBEBDC] px-4 py-3 text-sm text-[#9A4F17]">
            {message}
          </p>
        )}

        {content}

        <p className="text-[13px] text-[#6E6257]">Unpaid and failed orders appear here but never in the queue.</p>
      </main>
    </div>
  )
}

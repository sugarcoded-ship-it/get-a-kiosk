import { useEffect, useState } from 'react'
import { changeStatus, fetchQueue, UnauthorizedError } from './staffApi.js'
import { FONT } from '../shared/ui.jsx'
import CancelReasonDialog from './CancelReasonDialog.jsx'

// Staff queue page (/staff, PLAN step 13). Shows GET /staff/queue in three columns and moves
// orders with the step 12 buttons. Refreshes every few seconds so new paid orders appear.
// Any 401 calls onUnauthorized() to go back to the login page. No prices are shown here.

// 2 s (was 5 s until 2026-12-03): a newly paid order shows up in the queue sooner.
const POLL_MS = 2000

// One column per queue status. The server already sorts by payment time (oldest first),
// so each column keeps that order.
const COLUMNS = [
  { status: 'PAID', title: 'To make', empty: 'No new orders.' },
  { status: 'PREPARING', title: 'Making', empty: 'Nothing being made.' },
  { status: 'READY', title: 'Ready for pickup', empty: 'Nothing waiting for pickup.' },
]

// The buttons for each status, matching step 12's rules (Can't make is refused on READY).
const ACTIONS = {
  PAID: [
    { action: 'start', label: 'Start', primary: true },
    { action: 'cancel', label: "Can't make" },
  ],
  PREPARING: [
    { action: 'done', label: 'Done', primary: true },
    { action: 'cancel', label: "Can't make" },
  ],
  READY: [{ action: 'collect', label: 'Collected', primary: true }],
}

const TEMPERATURE_LABELS = { HOT: 'Hot', ICED: 'Iced', BLENDED: 'Blended' }

const NAV_LINK = 'flex min-h-11 items-center rounded-[10px] px-4 text-sm font-bold md:min-h-10'
const BUTTON = 'min-h-11 rounded-[12px] px-4 text-sm font-bold disabled:opacity-50'

// A Bangkok date as YYYY-MM-DD (en-CA formats dates that way).
function bangkokDate(date) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Bangkok' }).format(date)
}

// Stored times are UTC; show them as Bangkok HH:MM.
function bangkokTime(iso) {
  return new Date(iso).toLocaleTimeString('en-GB', {
    timeZone: 'Asia/Bangkok',
    hour: '2-digit',
    minute: '2-digit',
  })
}

// Orders stay in the queue across days, so mark the ones that are not from today.
function dayLabel(queueDate) {
  const now = new Date()
  if (queueDate === bangkokDate(now)) return null
  const yesterday = new Date(now.getTime() - 24 * 60 * 60 * 1000) // Bangkok has no daylight saving
  return queueDate === bangkokDate(yesterday) ? 'Yesterday' : queueDate
}

// "Latte · Iced · 50% × 1" or "Milk Tea · Iced L · 25% × 2"
function itemLabel(item) {
  const temp = TEMPERATURE_LABELS[item.temperature] ?? item.temperature
  const options = item.size === 'ONE' ? temp : `${temp} ${item.size}`
  return `${item.name} · ${options} · ${item.sweetness_percent}% × ${item.quantity}`
}

// Same header as the order history page, with Queue as the current page.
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
            <a href="/staff" aria-current="page" className={`${NAV_LINK} bg-white text-[#2B1D14]`}>
              Queue
            </a>
            <a href="/staff/history" className={`${NAV_LINK} text-[#E9DFD4]`}>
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

function OrderCard({ order, busy, onAction }) {
  const day = dayLabel(order.queue_date)
  return (
    <li className="flex flex-col gap-3 rounded-[16px] border border-[#E7DED2] bg-white p-4">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-[26px] font-extrabold leading-none">#{order.queue_number}</span>
        <span className="text-[13px] text-[#6E6257]">
          {day && <strong className="font-bold text-[#9A4F17]">{day} · </strong>}
          Paid {bangkokTime(order.paid_at)}
        </span>
      </div>
      <p className="text-[17px] font-bold">{order.customer_name}</p>
      <ul className="flex flex-col gap-1 text-sm">
        {order.items.map((item, i) => (
          <li key={i}>{itemLabel(item)}</li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        {ACTIONS[order.status].map(({ action, label, primary }) => (
          <button
            key={action}
            type="button"
            disabled={busy}
            onClick={() => onAction(order, action)}
            className={
              primary
                ? `${BUTTON} bg-[#2B1D14] text-white`
                : `${BUTTON} border border-[#E7DED2] bg-white text-[#8A2A24]`
            }
          >
            {label}
          </button>
        ))}
      </div>
    </li>
  )
}

export default function StaffHome({ username, onLogout, onUnauthorized }) {
  const [orders, setOrders] = useState(null) // null until the first load finishes
  const [loadError, setLoadError] = useState(false)
  const [message, setMessage] = useState(null)
  const [busyId, setBusyId] = useState(null) // the order whose button is being sent
  const [reloadCount, setReloadCount] = useState(0)
  const [cancelling, setCancelling] = useState(null) // the order whose Can't make dialog is open

  // Load now, then every POLL_MS. reloadCount changes after a button press to load at once.
  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const data = await fetchQueue()
        if (cancelled) return
        setOrders(data.orders)
        setLoadError(false)
      } catch (err) {
        if (cancelled) return
        if (err instanceof UnauthorizedError) onUnauthorized() // staffFetch already cleared the token
        else setLoadError(true) // keep showing the last queue and try again on the next tick
      }
    }
    load()
    const id = setInterval(load, POLL_MS)
    return () => {
      cancelled = true
      clearInterval(id)
    }
  }, [reloadCount, onUnauthorized])

  // Can't make first asks for the reason (step 22); the other buttons act at once.
  function handleAction(order, action) {
    if (action === 'cancel') setCancelling(order)
    else sendAction(order, action)
  }

  async function sendAction(order, action, body) {
    setBusyId(order.id)
    setMessage(null)
    try {
      await changeStatus(order.id, action, body)
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        onUnauthorized()
        return
      }
      setMessage(
        err.status === 409 || err.status === 404
          ? `Order #${order.queue_number} was already changed (maybe in another tab). The queue has been refreshed.`
          : 'Could not update the order. Please try again.',
      )
    } finally {
      setBusyId(null)
      setReloadCount((n) => n + 1)
    }
  }

  return (
    <div className={`min-h-screen bg-[#F5EFE6] ${FONT} text-[#241A12]`}>
      <Header username={username} onLogout={onLogout} />
      {cancelling && (
        <CancelReasonDialog
          order={cancelling}
          onBack={() => setCancelling(null)}
          onChoose={(reason) => {
            setCancelling(null)
            sendAction(cancelling, 'cancel', { reason })
          }}
        />
      )}

      <main className="mx-auto flex max-w-[1240px] flex-col gap-[18px] px-6 py-7">
        <div>
          <h1 className="text-[28px] font-extrabold tracking-[-0.02em]">Order queue</h1>
          <p className="text-sm text-[#6E6257]">Paid orders, oldest payment first · updates every 5 seconds</p>
        </div>

        {loadError && (
          <p role="alert" className="rounded-[12px] bg-[#FBE9E7] px-4 py-3 text-sm text-[#8A2A24]">
            Could not load the queue. Trying again…
          </p>
        )}
        {message && (
          <p role="status" className="rounded-[12px] bg-[#FBEBDC] px-4 py-3 text-sm text-[#9A4F17]">
            {message}
          </p>
        )}

        {orders === null ? (
          !loadError && <p className="text-[#6E6257]">Loading the queue…</p>
        ) : (
          <div className="grid gap-5 md:grid-cols-3">
            {COLUMNS.map(({ status, title, empty }) => {
              const inColumn = orders.filter((o) => o.status === status)
              return (
                <section key={status} aria-label={title} className="flex flex-col gap-3">
                  <h2 className="text-sm font-bold uppercase tracking-[0.04em] text-[#6E6257]">
                    {title} ({inColumn.length})
                  </h2>
                  {inColumn.length === 0 ? (
                    <p className="rounded-[16px] border border-dashed border-[#E7DED2] p-4 text-sm text-[#6E6257]">
                      {empty}
                    </p>
                  ) : (
                    <ul className="flex flex-col gap-3">
                      {inColumn.map((order) => (
                        <OrderCard
                          key={order.id}
                          order={order}
                          busy={busyId === order.id}
                          onAction={handleAction}
                        />
                      ))}
                    </ul>
                  )}
                </section>
              )
            })}
          </div>
        )}
      </main>
    </div>
  )
}

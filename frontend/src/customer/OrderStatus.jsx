import { useCallback, useEffect, useState } from 'react'
import { ApiError, fetchOrder, OrderNotFoundError, payOrder } from './orderApi.js'
import { removeOrder } from './orderStorage.js'
import { isFinished, useSavedOrders } from './savedOrders.js'
import Confetti from '../shared/Confetti.jsx'
import Mascot from '../shared/Mascot.jsx'
import { BackToMenu, Cup, Logo, PAGE } from '../shared/ui.jsx'

const STEPS = ['Paid', 'Making', 'Ready', 'Collected']
// Which step is the "current" one for each status (it and the steps before it are done).
const STEP_INDEX = { PAID: 0, PREPARING: 1, READY: 2, COLLECTED: 3 }
// 2 s (was 5 s until 2026-12-03): the customer sees Making / Ready soon after staff press the button.
const POLL_MS = 2000
// The mascot's pose and speech bubble for each status. A status not listed here has no mascot.
const MASCOT = {
  PAID: { pose: 'hello', bubble: "You're in the queue!" },
  PREPARING: { pose: 'making', bubble: 'Making your drinks!' },
  READY: { pose: 'cheer', bubble: 'Ready! Come pick it up.' },
  CANCELLED: { pose: 'sorry', bubble: "Sorry, we couldn't make your order." },
}

// Why the shop couldn't make the order (step 22). Orders cancelled before step 22 have no reason.
const CANCEL_REASON_TEXT = {
  SOLD_OUT: 'a drink is sold out',
  SHOP_CLOSING: 'the shop is closing',
  OTHER: 'other reason',
}

// The refund of a cancelled order (step 22). Payment is simulated, so this is a recorded status.
const REFUND_TEXT = { PENDING: 'Refund pending', REFUNDED: 'Refunded' }

// The customer's own orders among the `orders_ahead`: the same rule the server counts with (same
// queue day, smaller queue number, still PAID or PREPARING), applied to their other saved orders.
// Capped at orders_ahead so slightly old data can never claim more than the server counted.
function ownOrdersAhead(order, others) {
  const ahead = order.orders_ahead ?? 0
  return others
    .map((o) => o.order)
    .filter(
      (o) =>
        o &&
        ['PAID', 'PREPARING'].includes(o.status) &&
        o.queue_date === order.queue_date &&
        o.queue_number < order.queue_number,
    )
    .map((o) => o.queue_number)
    .sort((a, b) => a - b)
    .slice(0, ahead)
}

function aheadText(ahead, mine) {
  const numbers = mine.map((n) => `#${n}`).join(', ')
  if (mine.length === 0) return ''
  if (mine.length === 1 && ahead === 1) return ` — your order ${numbers}`
  if (mine.length === ahead) return ` — all yours (${numbers})`
  return ` — ${mine.length} ${mine.length === 1 ? 'is' : 'are'} yours (${numbers})`
}

export function Shell({ children }) {
  return (
    <main className={PAGE}>
      <div className="mx-auto flex min-h-screen w-full max-w-md flex-col p-6 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-[max(1.5rem,env(safe-area-inset-top))]">
        {children}
      </div>
    </main>
  )
}

function Message({ children }) {
  return (
    <p role="alert" className="rounded-xl border border-red-300 bg-red-50 p-3 text-red-700">
      {children}
    </p>
  )
}

// Decoration only: hidden from screen readers, because the page text already says the status.
// Bubble beside the mascot, or above a larger centred mascot when `stacked`.
function StatusMascot({ status, stacked = false }) {
  const mascot = MASCOT[status]
  if (!mascot) return null
  const drawing = <Mascot pose={mascot.pose} animated size={stacked ? 140 : 120} />
  return (
    <div
      aria-hidden="true"
      className={`flex items-center ${stacked ? 'mb-6 flex-col-reverse gap-5' : 'mt-4 justify-center gap-4'}`}
    >
      {/* key: the burst and jump play when the status becomes READY, not on every refresh. */}
      {status === 'READY' ? <Confetti key={status}>{drawing}</Confetti> : drawing}
      <div className="relative min-w-0 rounded-[20px] border border-[#E7DED2] bg-white px-4 py-3 font-semibold">
        {mascot.bubble}
        <span
          className={`absolute h-3 w-3 rotate-45 border-b border-[#E7DED2] bg-white ${
            stacked ? '-bottom-[7px] left-1/2 -ml-1.5 border-r' : '-left-[7px] top-1/2 -mt-1.5 border-l'
          }`}
        />
      </div>
    </div>
  )
}

function goHome() {
  window.location.assign('/')
}

// ---------- Mock payment gateway ----------
function PaymentScreen({ order, token, onResult, onNotFound }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState(null)
  const ref = `GA-${String(order.order_number).padStart(4, '0')}`

  async function pay(result) {
    setPending(true)
    setError(null)
    try {
      onResult(await payOrder(token, result))
    } catch (err) {
      // The server doesn't know this order (404): same as on load, "Order not found" and forgotten.
      if (err instanceof OrderNotFoundError) return onNotFound()
      setError(err instanceof ApiError && err.reason ? err.reason : 'Could not reach the server. Please try again.')
      setPending(false)
    }
  }

  return (
    <main className="min-h-screen bg-[#161D2B] font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-white">
      <div className="mx-auto flex min-h-screen w-full max-w-md flex-col p-6 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-[max(1.5rem,env(safe-area-inset-top))]">
        <div className="flex items-center justify-between">
          <button type="button" onClick={goHome} className="font-semibold">
            Cancel
          </button>
          <span className="text-sm font-bold uppercase tracking-wider text-white/80">
            Mock payment gateway
          </span>
          <span className="w-12" />
        </div>

        <p className="mt-5 rounded-xl bg-[#F5EAD3] p-3 text-center text-sm font-bold uppercase text-[#7A5A12]">
          Test mode · No real money is moved
        </p>

        <div className="mt-4 rounded-[24px] bg-white p-5 text-center text-[#161D2B]">
          <p className="text-[#5B6475]">Pay to</p>
          <p className="text-xl font-bold">Get A kiosk</p>
          <p className="mt-2 text-5xl font-extrabold">{order.total_baht.toFixed(2)} ฿</p>
          <div className="mx-auto mt-4 flex h-44 w-44 items-center justify-center rounded-[18px] border border-[#E3E6EC]">
            <svg width="120" height="120" viewBox="0 0 120 120" aria-hidden="true">
              <rect x="6" y="6" width="34" height="34" rx="4" fill="none" stroke="#2B3040" strokeWidth="6" />
              <rect x="16" y="16" width="14" height="14" fill="#2B3040" />
              <rect x="80" y="6" width="34" height="34" rx="4" fill="none" stroke="#2B3040" strokeWidth="6" />
              <rect x="90" y="16" width="14" height="14" fill="#2B3040" />
              <rect x="6" y="80" width="34" height="34" rx="4" fill="none" stroke="#2B3040" strokeWidth="6" />
              <rect x="16" y="90" width="14" height="14" fill="#2B3040" />
              {[[52, 14], [60, 30], [48, 48], [70, 54], [86, 62], [58, 70], [76, 86], [96, 92], [50, 96], [64, 104]].map(
                ([x, y]) => (
                  <rect key={`${x}-${y}`} x={x} y={y} width="8" height="8" fill="#2B3040" />
                ),
              )}
            </svg>
          </div>
          <p className="mt-2 text-sm text-[#5B6475]">Sample QR — scanning it does nothing</p>
          <div className="mt-3 border-t border-[#E3E6EC] pt-3 text-left text-sm text-[#5B6475]">
            Ref {ref}
          </div>
        </div>

        <div className="mt-auto space-y-3 pt-8">
          {error && <Message>{error}</Message>}
          <p className="text-center text-sm text-white/80">Choose what the “bank” answers:</p>
          <button
            type="button"
            disabled={pending}
            onClick={() => pay('success')}
            className="w-full rounded-[20px] bg-[#7BAE87] p-4 text-lg font-bold text-[#10261A] disabled:opacity-50"
          >
            Simulate payment success
          </button>
          <button
            type="button"
            disabled={pending}
            onClick={() => pay('failure')}
            className="w-full rounded-[20px] border-2 border-[#E9A9A0] p-4 text-lg font-bold text-[#F3B8B0] disabled:opacity-50"
          >
            Simulate payment failure
          </button>
        </div>
      </div>
    </main>
  )
}

// ---------- Payment failed ----------
function FailedScreen({ order, token, onRetry }) {
  return (
    <Shell>
      <BackToMenu />
      <div className="flex flex-1 flex-col items-center justify-center text-center">
        <div aria-hidden="true">
          <Mascot pose="dizzy" animated size={140} />
        </div>
        <h1 className="mt-6 text-[28px] font-extrabold">Payment didn’t go through</h1>
        <p className="mt-3 text-[#6E6257]">
          Order #{order.order_number} was <strong className="text-[#241A12]">not</strong> sent to the
          shop and no money was taken.
        </p>
      </div>
      <div className="space-y-3">
        <button
          type="button"
          onClick={onRetry}
          className="w-full rounded-[20px] bg-[#2B1D14] p-4 text-lg font-bold text-white"
        >
          Try again
        </button>
        <button
          type="button"
          onClick={() => {
            removeOrder(token) // the customer gave up on this unpaid order
            goHome()
          }}
          className="w-full rounded-[20px] border border-[#E7DED2] bg-white p-4 text-lg font-bold"
        >
          Start a new order
        </button>
      </div>
    </Shell>
  )
}

// ---------- Collected ----------
function CollectedScreen({ order }) {
  const seen = new Set()
  const cups = order.items.filter((i) => !seen.has(i.name) && seen.add(i.name))
  return (
    <Shell>
      <BackToMenu />
      <div className="flex flex-1 flex-col items-center justify-center text-center">
        <div aria-hidden="true">
          <Mascot pose="collected" size={140} />
        </div>
        <h1 className="mt-6 max-w-full text-[30px] font-extrabold wrap-anywhere">Enjoy, {order.customer_name}!</h1>
        <p className="mt-2 text-[#6E6257]">
          Queue #{order.queue_number} · Order #{order.order_number} collected
        </p>
        <div className="mt-4 flex gap-1">
          {cups.map((i) => (
            <div key={i.name} className="flex h-14 w-14 items-center justify-center rounded-full bg-[#F3E9D8]">
              <Cup category={i.category} size={36} />
            </div>
          ))}
        </div>
      </div>
      <button
        type="button"
        onClick={goHome}
        className="w-full rounded-[20px] bg-[#2B1D14] p-4 text-lg font-bold text-white"
      >
        Order again
      </button>
      <p className="mt-3 text-center text-sm text-[#6E6257]">The saved order is cleared from this browser</p>
    </Shell>
  )
}

// ---------- Paid / making / ready ----------
function QueueScreen({ order, others }) {
  const ready = order.status === 'READY'
  const mine = ownOrdersAhead(order, others)
  const current = STEP_INDEX[order.status] ?? 0
  const names = order.items.map((i) => i.name).join(', ')
  return (
    <Shell>
      <BackToMenu />
      <div className="mt-4 flex items-center justify-between">
        <span className="min-w-0 text-lg font-extrabold wrap-anywhere">Hi {order.customer_name}</span>
        <span className="ml-2 flex shrink-0 items-center gap-2 text-sm font-semibold text-[#4A6B52]">
          <span className="h-2 w-2 rounded-full bg-[#4A6B52]" /> Live updates
        </span>
      </div>

      <section
        className={`mt-5 rounded-[24px] p-5 text-center text-white ${ready ? 'bg-[#4A6B52]' : 'bg-[#2B1D14]'}`}
      >
        <p className="text-sm font-bold uppercase tracking-wider text-white/80">
          {ready ? 'Ready for pickup' : 'Your queue number'}
        </p>
        <p className="text-[72px] font-extrabold leading-none">#{order.queue_number}</p>
        <p className="mt-2 text-xl font-bold wrap-anywhere">
          {ready ? `${order.customer_name}, your drinks are ready!` : order.status === 'PREPARING' ? 'Making your drinks' : 'Paid — in the queue'}
        </p>
        <div className="mt-4 flex justify-between border-t border-dashed border-white/40 pt-3 text-sm text-white/90">
          <span>
            Order #{order.order_number} · {order.customer_name}
          </span>
          <span className="ml-2 truncate text-right">{ready ? 'Show this at the counter' : names}</span>
        </div>
      </section>

      <ol className="mt-4 flex justify-between rounded-[20px] border border-[#E7DED2] bg-white p-4">
        {STEPS.map((label, i) => {
          const done = i <= current // the current step has already happened (e.g. PAID → "Paid" ✓)
          const active = i === current
          const color = ready ? '#4A6B52' : '#2B1D14'
          return (
            <li key={label} className="flex flex-1 flex-col items-center gap-1 text-sm">
              <span
                className="flex h-9 w-9 items-center justify-center rounded-full border-2 text-white"
                style={{
                  borderColor: done || active ? color : '#E7DED2',
                  background: done ? color : 'transparent',
                }}
              >
                {done ? '✓' : ''}
              </span>
              <span className={active ? 'font-bold' : 'text-[#6E6257]'}>{label}</span>
            </li>
          )
        })}
      </ol>

      <StatusMascot status={order.status} />

      {ready ? (
        <p className="mt-4 rounded-[20px] bg-[#E6EFE8] p-4 font-semibold text-[#2F4A37]">
          Head to the Get A kiosk and tell staff your number and name.
        </p>
      ) : (
        <p className="mt-4 rounded-[20px] border border-[#E7DED2] bg-white p-4 text-[#6E6257]">
          <span className="mr-2 text-2xl font-extrabold text-[#8A5A2B]">{order.orders_ahead ?? 0}</span>
          {order.orders_ahead === 1 ? 'order' : 'orders'} ahead of you
          {aheadText(order.orders_ahead ?? 0, mine)}. We’ll show it here the moment it’s ready.
        </p>
      )}
    </Shell>
  )
}

// Shows one order, found by the token in the address (/order/<token>). No login.
export default function OrderStatus({ token }) {
  const [order, setOrder] = useState(null)
  const [state, setState] = useState('loading') // loading | ok | notfound | error
  const [retrying, setRetrying] = useState(false) // "Try again" after a failed payment

  const load = useCallback(
    () =>
      fetchOrder(token)
        .then((data) => {
          setOrder(data)
          setState('ok')
        })
        .catch((err) => {
          // A failed refresh must not wipe an order that is already on screen.
          setState((s) => (s === 'ok' ? s : err instanceof OrderNotFoundError ? 'notfound' : 'error'))
        }),
    [token],
  )

  useEffect(() => {
    load()
  }, [load])

  // Live updates while the order is in the shop's hands.
  const status = order?.status
  useEffect(() => {
    if (!['PAID', 'PREPARING', 'READY'].includes(status)) return undefined
    const id = setInterval(() => {
      if (!document.hidden) load()
    }, POLL_MS)
    return () => clearInterval(id)
  }, [status, load])

  // Forget this order once it can't be followed any more: the server doesn't know it (e.g. the
  // database was re-seeded) or it is finished (COLLECTED, or CANCELLED with no refund pending: step
  // 22 keeps a pending refund so the menu can show it). Otherwise the menu would keep counting a
  // dead or finished order in "View active orders". Only this order is removed; the customer's other
  // saved orders stay.
  const finished = isFinished(order)
  useEffect(() => {
    if (state === 'notfound' || finished) removeOrder(token)
  }, [state, finished, token])

  // The customer's other saved orders, only for "your order #n" in the orders-ahead text. Loaded
  // when the page opens and again whenever the count ahead changes (no regular refresh): one of their
  // own orders leaving the queue always changes that count.
  const { orders: others } = useSavedOrders(token, order?.orders_ahead, { poll: false })

  if (state === 'loading')
    return (
      <Shell>
        <Logo />
        <p className="mt-6 text-[#6E6257]">Loading your order…</p>
      </Shell>
    )
  if (state === 'notfound')
    return (
      <Shell>
        <BackToMenu />
        <div className="mt-4">
          <Logo />
        </div>
        <div className="mt-6">
          <Message>Order not found. Check your link.</Message>
        </div>
      </Shell>
    )
  if (state === 'error')
    return (
      <Shell>
        <Logo />
        <div className="mt-6">
          <Message>Cannot reach the server. Is the API running?</Message>
        </div>
      </Shell>
    )

  const handleResult = (updated) => {
    setOrder(updated)
    setRetrying(false)
  }

  if (order.status === 'PENDING_PAYMENT' || (order.status === 'PAYMENT_FAILED' && retrying))
    return (
      <PaymentScreen
        order={order}
        token={token}
        onResult={handleResult}
        onNotFound={() => setState('notfound')}
      />
    )
  if (order.status === 'PAYMENT_FAILED')
    return <FailedScreen order={order} token={token} onRetry={() => setRetrying(true)} />
  if (order.status === 'COLLECTED') return <CollectedScreen order={order} />
  if (order.status === 'CANCELLED')
    return (
      <Shell>
        <BackToMenu />
        <div className="flex flex-1 flex-col items-center justify-center text-center">
          <StatusMascot status={order.status} stacked />
          <h1 className="text-[26px] font-extrabold">Sorry, we can’t make this order</h1>
          {CANCEL_REASON_TEXT[order.cancel_reason] && (
            <p className="mt-2 font-semibold">Reason: {CANCEL_REASON_TEXT[order.cancel_reason]}</p>
          )}
          {REFUND_TEXT[order.refund_status] && (
            <p className="mt-3 rounded-full bg-[#FBEBDC] px-4 py-1.5 text-sm font-bold text-[#9A4F17]">
              {REFUND_TEXT[order.refund_status]} · {order.total_baht} ฿
            </p>
          )}
          <p className="mt-2 text-[#6E6257]">Please ask the shop, or start a new order.</p>
        </div>
        <button
          type="button"
          onClick={goHome}
          className="w-full rounded-[20px] bg-[#2B1D14] p-4 text-lg font-bold text-white"
        >
          Start a new order
        </button>
      </Shell>
    )
  return <QueueScreen order={order} others={others} />
}

import { useEffect, useState } from 'react'
import { ApiError, createOrder, fetchMenu } from './orderApi.js'
import { addOrder } from './orderStorage.js'
import { useSavedOrders } from './savedOrders.js'
import DrinkCup from '../shared/DrinkCup.jsx'
import MascotPeek from '../shared/MascotPeek.jsx'
import { BackButton, Logo, PAGE, Stepper } from '../shared/ui.jsx'

const TEMPERATURE_LABELS = { HOT: 'Hot', ICED: 'Iced', BLENDED: 'Blended' }
const SWEETNESS_OPTIONS = [0, 25, 50, 100]
const MAX_QTY = 10
// The menu fills the visible screen and only its drink list scrolls. On screens under 600 px high
// (e.g. a phone on its side) there is no room for that, so the whole page scrolls as usual.
const MENU_LAYOUT =
  '[@media(min-height:600px)]:fixed [@media(min-height:600px)]:inset-0 [@media(min-height:600px)]:mx-auto [@media(min-height:600px)]:flex [@media(min-height:600px)]:w-full [@media(min-height:600px)]:max-w-md [@media(min-height:600px)]:flex-col [@media(min-height:600px)]:px-6 [@media(min-height:600px)]:pt-[max(1.5rem,env(safe-area-inset-top))]'
const MENU_LIST_SCROLL =
  '[@media(min-height:600px)]:min-h-0 [@media(min-height:600px)]:flex-1 [@media(min-height:600px)]:overflow-y-auto [@media(min-height:600px)]:overscroll-contain'

// "Iced", "Iced M" ... (size is hidden when the drink has only one size)
function variantLabel(v) {
  const temp = TEMPERATURE_LABELS[v.temperature] ?? v.temperature
  return v.size === 'ONE' ? temp : `${temp} ${v.size}`
}

function lineKey(line) {
  return `${line.variant.id}-${line.sweetness}`
}

// ---------- Screen 1: menu ----------
function MenuScreen({ menu, cart, onPick, onQuantity, onViewOrder }) {
  // This browser's unfinished orders, and its cancelled orders with a refund pending (step 22).
  const { orders: active, refunds, loaded } = useSavedOrders()
  const categories = [...new Set(menu.map((d) => d.category))]
  const [category, setCategory] = useState('All')
  const shown = category === 'All' ? menu : menu.filter((d) => d.category === category)
  const count = cart.reduce((n, l) => n + l.quantity, 0)
  const total = cart.reduce((sum, l) => sum + l.variant.price_baht * l.quantity, 0)

  return (
    <div className={MENU_LAYOUT}>
      <div className="flex items-end justify-between">
        <Logo />
        {/* The drawing has 5.36 px of empty space under its counter (at the default width of 140):
            move it down by that much so the counter lines up with the bottom of the logo. */}
        <div className="relative top-[5.36px] flex shrink-0">
          <MascotPeek />
        </div>
      </div>
      <h1 className="mt-6 text-[40px] font-extrabold leading-[1.05] tracking-tight">
        Skip the line
        <br />
        before class.
      </h1>
      <p className="mt-2 text-[#6E6257]">Order now, pick up at the kiosk.</p>

      {/* Step 22: one notice per cancelled order whose refund is pending; it opens that order,
          which shows the reason. It disappears once staff press Mark refunded (2 s refresh). */}
      {loaded && refunds.length > 0 && (
        <ul className="mt-4 space-y-2">
          {refunds.map(({ token, order }) => (
            <li key={token}>
              <a
                href={`/order/${token}`}
                className="block rounded-[18px] bg-[#FBEBDC] p-3 text-[#9A4F17]"
              >
                <span className="block font-bold">
                  Refund pending · Order #{order.queue_number ?? order.order_number} ·{' '}
                  {order.total_baht} ฿
                </span>
                <span className="block text-sm">We couldn’t make this order. Tap to see why.</span>
              </a>
            </li>
          ))}
        </ul>
      )}

      {/* Always opens the list, even for one order, so the label always matches what opens. */}
      {loaded && active.length > 0 && (
        <a
          href="/orders"
          className="mt-4 block rounded-[18px] border-2 border-[#2B1D14] bg-white p-3 text-center font-bold"
        >
          View active orders ({active.length})
        </a>
      )}

      <div className="-mx-1 mt-5 flex shrink-0 gap-2 overflow-x-auto px-1 pb-1">
        {['All', ...categories].map((c) => (
          <button
            key={c}
            type="button"
            onClick={() => setCategory(c)}
            className={`shrink-0 rounded-full border px-4 py-2 font-semibold ${
              category === c ? 'border-[#2B1D14] bg-[#2B1D14] text-white' : 'border-[#E7DED2] bg-white'
            }`}
          >
            {c}
          </button>
        ))}
      </div>

      {/* key: each category's list starts at the top. px-1 / pt-1 leave room for focus outlines. */}
      <ul key={category} className={`-mx-1 mt-3 space-y-3 px-1 pb-28 pt-1 ${MENU_LIST_SCROLL}`}>
        {shown.map((drink) => {
          // This drink's lines in the order: one per option + sweetness, each with its own − n +.
          const lines = cart.filter((l) => l.drink.id === drink.id)
          const soldOut = !drink.available
          // Sold-out options (step 18) don't count for the "from" price or the temperature tags.
          const options = soldOut ? drink.variants : drink.variants.filter((v) => v.available)
          const temps = [...new Set(options.map((v) => v.temperature))]
          const from = Math.min(...options.map((v) => v.price_baht))
          return (
            <li
              key={drink.id}
              className={`rounded-[20px] bg-white ${
                lines.length > 0 ? 'border-2 border-[#2B1D14]' : 'border border-[#E7DED2]'
              }`}
            >
              {/* Tapping the card (or its +) opens the option screen to add another option. */}
              <button
                type="button"
                onClick={() => onPick(drink)}
                disabled={soldOut}
                aria-label={soldOut ? `${drink.name}, sold out` : `Add ${drink.name}`}
                className="flex w-full items-center gap-3 rounded-[20px] p-3 text-left disabled:cursor-not-allowed disabled:opacity-50"
              >
                <DrinkCup id={drink.id} name={drink.name} size={70} />
                <div className="min-w-0 flex-1">
                  <div className="text-lg font-bold">{drink.name}</div>
                  <div className="mt-1 flex flex-wrap items-center gap-1 text-sm text-[#6E6257]">
                    {temps.map((t) => (
                      <span key={t} className="rounded-md bg-[#F0EDE4] px-2 py-0.5 text-xs font-semibold">
                        {TEMPERATURE_LABELS[t] ?? t}
                      </span>
                    ))}
                    <span className="ml-1">from {from} ฿</span>
                  </div>
                </div>
                {soldOut ? (
                  <span className="shrink-0 rounded-full bg-[#E7DED2] px-3 py-2 text-sm font-bold text-[#4A4038]">
                    Sold out
                  </span>
                ) : (
                  <span
                    aria-hidden="true"
                    className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-[#2B1D14] text-xl text-white"
                  >
                    +
                  </span>
                )}
              </button>
              {lines.length > 0 && (
                <ul className="mx-3 divide-y divide-[#E7DED2] border-t border-[#E7DED2]">
                  {lines.map((l) => (
                    <li key={lineKey(l)} className="flex items-center justify-between gap-3 py-2">
                      <span className="min-w-0 text-sm font-semibold">
                        {variantLabel(l.variant)} · {l.sweetness}% sweet
                      </span>
                      {/* − at 1 removes the line. */}
                      <Stepper
                        value={l.quantity}
                        min={0}
                        max={MAX_QTY}
                        label={`${drink.name} ${variantLabel(l.variant)} ${l.sweetness}% sweet`}
                        onChange={(q) => onQuantity(l, q)}
                      />
                    </li>
                  ))}
                </ul>
              )}
            </li>
          )
        })}
      </ul>

      {count > 0 && (
        <div className="fixed inset-x-0 bottom-0 mx-auto w-full max-w-md px-6 pb-[max(1rem,env(safe-area-inset-bottom))]">
          <div className="flex items-center gap-3 rounded-[22px] bg-[#2B1D14] p-3 text-white">
            <div className="flex h-12 w-12 items-center justify-center rounded-[14px] bg-white/15 text-lg font-bold">
              {count}
            </div>
            <div className="flex-1">
              <div className="text-sm text-white/80">{count === 1 ? '1 drink' : `${count} drinks`}</div>
              <div className="text-xl font-extrabold">{total} ฿</div>
            </div>
            <button
              type="button"
              onClick={onViewOrder}
              className="rounded-[14px] bg-white px-4 py-3 font-bold text-[#241A12]"
            >
              View order →
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

// ---------- Screen 2: choose type / sweetness / quantity ----------
function DetailScreen({ drink, onBack, onAdd }) {
  const [variantId, setVariantId] = useState((drink.variants.find((v) => v.available) ?? drink.variants[0]).id)
  const [sweetness, setSweetness] = useState(100)
  const [quantity, setQuantity] = useState(1)
  const variant = drink.variants.find((v) => v.id === variantId)

  return (
    <>
      <div className="flex items-center justify-between">
        <BackButton onClick={onBack} label="Back to menu" />
        <span className="text-sm font-bold uppercase tracking-wider text-[#6E6257]">{drink.category}</span>
        <span className="w-11" />
      </div>

      <div className="mt-4 flex justify-center rounded-[24px] bg-[#E9E4D8] py-6">
        <DrinkCup id={drink.id} name={drink.name} size={120} />
      </div>

      <h1 className="mt-5 text-[34px] font-extrabold">{drink.name}</h1>
      {drink.variants.length > 1 && (
        <p className="text-[#6E6257]">Price depends on the type.</p>
      )}

      <h2 className="mt-4 font-bold">Choose a type</h2>
      <div className="mt-2 grid grid-cols-3 gap-3">
        {drink.variants.map((v) => (
          <button
            key={v.id}
            type="button"
            onClick={() => setVariantId(v.id)}
            aria-pressed={v.id === variantId}
            disabled={!v.available}
            className={`rounded-[18px] border p-3 text-center disabled:cursor-not-allowed disabled:opacity-50 ${
              v.id === variantId ? 'border-[#2B1D14] bg-[#2B1D14] text-white' : 'border-[#E7DED2] bg-white'
            }`}
          >
            <div className="font-bold">{variantLabel(v)}</div>
            <div className={`text-sm ${v.id === variantId ? 'text-white/80' : 'text-[#6E6257]'}`}>
              {v.available ? `${v.price_baht} ฿` : 'Sold out'}
            </div>
          </button>
        ))}
      </div>

      <h2 className="mt-4 font-bold">Sweetness</h2>
      <div className="mt-2 flex gap-2">
        {SWEETNESS_OPTIONS.map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => setSweetness(s)}
            aria-pressed={s === sweetness}
            className={`flex-1 rounded-full border px-2 py-2 text-sm font-semibold ${
              s === sweetness ? 'border-[#2B1D14] bg-[#2B1D14] text-white' : 'border-[#E7DED2] bg-white'
            }`}
          >
            {s}%
          </button>
        ))}
      </div>

      <div className="mt-4 flex items-center justify-between rounded-[18px] border border-[#E7DED2] bg-white p-3">
        <span className="font-bold">Quantity</span>
        <Stepper value={quantity} onChange={setQuantity} min={1} max={MAX_QTY} label={drink.name} />
      </div>

      <button
        type="button"
        onClick={() => onAdd({ drink, variant, sweetness, quantity })}
        className="mt-6 w-full rounded-[20px] bg-[#2B1D14] p-4 text-lg font-bold text-white"
      >
        Add to order · {variant.price_baht * quantity} ฿
      </button>
    </>
  )
}

// ---------- Screen 3: your order + pickup name ----------
function OrderScreen({ cart, onBack, onQuantity, onPlaced }) {
  const [name, setName] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState(null)

  // Only an estimate for the screen; the server calculates the real total.
  const total = cart.reduce((sum, l) => sum + l.variant.price_baht * l.quantity, 0)
  const trimmed = name.trim()
  const canSubmit = cart.length > 0 && trimmed.length >= 1 && trimmed.length <= 20 && !pending

  async function handleSubmit(event) {
    event.preventDefault()
    setPending(true)
    setError(null)
    try {
      const order = await createOrder(
        trimmed,
        cart.map((l) => ({
          variant_id: l.variant.id,
          quantity: l.quantity,
          sweetness_percent: l.sweetness,
        })),
      )
      addOrder(order.customer_token)
      onPlaced(order.customer_token)
    } catch (err) {
      setError(err instanceof ApiError && err.reason ? err.reason : 'Could not place the order. Please try again.')
      setPending(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex min-h-[calc(100vh-3rem)] flex-col">
      <div className="flex items-center justify-between">
        <BackButton onClick={onBack} label="Back to menu" />
        <h1 className="text-xl font-bold">Your order</h1>
        <span className="w-11" />
      </div>

      {cart.length === 0 ? (
        <p className="mt-6 text-[#6E6257]">Your order is empty. Go back and add a drink.</p>
      ) : (
        <ul className="mt-5 divide-y divide-[#E7DED2] rounded-[20px] border border-[#E7DED2] bg-white px-3">
          {cart.map((l) => (
            <li key={lineKey(l)} className="flex items-center gap-3 py-3">
              <DrinkCup id={l.drink.id} name={l.drink.name} size={48} />
              <div className="min-w-0 flex-1">
                <div className="font-bold">{l.drink.name}</div>
                <div className="text-sm text-[#6E6257]">
                  {variantLabel(l.variant)} · {l.variant.price_baht} ฿ each · {l.sweetness}% sweet
                </div>
              </div>
              <Stepper
                value={l.quantity}
                min={0}
                max={MAX_QTY}
                label={l.drink.name}
                onChange={(q) => onQuantity(l, q)}
              />
            </li>
          ))}
        </ul>
      )}

      <div className="mt-4 rounded-[20px] border border-[#E7DED2] bg-white p-4">
        <label className="block font-bold" htmlFor="pickup-name">
          Name for pickup
        </label>
        <input
          id="pickup-name"
          className="mt-2 h-[54px] w-full rounded-[16px] border-2 border-[#2B1D14] bg-[#F0EDE4] px-4 text-lg font-semibold"
          value={name}
          maxLength={20}
          onChange={(e) => setName(e.target.value)}
        />
        <p className="mt-2 text-sm text-[#6E6257]">
          The shop calls this name with your queue number. A nickname is fine.
        </p>
      </div>

      <div className="mt-4 space-y-1 px-1 text-[#6E6257]">
        {cart.map((l) => (
          <div key={lineKey(l)} className="flex justify-between">
            <span>
              {l.drink.name} · {variantLabel(l.variant)} × {l.quantity}
            </span>
            <span>{l.variant.price_baht * l.quantity} ฿</span>
          </div>
        ))}
        <div className="flex justify-between pt-2 text-2xl font-extrabold text-[#241A12]">
          <span>Total</span>
          <span>{total} ฿</span>
        </div>
      </div>

      {error && (
        <p role="alert" className="mt-3 rounded-xl border border-red-300 bg-red-50 p-3 text-red-700">
          {error}
        </p>
      )}

      <div className="mt-auto pt-8">
        <button
          type="submit"
          disabled={!canSubmit}
          className="w-full rounded-[20px] bg-[#2B1D14] p-4 text-lg font-bold text-white disabled:opacity-40"
        >
          {pending ? 'Placing order…' : `Place order · ${total} ฿`}
        </button>
      </div>
    </form>
  )
}

export default function OrderPage() {
  const [menu, setMenu] = useState([])
  const [menuStatus, setMenuStatus] = useState('loading') // loading | ok | error
  const [cart, setCart] = useState([])
  const [screen, setScreen] = useState('menu') // menu | detail | order
  const [drink, setDrink] = useState(null)

  useEffect(() => {
    let cancelled = false
    fetchMenu()
      .then((data) => {
        if (!cancelled) {
          setMenu(data)
          setMenuStatus('ok')
        }
      })
      .catch(() => {
        if (!cancelled) setMenuStatus('error')
      })
    return () => {
      cancelled = true
    }
  }, [])

  function addToCart({ drink: d, variant, sweetness, quantity }) {
    setCart((lines) => {
      // Same drink option + sweetness merges into one line (quantity capped like the server).
      const found = lines.find((l) => l.variant.id === variant.id && l.sweetness === sweetness)
      if (found) {
        return lines.map((l) =>
          l === found ? { ...l, quantity: Math.min(MAX_QTY, l.quantity + quantity) } : l,
        )
      }
      return [...lines, { drink: d, variant, sweetness, quantity }]
    })
    setScreen('menu')
  }

  // Quantity 0 removes the line.
  function setQuantity(line, quantity) {
    setCart((lines) =>
      quantity <= 0
        ? lines.filter((l) => l !== line)
        : lines.map((l) => (l === line ? { ...l, quantity } : l)),
    )
  }

  return (
    <main className={PAGE}>
      <div className="mx-auto w-full max-w-md p-6 pt-[max(1.5rem,env(safe-area-inset-top))]">
        {menuStatus === 'loading' && <p className="text-[#6E6257]">Loading menu…</p>}
        {menuStatus === 'error' && (
          <p role="alert" className="rounded-xl border border-red-300 bg-red-50 p-3 text-red-700">
            Cannot reach the server. Is the API running?
          </p>
        )}
        {menuStatus === 'ok' && screen === 'menu' && (
          <MenuScreen
            menu={menu}
            cart={cart}
            onPick={(d) => {
              setDrink(d)
              setScreen('detail')
            }}
            onQuantity={setQuantity}
            onViewOrder={() => setScreen('order')}
          />
        )}
        {menuStatus === 'ok' && screen === 'detail' && drink && (
          <DetailScreen drink={drink} onBack={() => setScreen('menu')} onAdd={addToCart} />
        )}
        {menuStatus === 'ok' && screen === 'order' && (
          <OrderScreen
            cart={cart}
            onBack={() => setScreen('menu')}
            onQuantity={setQuantity}
            onPlaced={(token) => window.location.assign(`/order/${encodeURIComponent(token)}`)}
          />
        )}
      </div>
    </main>
  )
}

import { useEffect, useState } from 'react'
import { UnauthorizedError } from './staffApi.js'
import { fetchStaffMenu, setDrinkAvailable } from './menuApi.js'
import { FONT } from '../shared/ui.jsx'

// Staff sold-out switch (/staff/menu, PLAN step 18). One switch per drink: it turns every size and
// temperature of the drink on or off together. The server refuses new orders and payments for a
// sold-out drink; orders already paid are not changed, so the page warns about them.

const BOX = 'rounded-[20px] border border-[#E7DED2] bg-white'
const FIELD =
  'min-h-11 rounded-[10px] border border-[#E7DED2] bg-white px-3 text-sm font-medium md:min-h-10'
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
          <nav aria-label="Staff pages" className="flex flex-wrap gap-1.5 rounded-[12px] bg-[#3E2C20] p-1">
            <a href="/staff" className={`${NAV_LINK} text-[#E9DFD4]`}>
              Queue
            </a>
            <a href="/staff/history" className={`${NAV_LINK} text-[#E9DFD4]`}>
              Order history
            </a>
            <a href="/staff/menu" aria-current="page" className={`${NAV_LINK} bg-white text-[#2B1D14]`}>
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

function DrinkRow({ drink, busy, onToggle }) {
  const label = drink.available ? 'Available' : 'Sold out'
  return (
    <li className="flex items-center justify-between gap-3 px-4 py-3">
      <div className="min-w-0">
        <div className={`font-bold ${drink.available ? '' : 'text-[#8A7F75] line-through'}`}>{drink.name}</div>
        <div className="text-xs text-[#6E6257]">
          {drink.variants.length === 1 ? '1 option' : `${drink.variants.length} options`}
        </div>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={drink.available}
        aria-label={`${drink.name}: ${label}`}
        disabled={busy}
        onClick={() => onToggle(drink, !drink.available)}
        className={`flex min-h-11 shrink-0 items-center gap-2 rounded-full px-3 text-sm font-bold disabled:opacity-50 md:min-h-10 ${
          drink.available ? 'bg-[#E3F0E8] text-[#1D4A35]' : 'bg-[#FBE9E7] text-[#8A2A24]'
        }`}
      >
        <span
          aria-hidden="true"
          className={`relative h-5 w-9 rounded-full ${drink.available ? 'bg-[#2F7A55]' : 'bg-[#C9BFB4]'}`}
        >
          <span
            className={`absolute top-0.5 h-4 w-4 rounded-full bg-white transition-all ${
              drink.available ? 'left-[18px]' : 'left-0.5'
            }`}
          />
        </span>
        {label}
      </button>
    </li>
  )
}

export default function StaffMenu({ username, onLogout, onUnauthorized }) {
  const [drinks, setDrinks] = useState(null)
  const [loadError, setLoadError] = useState(false)
  const [reloadCount, setReloadCount] = useState(0)
  const [search, setSearch] = useState('')
  const [busyId, setBusyId] = useState(null)
  const [notice, setNotice] = useState(null) // { kind: 'warn' | 'error', text }

  useEffect(() => {
    let cancelled = false
    fetchStaffMenu()
      .then((data) => {
        if (cancelled) return
        setDrinks(data.drinks)
        setLoadError(false)
      })
      .catch((err) => {
        if (cancelled) return
        if (err instanceof UnauthorizedError) onUnauthorized()
        else setLoadError(true)
      })
    return () => {
      cancelled = true
    }
  }, [reloadCount, onUnauthorized])

  async function handleToggle(drink, available) {
    setBusyId(drink.id)
    setNotice(null)
    try {
      const res = await setDrinkAvailable(drink.id, available)
      setDrinks((list) =>
        list.map((d) =>
          d.id === res.id
            ? { ...d, available: res.available, variants: d.variants.map((v) => ({ ...v, available: res.available })) }
            : d,
        ),
      )
      if (!res.available && res.paid_orders_affected > 0) {
        const n = res.paid_orders_affected
        setNotice({
          kind: 'warn',
          text: `${n} paid order${n === 1 ? '' : 's'} today contain${n === 1 ? 's' : ''} ${res.name}. Check the queue.`,
        })
      }
    } catch (err) {
      if (err instanceof UnauthorizedError) return onUnauthorized()
      setNotice({ kind: 'error', text: `Could not change ${drink.name}. Please try again.` })
    } finally {
      setBusyId(null)
    }
  }

  const query = search.trim().toLowerCase()
  const shown = (drinks ?? []).filter((d) => d.name.toLowerCase().includes(query))
  const categories = [...new Set(shown.map((d) => d.category))]
  const soldOutCount = (drinks ?? []).filter((d) => !d.available).length

  let content
  if (loadError) {
    content = (
      <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-[20px] border border-[#F1C9C4] bg-[#FBE9E7] p-4 text-sm text-[#8A2A24]">
        <span>Could not load the menu. Please try again.</span>
        <button
          type="button"
          onClick={() => setReloadCount((n) => n + 1)}
          className="min-h-11 rounded-[10px] border border-[#8A2A24] bg-white px-3.5 font-semibold md:min-h-10"
        >
          Try again
        </button>
      </div>
    )
  } else if (drinks === null) {
    content = (
      <p className={`${BOX} p-6 text-center text-sm text-[#6E6257]`} aria-live="polite">
        Loading menu…
      </p>
    )
  } else if (shown.length === 0) {
    content = <p className={`${BOX} p-8 text-center text-sm text-[#6E6257]`}>No drinks match “{search}”</p>
  } else {
    content = (
      <div className="grid gap-[18px] md:grid-cols-2">
        {categories.map((category) => (
          <section key={category} className={BOX}>
            <h2 className="border-b border-[#E7DED2] px-4 py-3 text-sm font-bold uppercase tracking-wider text-[#6E6257]">
              {category}
            </h2>
            <ul className="divide-y divide-[#EFE8DE]">
              {shown
                .filter((d) => d.category === category)
                .map((drink) => (
                  <DrinkRow key={drink.id} drink={drink} busy={busyId === drink.id} onToggle={handleToggle} />
                ))}
            </ul>
          </section>
        ))}
      </div>
    )
  }

  return (
    <div className={`min-h-screen bg-[#F5EFE6] ${FONT} text-[#241A12]`}>
      <Header username={username} onLogout={onLogout} />

      <main className="mx-auto flex max-w-[1240px] flex-col gap-[18px] px-6 py-7">
        <div>
          <h1 className="text-[28px] font-extrabold tracking-[-0.02em]">Menu</h1>
          <p className="text-sm text-[#6E6257]">
            Mark a drink sold out when an ingredient runs out. Customers can't order or pay for it until you switch it back on.
          </p>
        </div>

        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Search
            <input
              type="search"
              value={search}
              placeholder="Drink name"
              onChange={(e) => setSearch(e.target.value)}
              className={FIELD}
            />
          </label>
          {drinks && (
            <p className="min-h-11 content-center text-sm text-[#6E6257]" aria-live="polite">
              {soldOutCount === 0 ? 'Nothing sold out' : `${soldOutCount} sold out`}
            </p>
          )}
        </div>

        {notice && (
          <p
            role={notice.kind === 'error' ? 'alert' : 'status'}
            className={`rounded-[20px] border p-4 text-sm font-semibold ${
              notice.kind === 'error'
                ? 'border-[#F1C9C4] bg-[#FBE9E7] text-[#8A2A24]'
                : 'border-[#F3D9B8] bg-[#FBEBDC] text-[#9A4F17]'
            }`}
          >
            {notice.text}
          </p>
        )}

        {content}

        <p className="text-[13px] text-[#6E6257]">
          Orders already paid are not changed. Use “Can't make” in the queue if one can't be made.
        </p>
      </main>
    </div>
  )
}

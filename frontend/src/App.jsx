import { useEffect, useState } from 'react'

// Prices come from the backend (data/menu.json -> SQLite). Never hard-code them here.
const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

function App() {
  const [menu, setMenu] = useState([])
  const [status, setStatus] = useState('loading') // loading | ok | error

  useEffect(() => {
    let cancelled = false
    fetch(`${API_URL}/menu`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json()
      })
      .then((data) => {
        if (!cancelled) {
          setMenu(data)
          setStatus('ok')
        }
      })
      .catch(() => {
        if (!cancelled) setStatus('error')
      })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <main className="mx-auto max-w-md p-6 font-sans">
      <h1 className="mb-4 text-3xl font-bold">Get A</h1>
      <h2 className="mb-2 text-xl font-semibold">Menu</h2>

      {status === 'loading' && <p className="text-gray-500">Loading menu…</p>}

      {status === 'error' && (
        <p role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-red-700">
          Cannot reach the backend at {API_URL}. Is the API server running?
        </p>
      )}

      {status === 'ok' && menu.length === 0 && (
        <p className="text-gray-500">No items are available right now.</p>
      )}

      {status === 'ok' && menu.length > 0 && (
        <ul className="divide-y rounded border">
          {menu.map((item) => (
            <li key={item.id} className="flex justify-between p-3">
              <span>{item.name}</span>
              <span className="font-medium">฿{item.price_baht}</span>
            </li>
          ))}
        </ul>
      )}
    </main>
  )
}

export default App

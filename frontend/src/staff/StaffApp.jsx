import { useCallback, useEffect, useState } from 'react'
import StaffHistory from './StaffHistory.jsx'
import StaffHome from './StaffHome.jsx'
import StaffLogin from './StaffLogin.jsx'
import StaffMenu from './StaffMenu.jsx'
import { fetchMe, getToken, logout, UnauthorizedError } from './staffApi.js'

// Everything under /staff. Shows the login page or the staff home depending on whether
// there is a valid session. A saved token is checked with GET /staff/me on page load.
export default function StaffApp() {
  // checking: verifying a saved token | login: show login page | home: logged in
  const [view, setView] = useState(() => (getToken() ? 'checking' : 'login'))
  const [username, setUsername] = useState(null)
  const [loadError, setLoadError] = useState(false)

  useEffect(() => {
    if (view !== 'checking') return
    let cancelled = false
    fetchMe()
      .then((name) => {
        if (cancelled) return
        setUsername(name)
        setView('home')
      })
      .catch((err) => {
        if (cancelled) return
        if (err instanceof UnauthorizedError) {
          setView('login') // token was expired or unknown; staffFetch already cleared it
        } else {
          setLoadError(true) // backend unreachable: keep the token and let the user retry
        }
      })
    return () => {
      cancelled = true
    }
  }, [view])

  function handleLoggedIn(name) {
    setUsername(name)
    setView('home')
  }

  async function handleLogout() {
    await logout()
    setUsername(null)
    setView('login')
  }

  // Any 401 from a staff page lands here. Stable identity so pages can use it in effects.
  const handleUnauthorized = useCallback(() => {
    setUsername(null)
    setView('login')
  }, [])

  if (view === 'checking') {
    return (
      <main className="p-6 text-[#6E6257]">
        {loadError ? (
          <p role="alert">
            Cannot reach the server.{' '}
            <button className="underline" onClick={() => window.location.reload()}>
              Try again
            </button>
          </p>
        ) : (
          <p>Checking your session…</p>
        )}
      </main>
    )
  }

  if (view === 'home') {
    if (/^\/staff\/history\/?$/.test(window.location.pathname)) {
      return <StaffHistory username={username} onLogout={handleLogout} onUnauthorized={handleUnauthorized} />
    }
    if (/^\/staff\/menu\/?$/.test(window.location.pathname)) {
      return <StaffMenu username={username} onLogout={handleLogout} onUnauthorized={handleUnauthorized} />
    }
    return <StaffHome username={username} onLogout={handleLogout} onUnauthorized={handleUnauthorized} />
  }

  return <StaffLogin onLoggedIn={handleLoggedIn} />
}

import { useState } from 'react'
import { login, TooManyAttemptsError, UnauthorizedError } from './staffApi.js'

// Simple version of the mockup: works first, polish later.
export default function StaffLogin({ onLoggedIn }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState(null)

  async function handleSubmit(event) {
    event.preventDefault() // stop the browser reloading the page; Enter also lands here
    setPending(true)
    setError(null)
    try {
      const name = await login(username, password)
      onLoggedIn(name)
    } catch (err) {
      if (err instanceof UnauthorizedError) setError('Invalid username or password')
      else if (err instanceof TooManyAttemptsError) setError(err.message)
      else setError('Cannot reach the server. Is the API running?')
      setPending(false)
    }
  }

  const inputClass =
    'h-[50px] w-full rounded-[14px] border border-[#E7DED2] bg-[#F5EFE6] px-4 text-[#241A12]'

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#F5EFE6] p-4 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[#241A12]">
      <form
        onSubmit={handleSubmit}
        className="flex w-full max-w-[400px] flex-col gap-[14px] rounded-[24px] border border-[#E7DED2] bg-white p-8"
      >
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-[12px] bg-[#2B1D14] font-bold text-white">
            A
          </div>
          <span className="text-xs uppercase tracking-widest text-[#6E6257]">Get A · Shop</span>
        </div>

        <h1 className="text-[26px] font-extrabold">Welcome back</h1>
        <p className="text-[#6E6257]">Staff only. Accounts are set up in advance — there is no sign-up.</p>

        <label className="flex flex-col gap-1 font-semibold">
          Username
          <input
            className={inputClass}
            name="username"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
        </label>

        <label className="flex flex-col gap-1 font-semibold">
          Password
          <input
            className={inputClass}
            type="password"
            name="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>

        {error && (
          <p role="alert" className="rounded-[12px] bg-[#FBE9E7] p-3 text-[#A8322B]">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={pending}
          className="min-h-[52px] rounded-[14px] bg-[#2B1D14] font-bold text-white disabled:opacity-60"
        >
          {pending ? 'Logging in…' : 'Log in'}
        </button>

        <a href="/" className="text-[#6E6257] underline">
          ← Customer menu
        </a>
      </form>
    </main>
  )
}

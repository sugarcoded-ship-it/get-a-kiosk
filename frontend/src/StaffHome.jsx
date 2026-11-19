// Placeholder staff home. The real order queue page belongs to a teammate.
// onUnauthorized is passed in for that page: when one of its staffFetch calls throws
// UnauthorizedError, call onUnauthorized() to go back to the login page.
export default function StaffHome({ username, onLogout }) {
  return (
    <div className="min-h-screen bg-[#F5EFE6] font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[#241A12]">
      <header className="flex items-center justify-between gap-4 bg-[#2B1D14] px-4 py-3 text-white">
        <span className="font-bold">Get A · Shop</span>
        <div className="flex items-center gap-3">
          <span className="text-sm">Signed in as {username}</span>
          <button
            type="button"
            onClick={onLogout}
            className="rounded-[10px] border border-white/60 px-3 py-1.5 text-sm font-semibold"
          >
            Log out
          </button>
        </div>
      </header>
      <main className="p-6">
        <p className="text-[#6E6257]">The order queue will appear here.</p>
      </main>
    </div>
  )
}

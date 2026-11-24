// "Your orders" (/orders): every active order this browser placed, newest first. Opened from the
// menu's "View active orders (n)" button. Same removal rules and 30 s refresh as the status page.
import { useSavedOrders } from './savedOrders.js'
import { OrderRows } from './OrderRows.jsx'
import { Shell } from './OrderStatus.jsx'
import { BackToMenu } from '../shared/ui.jsx'

export default function OrdersPage() {
  const { orders, loaded } = useSavedOrders()
  return (
    <Shell>
      <BackToMenu />
      <h1 className="mt-5 text-[28px] font-extrabold">Your orders</h1>
      {!loaded ? (
        <p className="mt-4 text-[#6E6257]">Loading your orders…</p>
      ) : orders.length === 0 ? (
        <div className="mt-4 rounded-[20px] border border-[#E7DED2] bg-white p-4 text-center">
          <p className="font-bold">No active orders</p>
          <a href="/" className="mt-1 inline-flex min-h-11 items-center font-semibold underline">
            Back to menu
          </a>
        </div>
      ) : (
        <div className="mt-4">
          <OrderRows orders={orders} />
        </div>
      )}
    </Shell>
  )
}

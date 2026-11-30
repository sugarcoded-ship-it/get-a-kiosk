// Staff sold-out switch API (PLAN step 18). Uses staffFetch, so any 401 clears the token and
// throws UnauthorizedError.
import { staffFetch } from './staffApi.js'

// Every drink with its availability. Returns { drinks: [{ id, name, category, available, variants }] }.
export async function fetchStaffMenu() {
  return staffFetch('/staff/menu')
}

// Switch every size and temperature of one drink on (true) or off (false).
// Returns { id, name, available, paid_orders_affected }.
export async function setDrinkAvailable(drinkId, available) {
  return staffFetch(`/staff/menu/${encodeURIComponent(drinkId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ available }),
  })
}

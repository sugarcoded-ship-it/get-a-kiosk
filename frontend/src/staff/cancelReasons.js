// Why "Can't make" was pressed (PLAN step 22). `value` is what the server stores; `label` is the
// choice in the Can't make dialog; `short` is how the order history lists it.
export const CANCEL_REASONS = [
  { value: 'SOLD_OUT', label: 'A drink is sold out', short: 'Sold out' },
  { value: 'SHOP_CLOSING', label: 'The shop is closing', short: 'Shop closing' },
  { value: 'OTHER', label: 'Other reason', short: 'Other reason' },
]

// Orders cancelled before step 22 have no reason (null).
export function shortReason(value) {
  return CANCEL_REASONS.find((r) => r.value === value)?.short ?? null
}

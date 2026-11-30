import { useEffect, useRef } from 'react'
import { CANCEL_REASONS } from './cancelReasons.js'

// The "Can't make" confirmation (PLAN step 22): staff pick why, or go back without changing
// anything. A native <dialog> opened with showModal() keeps the keyboard inside it, and Escape
// closes it (counted as Back).
export default function CancelReasonDialog({ order, onChoose, onBack }) {
  const ref = useRef(null)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  return (
    <dialog
      ref={ref}
      aria-labelledby="cancel-reason-title"
      onCancel={(e) => {
        e.preventDefault()
        onBack()
      }}
      className="m-auto w-[min(92vw,420px)] rounded-[20px] p-0 text-[#241A12] backdrop:bg-black/40"
    >
      <div className="flex flex-col gap-4 p-5">
        <div>
          <h2 id="cancel-reason-title" className="text-[20px] font-extrabold">
            Can't make order #{order.queue_number} for {order.customer_name}?
          </h2>
          <p className="mt-1 text-sm text-[#6E6257]">
            Pick the reason. The customer sees it, and the order waits for a refund in Order
            history. This cannot be undone.
          </p>
        </div>
        <div className="flex flex-col gap-2">
          {CANCEL_REASONS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              onClick={() => onChoose(value)}
              className="min-h-11 rounded-[12px] border border-[#E7DED2] bg-white px-4 text-left text-sm font-bold text-[#8A2A24]"
            >
              {label}
            </button>
          ))}
        </div>
        <button
          type="button"
          autoFocus
          onClick={onBack}
          className="min-h-11 rounded-[12px] bg-[#2B1D14] px-4 text-sm font-bold text-white"
        >
          Back (keep the order)
        </button>
      </div>
    </dialog>
  )
}

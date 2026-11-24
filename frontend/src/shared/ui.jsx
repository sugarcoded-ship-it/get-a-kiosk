// Small shared pieces for the customer pages (colours match the staff pages and the mockup).
export const FONT = "font-['Plus_Jakarta_Sans',system-ui,sans-serif]"
export const PAGE = `min-h-screen bg-[#F0EDE4] ${FONT} text-[#241A12]`

const CUP_COLORS = {
  'Coffee & Cocoa': '#5A3A28',
  'Milk Tea': '#D9A15B',
  'Milk Green Tea': '#9DB873',
  'Classic Tea': '#C98A4B',
  'Italian Soda': '#E58A8A',
}

export function Cup({ category, size = 56 }) {
  const fill = CUP_COLORS[category] ?? '#B89B7A'
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <line x1="38" y1="6" x2="33" y2="18" stroke="#241A12" strokeWidth="3" strokeLinecap="round" />
      <rect x="14" y="16" width="36" height="6" rx="3" fill="#241A12" />
      <path d="M17 22h30l-3 34a3 3 0 0 1-3 3H23a3 3 0 0 1-3-3z" fill="#fff" stroke="#241A12" strokeWidth="3" />
      <path d="M19 32h26l-2 24a2 2 0 0 1-2 2H23a2 2 0 0 1-2-2z" fill={fill} />
      <rect x="25" y="38" width="5" height="5" rx="1" fill="#fff" opacity=".5" />
      <rect x="33" y="44" width="5" height="5" rx="1" fill="#fff" opacity=".5" />
    </svg>
  )
}

export function Logo() {
  return (
    <div className="flex items-center gap-3">
      <div className="flex h-11 w-11 items-center justify-center rounded-[12px] bg-[#2B1D14] text-xl font-bold text-white">
        A
      </div>
      <span className="text-xl font-bold">Get A</span>
    </div>
  )
}

// A real link back to the menu (keyboard and screen-reader friendly, 44 px touch target).
// It only navigates: the saved orders are not touched.
export function BackToMenu() {
  return (
    <a
      href="/"
      className="inline-flex min-h-11 items-center gap-2 self-start rounded-full bg-white px-4 font-semibold shadow-sm"
    >
      <span aria-hidden="true">←</span> Back to menu
    </a>
  )
}

export function BackButton({ onClick, label = 'Back' }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      className="flex h-11 w-11 items-center justify-center rounded-full bg-white text-xl shadow-sm"
    >
      ←
    </button>
  )
}

// − 1 + pill. onChange gets the new quantity (the caller decides what 0 means).
export function Stepper({ value, onChange, min = 1, max = 10, label }) {
  return (
    <div className="flex items-center gap-1 rounded-full bg-[#2B1D14] px-1 py-1 text-white">
      <button
        type="button"
        aria-label={`Decrease ${label}`}
        disabled={value <= min}
        onClick={() => onChange(value - 1)}
        className="h-9 w-9 rounded-full text-lg disabled:opacity-40"
      >
        −
      </button>
      <span className="w-6 text-center font-bold" aria-label={`${label} quantity`}>
        {value}
      </span>
      <button
        type="button"
        aria-label={`Increase ${label}`}
        disabled={value >= max}
        onClick={() => onChange(value + 1)}
        className="h-9 w-9 rounded-full text-lg disabled:opacity-40"
      >
        +
      </button>
    </div>
  )
}

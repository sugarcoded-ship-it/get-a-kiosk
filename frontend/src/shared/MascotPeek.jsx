import { useId } from "react";
import "./mascot.css";

// Peek-a-boo Get A mascot for the menu page header.
// Hides behind a little "GET A" counter, peeks up and looks around, pops up,
// waves and says hello, then ducks down again (6-second loop).
// Decoration only: hidden from screen readers. With "reduce motion" on it
// just stands up, waving, with the bubble showing.
export default function MascotPeek({ width = 140, greeting = "Hello!" }) {
  const id = useId().replace(/:/g, "");
  const height = Math.round((width * 220) / 260);
  return (
    <div className="gp-wrap" aria-hidden="true" style={{ width: width + 50, height: height + 6 }}>
      <div className="gp-svg" style={{ width, height }}>
      <svg viewBox="0 0 260 220" width="100%" height="100%" aria-hidden="true" style={{ display: "block", overflow: "hidden" }}>
      <defs>
      <radialGradient id={`f${id}`} cx="40%" cy="35%" r="70%"><stop offset="0" stopColor="#D4F77A" /><stop offset="0.55" stopColor="#8FD43E" /><stop offset="1" stopColor="#4FA82A" /></radialGradient>
      <linearGradient id={`l${id}`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#5CC24A" /><stop offset="1" stopColor="#1F7F2E" /></linearGradient>
      <clipPath id={`c${id}`}><circle cx="110" cy="130" r="76" /></clipPath>
      <clipPath id={`k${id}`}><rect x="0" y="0" width="260" height="190" /></clipPath>
      </defs>
      <g clipPath={`url(#k${id})`}>
      <g className="gp-rise">
      <g transform="translate(42 6) scale(0.8)">
      <g className="gp-arm">
      <path d="M48 142 Q22 130 18 98" fill="none" stroke="#1F3A12" strokeWidth="22" strokeLinecap="round" />
      <path d="M48 142 Q22 130 18 98" fill="none" stroke="#8FD43E" strokeWidth="14" strokeLinecap="round" />
      <circle cx="18" cy="94" r="13" fill="#A6E04F" stroke="#1F3A12" strokeWidth="4" />
      </g>
      <g className="ga-ribbon">
      <path d="M184 88 l26 -12 l-5 13 l9 9 l-27 1 z" fill="#B3262E" stroke="#1F3A12" strokeWidth="3" strokeLinejoin="round" />
      <path d="M184 94 l20 14 l-12 3 l-1 12 l-14 -22 z" fill="#8E1C23" stroke="#1F3A12" strokeWidth="3" strokeLinejoin="round" />
      </g>
      <circle cx="110" cy="130" r="78" fill={`url(#f${id})`} stroke="#1F3A12" strokeWidth="5" />
      <ellipse cx="80" cy="104" rx="20" ry="11" fill="#FFFFFF" opacity="0.45" transform="rotate(-30 80 104)" />
      <g clipPath={`url(#c${id})`}><rect x="20" y="84" width="180" height="15" fill="#FFFFFF" /><path d="M20 84h180M20 99h180" stroke="#1F3A12" strokeWidth="2.5" /></g>
      <rect x="179" y="85" width="11" height="15" rx="3" fill="#B3262E" stroke="#1F3A12" strokeWidth="3" />
      <g className="ga-leaf">
      <path d="M152 74 C122 20 62 8 30 34 C58 72 112 90 152 74 Z" fill={`url(#l${id})`} stroke="#1F3A12" strokeWidth="4" strokeLinejoin="round" />
      <path d="M148 72 C112 52 72 40 38 36" fill="none" stroke="#C9F2A8" strokeWidth="3" strokeLinecap="round" />
      <path d="M112 56 l-8 -16 M90 48 l-10 -12 M124 62 l4 -14 M100 54 l4 12 M76 44 l2 12" stroke="#C9F2A8" strokeWidth="2" strokeLinecap="round" opacity="0.8" />
      <path d="M152 74 q14 -2 20 -16" fill="none" stroke="#1F3A12" strokeWidth="4" strokeLinecap="round" />
      </g>
      <g className="gp-look"><g className="ga-blink"><ellipse cx="86" cy="130" rx="7.5" ry="10.5" fill="#1F3A12" /><ellipse cx="134" cy="130" rx="7.5" ry="10.5" fill="#1F3A12" /><circle cx="84" cy="126" r="2.8" fill="#FFFFFF" /><circle cx="132" cy="126" r="2.8" fill="#FFFFFF" /></g></g>
      <ellipse cx="66" cy="152" rx="12" ry="7.5" fill="#F2788A" /><ellipse cx="154" cy="152" rx="12" ry="7.5" fill="#F2788A" />
      <path d="M86 155 q24 34 48 0 z" fill="#7A1F1F" stroke="#1F3A12" strokeWidth="4" strokeLinejoin="round" /><path d="M98 166 q12 -6 24 0 q-12 10 -24 0 z" fill="#F2788A" />
      </g>
      </g>
      </g>
      <rect x="30" y="166" width="200" height="44" rx="16" fill="#2B1D14" />
      <rect x="30" y="166" width="200" height="8" rx="4" fill="#4A3729" />
      <text x="130" y="200" textAnchor="middle" fontFamily="inherit" fontSize="24" fontWeight="800" letterSpacing="3" fill="#A6E04F">GET A</text>
      </svg>
      </div>
      <span className="gp-bubble">{greeting}</span>
    </div>
  );
}
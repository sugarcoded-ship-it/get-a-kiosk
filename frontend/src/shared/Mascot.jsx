import { useId } from "react";
import "./mascot.css";

// Get A mascot, drawn from the kiosk sign.
// pose: "welcome" | "hello" | "making" | "ready" | "cheer" | "collected" | "dizzy" | "soldout" | "sorry"
//   "welcome" waves an arm: made for the menu page header.
//   "cheer": both arms up; when animated it jumps 3 times, then stops (READY).
//   "collected": sips a drink (COLLECTED). "dizzy": swirly eyes (payment failed).
// animated: bob, blink, leaf sway, ribbon flutter, rising steam.
//   Turns itself off when the phone asks for reduced motion.
export default function Mascot({ pose = "hello", animated = false, size = 120, label }) {
  const id = useId().replace(/:/g, "");
  const D = "#1F3A12";
  const a = (name) => (animated ? name : undefined);

  const eyes = {
    welcome: "open",
    hello: "open",
    making: animated ? "open" : "wink",
    ready: "happy",
    cheer: "happy",
    collected: "happy",
    dizzy: "swirl",
    soldout: "sad",
    sorry: "sorry",
  }[pose];
  const mouth = { welcome: "open", hello: "smile", making: "smile", ready: "open", cheer: "open", collected: "smile", dizzy: "o", soldout: "wavy", sorry: "frown" }[pose];
  const names = {
    welcome: "waves hello",
    hello: "says hello",
    making: "is making your drink",
    ready: "says your drink is ready",
    cheer: "cheers: your drink is ready",
    collected: "enjoys a drink",
    dizzy: "is dizzy: payment did not go through",
    soldout: "is sad: sold out",
    sorry: "is sorry",
  };

  return (
    <svg
      width={size}
      height={Math.round((size * 230) / 220)}
      viewBox="0 0 220 230"
      role="img"
      aria-label={label ?? `Get A mascot ${names[pose]}`}
      style={{ overflow: "visible", flexShrink: 0 }}
    >
      <defs>
        <radialGradient id={`f${id}`} cx="40%" cy="35%" r="70%">
          <stop offset="0" stopColor="#D4F77A" />
          <stop offset="0.55" stopColor="#8FD43E" />
          <stop offset="1" stopColor="#4FA82A" />
        </radialGradient>
        <linearGradient id={`l${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#5CC24A" />
          <stop offset="1" stopColor="#1F7F2E" />
        </linearGradient>
        <clipPath id={`c${id}`}>
          <circle cx="110" cy="130" r="76" />
        </clipPath>
      </defs>

      <ellipse className={a("ga-shadow")} cx="110" cy="218" rx="58" ry="7" fill="#2B1D14" opacity="0.12" />

      <g className={a(pose === "cheer" ? "ga-jump" : "ga-bob")}>
        {/* ribbon */}
        <g className={a("ga-ribbon")}>
          <path d="M184 88 l26 -12 l-5 13 l9 9 l-27 1 z" fill="#B3262E" stroke={D} strokeWidth="3" strokeLinejoin="round" />
          <path d="M184 94 l20 14 l-12 3 l-1 12 l-14 -22 z" fill="#8E1C23" stroke={D} strokeWidth="3" strokeLinejoin="round" />
        </g>

        {/* waving arm (welcome) */}
        {pose === "welcome" && (
          <g className={a("ga-wave")}>
            <path d="M48 142 Q22 130 18 98" fill="none" stroke={D} strokeWidth="22" strokeLinecap="round" />
            <path d="M48 142 Q22 130 18 98" fill="none" stroke="#8FD43E" strokeWidth="14" strokeLinecap="round" />
            <circle cx="18" cy="94" r="13" fill="#A6E04F" stroke={D} strokeWidth="4" />
            <path d="M10 88 q8 -6 16 0" fill="none" stroke="#FFFFFF" strokeWidth="3" strokeLinecap="round" opacity="0.6" />
          </g>
        )}

        {/* both arms up (cheer) */}
        {pose === "cheer" && (
          <g className={a("ga-cheer")}>
            {["M50 136 Q26 110 22 78", "M170 136 Q196 110 200 78"].map((d) => (
              <g key={d}>
                <path d={d} fill="none" stroke={D} strokeWidth="22" strokeLinecap="round" />
                <path d={d} fill="none" stroke="#8FD43E" strokeWidth="14" strokeLinecap="round" />
              </g>
            ))}
            <circle cx="22" cy="74" r="13" fill="#A6E04F" stroke={D} strokeWidth="4" />
            <circle cx="200" cy="74" r="13" fill="#A6E04F" stroke={D} strokeWidth="4" />
          </g>
        )}

        {/* face */}
        <circle cx="110" cy="130" r="78" fill={`url(#f${id})`} stroke={D} strokeWidth="5" />
        <ellipse cx="80" cy="104" rx="20" ry="11" fill="#FFFFFF" opacity="0.45" transform="rotate(-30 80 104)" />

        {/* headband */}
        <g clipPath={`url(#c${id})`}>
          <rect x="20" y="84" width="180" height="15" fill="#FFFFFF" />
          <path d="M20 84h180M20 99h180" stroke={D} strokeWidth="2.5" />
        </g>
        <rect x="179" y="85" width="11" height="15" rx="3" fill="#B3262E" stroke={D} strokeWidth="3" />

        {/* leaf */}
        <g className={a("ga-leaf")}>
          <path d="M152 74 C122 20 62 8 30 34 C58 72 112 90 152 74 Z" fill={`url(#l${id})`} stroke={D} strokeWidth="4" strokeLinejoin="round" />
          <path d="M148 72 C112 52 72 40 38 36" fill="none" stroke="#C9F2A8" strokeWidth="3" strokeLinecap="round" />
          <path d="M112 56 l-8 -16 M90 48 l-10 -12 M124 62 l4 -14 M100 54 l4 12 M76 44 l2 12" stroke="#C9F2A8" strokeWidth="2" strokeLinecap="round" opacity="0.8" />
          <ellipse cx="66" cy="34" rx="12" ry="6" fill="#FFFFFF" opacity="0.5" transform="rotate(-15 66 34)" />
          <path d="M152 74 q14 -2 20 -16" fill="none" stroke={D} strokeWidth="4" strokeLinecap="round" />
        </g>

        {/* eyes */}
        {eyes === "open" && (
          <g className={a("ga-blink")}>
            <ellipse cx="86" cy="130" rx="7.5" ry="10.5" fill={D} />
            <ellipse cx="134" cy="130" rx="7.5" ry="10.5" fill={D} />
            <circle cx="84" cy="126" r="2.8" fill="#FFFFFF" />
            <circle cx="132" cy="126" r="2.8" fill="#FFFFFF" />
          </g>
        )}
        {eyes === "wink" && (
          <>
            <ellipse cx="86" cy="130" rx="7.5" ry="10.5" fill={D} />
            <circle cx="84" cy="126" r="2.8" fill="#FFFFFF" />
            <path d="M125 131 q9 6 18 0" fill="none" stroke={D} strokeWidth="5" strokeLinecap="round" />
          </>
        )}
        {eyes === "happy" && (
          <path d="M77 133 q9 -12 18 0 M125 133 q9 -12 18 0" fill="none" stroke={D} strokeWidth="5" strokeLinecap="round" />
        )}
        {eyes === "sad" && (
          <g className={a("ga-blink")}>
            <ellipse cx="86" cy="134" rx="7" ry="9" fill={D} />
            <ellipse cx="134" cy="134" rx="7" ry="9" fill={D} />
            <circle cx="84" cy="131" r="2.6" fill="#FFFFFF" />
            <circle cx="132" cy="131" r="2.6" fill="#FFFFFF" />
            <path d="M74 116 l20 -6 M146 116 l-20 -6" stroke={D} strokeWidth="4" strokeLinecap="round" />
          </g>
        )}
        {eyes === "sorry" && (
          <path d="M77 128 q9 8 18 0 M125 128 q9 8 18 0 M76 114 l18 4 M144 114 l-18 4" fill="none" stroke={D} strokeWidth="5" strokeLinecap="round" />
        )}

        {eyes === "swirl" &&
          [86, 134].map((x) => (
            <path
              key={x}
              className={a("ga-spin")}
              style={{ transformOrigin: `${x}px 130px` }}
              d={`M${x} 130 a3 3 0 1 1 3 3 a6 6 0 1 1 -6 -6 a9 9 0 1 1 9 9`}
              fill="none"
              stroke={D}
              strokeWidth="3.5"
              strokeLinecap="round"
            />
          ))}

        {/* cheeks */}
        <ellipse cx="66" cy="152" rx="12" ry="7.5" fill="#F2788A" />
        <ellipse cx="154" cy="152" rx="12" ry="7.5" fill="#F2788A" />
        <circle cx="62" cy="150" r="2.4" fill="#FFFFFF" />
        <circle cx="150" cy="150" r="2.4" fill="#FFFFFF" />

        {/* mouth */}
        {mouth === "smile" && <path d="M88 158 q22 18 44 0" fill="none" stroke={D} strokeWidth="5" strokeLinecap="round" />}
        {mouth === "open" && (
          <>
            <path d="M86 155 q24 34 48 0 z" fill="#7A1F1F" stroke={D} strokeWidth="4" strokeLinejoin="round" />
            <path d="M98 166 q12 -6 24 0 q-12 10 -24 0 z" fill="#F2788A" />
          </>
        )}
        {mouth === "frown" && <path d="M94 170 q16 -12 32 0" fill="none" stroke={D} strokeWidth="5" strokeLinecap="round" />}
        {mouth === "wavy" && (
          <path d="M92 164 q6 -6 12 0 q6 6 12 0 q6 -6 12 0" fill="none" stroke={D} strokeWidth="4.5" strokeLinecap="round" />
        )}

        {mouth === "o" && <ellipse cx="110" cy="164" rx="7" ry="8" fill="#7A1F1F" stroke={D} strokeWidth="3.5" />}

        {/* extras */}
        {pose === "making" && (
          <g transform="translate(150 150)">
            <path className={a("ga-steam")} d="M14 -6 q-6 -10 0 -18 q6 -8 0 -18" fill="none" stroke="#B5A898" strokeWidth="3.5" strokeLinecap="round" />
            <path className={a("ga-steam ga-steam2")} d="M30 -6 q-6 -10 0 -18 q6 -8 0 -18" fill="none" stroke="#B5A898" strokeWidth="3.5" strokeLinecap="round" />
            <path d="M4 2h38l-4 46a4 4 0 0 1 -4 4H12a4 4 0 0 1 -4 -4z" fill="#FFFFFF" stroke={D} strokeWidth="3.5" strokeLinejoin="round" />
            <path d="M7 18h32l-2.6 28a3 3 0 0 1 -3 2.6H12.6a3 3 0 0 1 -3 -2.6z" fill="#C79A6E" />
            <rect x="0" y="-2" width="46" height="8" rx="4" fill="#2B1D14" />
          </g>
        )}
        {pose === "ready" &&
          [
            [26, 96, 1],
            [196, 150, 0.8],
            [36, 182, 0.7],
            [186, 40, 0.7],
          ].map(([x, y, s]) => (
            <path
              key={`${x}-${y}`}
              transform={`translate(${x} ${y}) scale(${s})`}
              d="M0 -14 C2 -4 4 -2 14 0 C4 2 2 4 0 14 C-2 4 -4 2 -14 0 C-4 -2 -2 -4 0 -14 Z"
              fill="#FFC93C"
              stroke={D}
              strokeWidth="2.5"
              strokeLinejoin="round"
            />
          ))}
        {pose === "collected" && (
          <g transform="translate(148 148)">
            <path d="M4 2h38l-4 46a4 4 0 0 1 -4 4H12a4 4 0 0 1 -4 -4z" fill="#FFFFFF" stroke={D} strokeWidth="3.5" strokeLinejoin="round" />
            <path d="M7 18h32l-2.6 28a3 3 0 0 1 -3 2.6H12.6a3 3 0 0 1 -3 -2.6z" fill="#E08A3C" />
            <rect x="0" y="-2" width="46" height="8" rx="4" fill="#2B1D14" />
            <path d="M28 -2 l8 -18" stroke={D} strokeWidth="3.5" strokeLinecap="round" />
          </g>
        )}
        {pose === "dizzy" &&
          [
            [40, 60, 1],
            [186, 56, 0.8],
          ].map(([x, y, s]) => (
            <g key={x} transform={`translate(${x} ${y}) scale(${s})`}>
              <path
                className={a("ga-twinkle")}
                d="M0 -9 C1 -3 3 -1 9 0 C3 1 1 3 0 9 C-1 3 -3 1 -9 0 C-3 -1 -1 -3 0 -9 Z"
                fill="#FFC93C"
              />
            </g>
          ))}
        {pose === "soldout" && (
          <path d="M168 104 q10 14 0 20 q-10 -6 0 -20 z" fill="#8FD0F2" stroke={D} strokeWidth="2.5" strokeLinejoin="round" />
        )}
        {pose === "sorry" && (
          <path d="M30 150 q-8 -18 6 -26 q10 10 4 24 z M186 150 q8 -18 -6 -26 q-10 10 -4 24 z" fill="#8FD43E" stroke={D} strokeWidth="3.5" strokeLinejoin="round" />
        )}
      </g>
    </svg>
  );
}
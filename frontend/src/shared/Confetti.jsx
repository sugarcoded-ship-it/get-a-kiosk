import "./mascot.css";

// One confetti burst (about 2.5 s) over its children, then nothing.
// It plays when it first appears. To play it again, give it a new `key`.
// Decoration only: hidden from screen readers, and not shown at all when
// the phone asks for reduced motion.
const COLORS = ["#FFC93C", "#F2788A", "#8FD43E", "#4FA3E0"];
const PIECES = Array.from({ length: 26 }, (_, i) => ({
  left: `${(i * 37) % 100}%`,
  delay: `${((i * 53) % 40) / 100}s`,
  x: `${((i * 29) % 60) - 30}px`,
  r: `${((i * 71) % 540) - 270}deg`,
  color: COLORS[i % COLORS.length],
  tall: i % 3 === 0,
}));

export default function Confetti({ children }) {
  return (
    <div className="gc-wrap">
      {children}
      <div className="gc-layer" aria-hidden="true">
        {PIECES.map((p, i) => (
          <span
            key={i}
            className="gc-piece"
            style={{
              left: p.left,
              background: p.color,
              animationDelay: p.delay,
              width: p.tall ? 6 : 9,
              height: p.tall ? 10 : 6,
              "--gc-x": p.x,
              "--gc-r": p.r,
            }}
          />
        ))}
      </div>
    </div>
  );
}
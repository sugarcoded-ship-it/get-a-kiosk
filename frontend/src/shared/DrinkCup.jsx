// Drink cup icon with its own colour and topping, one per drink on the GET A menu.
// Decoration only (aria-hidden): the drink name is always shown next to it.
// Pass the drink's id from the menu data. A drink not in the table (for example
// one added later) falls back to a style guessed from its name.

const INK = "#2B1D14";

// id: [liquid colour, circle background, topping, soda bubbles]
const CUPS = {
  "milk-tea": ["#D9A877", "#F6EADB", "none", false],
  "cappuccino-milk-tea": ["#C9A07A", "#F4EADF", "bean", false],
  "mocha-milk-tea": ["#9C6B4E", "#F1E4DA", "bean", false],
  "cocoa-milk-tea": ["#8A5A43", "#EFE2DA", "none", false],
  "caramel-milk-tea": ["#D19A5A", "#F6E8D9", "caramel", false],
  "taro-milk-tea": ["#B79AD1", "#EFE8F7", "none", false],
  "milk-green-tea": ["#A9C98A", "#EDF4E3", "leaf", false],
  "cappuccino-milk-green-tea": ["#B7C98E", "#EEF2E0", "bean", false],
  "mocha-milk-green-tea": ["#9DAA6E", "#ECEFDD", "bean", false],
  "caramel-milk-green-tea": ["#B9C46E", "#F1F2DB", "caramel", false],
  "taro-milk-green-tea": ["#A9B7B0", "#ECEFEC", "leaf", false],
  "black-tea": ["#A0522D", "#F4E3D7", "none", false],
  "green-tea": ["#8DB360", "#E9F1DE", "leaf", false],
  "lemon-tea": ["#E8A23A", "#FBEBD6", "lemon", false],
  "honey-lemon-tea": ["#F2B43C", "#FCF0D6", "honey", false],
  "blue-lemon-tea": ["#4FA3E0", "#E3F0FA", "lemon", false],
  "strawberry-tea": ["#E65A6E", "#FBE3E6", "berry", false],
  "punch-tea": ["#E8506A", "#FBE2E6", "cherry", false],
  "yoghurt-tea": ["#F2C4CE", "#FBEEF1", "none", false],
  "green-apple-tea": ["#B5D05A", "#F1F6DC", "apple", false],
  "kiwi-tea": ["#9BC53D", "#EEF5DC", "kiwi", false],
  "lychee-tea": ["#F3C9CF", "#FBEFF1", "lychee", false],
  "plum-tea": ["#B04A6A", "#F6E1E8", "plum", false],
  "americano": ["#3B2417", "#EFE4D8", "bean", false],
  "espresso": ["#2E1B10", "#EDE2D6", "bean", false],
  "cappuccino": ["#C9A07A", "#F4EADF", "bean", false],
  "latte": ["#D6B08A", "#F6EDE3", "bean", false],
  "caramel-latte": ["#C98A4B", "#F6E8D9", "caramel", false],
  "mocha": ["#7A4A32", "#F0E3DA", "bean", false],
  "matcha": ["#5E9A3A", "#E6F0DD", "leaf", false],
  "matcha-latte": ["#9CC46C", "#EAF3E0", "leaf", false],
  "thai-tea": ["#E08A3C", "#FBE8D6", "none", false],
  "cocoa": ["#6B4330", "#EFE2DA", "none", false],
  "ovaltine": ["#8A5A3B", "#F1E5DA", "none", false],
  "twinings-tea": ["#C8813A", "#F6E9DA", "none", false],
  "lemon-soda": ["#F5D25A", "#FCF4D6", "lemon", true],
  "honey-lemon-soda": ["#F2B43C", "#FCF0D6", "honey", true],
  "blue-lemon-soda": ["#4FA3E0", "#E3F0FA", "lemon", true],
  "strawberry-soda": ["#E65A6E", "#FBE3E6", "berry", true],
  "punch-soda": ["#E8506A", "#FBE2E6", "cherry", true],
  "yoghurt-soda": ["#F2C4CE", "#FBEEF1", "none", true],
  "green-apple-soda": ["#B5D05A", "#F1F6DC", "apple", true],
  "kiwi-soda": ["#9BC53D", "#EEF5DC", "kiwi", true],
  "lychee-soda": ["#F3C9CF", "#FBEFF1", "lychee", true],
  "plum-soda": ["#B04A6A", "#F6E1E8", "plum", true],
};

// Fallback for ids not in CUPS: first keyword found in the name wins.
const GUESS = [
  [["blue"], "blue-lemon-tea"],
  [["kiwi"], "kiwi-tea"],
  [["honey"], "honey-lemon-tea"],
  [["matcha"], "matcha"],
  [["green apple", "apple"], "green-apple-tea"],
  [["green tea"], "green-tea"],
  [["strawberry"], "strawberry-tea"],
  [["punch"], "punch-tea"],
  [["lychee"], "lychee-tea"],
  [["plum"], "plum-tea"],
  [["yoghurt", "yogurt"], "yoghurt-tea"],
  [["lemon"], "lemon-tea"],
  [["taro"], "taro-milk-tea"],
  [["caramel"], "caramel-latte"],
  [["mocha"], "mocha"],
  [["cocoa", "chocolate"], "cocoa"],
  [["thai"], "thai-tea"],
  [["americano", "espresso"], "americano"],
  [["latte", "cappuccino", "coffee"], "latte"],
  [["milk tea"], "milk-tea"],
];

export function cupStyle(id, name = "") {
  let row = CUPS[id];
  if (!row) {
    const n = name.toLowerCase();
    const hit = GUESS.find(([keys]) => keys.some((k) => n.includes(k)));
    row = hit ? CUPS[hit[1]] : ["#C8813A", "#F1ECE4", "none", false];
    if (n.includes("soda")) row = [row[0], row[1], row[2], true];
  }
  const [liquid, bg, topping, soda] = row;
  return { liquid, bg, topping, soda };
}

const TOPPINGS = {
  lemon: (
    <>
      <circle cx="44" cy="22" r="9" fill="#FFE27A" stroke={INK} strokeWidth="1.6" /><path d="M44 13v18M35 22h18M38 16l12 12M50 16l-12 12" stroke="#F2B43C" strokeWidth="1.2" />
    </>
  ),
  kiwi: (
    <>
      <circle cx="44" cy="22" r="9" fill="#9BC53D" stroke={INK} strokeWidth="1.6" /><circle cx="44" cy="22" r="3.5" fill="#F4F1C9" /><circle cx="40" cy="19" r="0.9" fill={INK} /><circle cx="48" cy="19" r="0.9" fill={INK} /><circle cx="40" cy="25" r="0.9" fill={INK} /><circle cx="48" cy="25" r="0.9" fill={INK} />
    </>
  ),
  leaf: (
    <>
      <path d="M38 26 C40 14 50 10 56 12 C54 20 46 26 38 26 Z" fill="#5CC24A" stroke={INK} strokeWidth="1.6" />
    </>
  ),
  honey: (
    <>
      <path d="M44 12 l7 4 v8 l-7 4 l-7 -4 v-8 z" fill="#F2B43C" stroke={INK} strokeWidth="1.6" />
    </>
  ),
  berry: (
    <>
      <path d="M44 31 C36 25 36 15 44 15 C52 15 52 25 44 31 Z" fill="#E65A6E" stroke={INK} strokeWidth="1.6" /><path d="M40 14 l4 3 l4 -3" fill="#5CC24A" stroke={INK} strokeWidth="1.4" strokeLinejoin="round" />
    </>
  ),
  cherry: (
    <>
      <path d="M44 20 q2 -8 8 -10" fill="none" stroke={INK} strokeWidth="1.6" strokeLinecap="round" /><circle cx="43" cy="24" r="6" fill="#D62F45" stroke={INK} strokeWidth="1.6" /><circle cx="41" cy="22" r="1.5" fill="#FFFFFF" opacity="0.7" />
    </>
  ),
  lychee: (
    <>
      <circle cx="44" cy="22" r="8" fill="#F7E7E9" stroke={INK} strokeWidth="1.6" /><circle cx="41" cy="20" r="0.9" fill="#E3A5AF" /><circle cx="46" cy="18" r="0.9" fill="#E3A5AF" /><circle cx="47" cy="24" r="0.9" fill="#E3A5AF" /><circle cx="42" cy="25" r="0.9" fill="#E3A5AF" />
    </>
  ),
  plum: (
    <>
      <circle cx="44" cy="23" r="7.5" fill="#8E2F55" stroke={INK} strokeWidth="1.6" /><path d="M44 15 q4 -5 9 -4 q-2 5 -9 4" fill="#5CC24A" stroke={INK} strokeWidth="1.3" />
    </>
  ),
  apple: (
    <>
      <path d="M44 16 c-6 -3 -10 2 -9 7 c1 6 5 9 9 7 c4 2 8 -1 9 -7 c1 -5 -3 -10 -9 -7 z" fill="#A6D04F" stroke={INK} strokeWidth="1.6" /><path d="M44 16 q1 -4 4 -6" fill="none" stroke={INK} strokeWidth="1.6" strokeLinecap="round" />
    </>
  ),
  bean: (
    <>
      <ellipse cx="46" cy="20" rx="6" ry="8" fill="#5A3A26" stroke={INK} strokeWidth="1.6" transform="rotate(30 46 20)" /><path d="M43 14 q4 6 6 12" fill="none" stroke="#A9795A" strokeWidth="1.4" strokeLinecap="round" />
    </>
  ),
  caramel: (
    <>
      <path d="M36 24 q4 -10 8 -4 q4 6 8 -4" fill="none" stroke="#B5702E" strokeWidth="4" strokeLinecap="round" /><path d="M36 24 q4 -10 8 -4 q4 6 8 -4" fill="none" stroke="#E7A85C" strokeWidth="2" strokeLinecap="round" />
    </>
  ),
};

export default function DrinkCup({ id, name, size = 56 }) {
  const { liquid, bg, topping, soda } = cupStyle(id, name);
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" style={{ flexShrink: 0 }}>
      <circle cx="32" cy="32" r="32" fill={bg} />
      <path d="M30 17l4 -9" stroke={INK} strokeWidth="2.2" strokeLinecap="round" />
      <path d="M19 23h22l-2.6 26.5a3 3 0 0 1-3 2.7H24.6a3 3 0 0 1-3-2.7z" fill="#FFFFFF" stroke={INK} strokeWidth="1.6" />
      <path d="M20.1 30.5h19.8l-1.9 18.7a2 2 0 0 1-2 1.8H24a2 2 0 0 1-2-1.8z" fill={liquid} />
      {soda ? (
        <>
          <circle cx="26" cy="44" r="1.8" fill="#FFFFFF" opacity="0.8" />
          <circle cx="31" cy="38" r="1.4" fill="#FFFFFF" opacity="0.8" />
          <circle cx="34" cy="46" r="1.2" fill="#FFFFFF" opacity="0.8" />
          <circle cx="28" cy="34" r="1" fill="#FFFFFF" opacity="0.8" />
        </>
      ) : (
        <>
          <rect x="24" y="35" width="5" height="5" rx="1.4" fill="#FFFFFF" opacity="0.6" />
          <rect x="30" y="40" width="4" height="4" rx="1.2" fill="#FFFFFF" opacity="0.5" />
        </>
      )}
      <rect x="16.5" y="18.5" width="27" height="5" rx="2.5" fill={INK} />
      {TOPPINGS[topping] ?? null}
    </svg>
  );
}
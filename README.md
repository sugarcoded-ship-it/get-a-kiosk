# Get A: drink self-order kiosk

## Team and purpose
- Members:

  | Name                        | Student ID | GitHub |
  |-----------------------------|------------|---|
  | Natthakul Yikusung          | 6680972    | `sugarcoded-ship-it` |
  | Waranyu Chunhachatcharachai | 6681376    | `Earthwaranyu` |
  | Chaiyanun Sakulsaowapakkul  | 6681299    | `chaiyanunSaku` |
  | Pakawun   Jindawut          | 6681453    | `Pakawun` |

- Intended users and problem:
  - **Customers** of Get A, a drink shop. They order and pay on their own phone, without creating an account, and get a queue number to collect their drink.
  - **Shop staff** log in to see paid orders in queue order and prepare them.
  - **Problem:** at busy times, one staff member has to take orders, handle payment and make drinks at the same time. Customers wait in line just to order, and spoken orders (option, size, sweetness) can be misheard. The kiosk lets customers enter their own order and pay, so staff can focus on making drinks from a clear list.
## Core workflow and scope
- Feature 1: a customer (no login) picks drinks from the menu (temperature, size, sweetness, quantity), enters a pickup name, pays through a simulated payment and gets a queue number.
- Feature 2: logged-in shop staff see paid orders in a queue and move each one Start → Done → Collected (or "Can't make"); the customer's status page follows each change.
- Supporting: staff login (8-hour sessions, login attempt limit) protects every shop action.
- Supporting: staff order history (`/staff/history`, `GET /staff/orders`): every order of one Bangkok day in any status, newest first, with a date and status filter; read-only except "Mark refunded" on a cancelled order whose refund is pending.
- Supporting: a customer can see all their active orders from the same browser: "View active orders (n)" on the menu opens "Your orders" (`/orders`); each order's status page has "← Back to menu".
- Important behaviour rules:
  - Prices come only from the server (`backend/data/menu.json` → SQLite); the server calculates totals.
  - Pickup name: 1–20 characters after trimming; quantity 1–10 per item; sweetness 0 / 25 / 50 / 100 %.
  - Order statuses: PENDING_PAYMENT, PAYMENT_FAILED, PAID, PREPARING, READY, COLLECTED, CANCELLED; staff can only move an order one step forward.
  ```mermaid
  stateDiagram-v2
    [*] --> PENDING_PAYMENT: order created
    PENDING_PAYMENT --> PAID: payment success → queue number
    PENDING_PAYMENT --> PAYMENT_FAILED: payment failure
    PAYMENT_FAILED --> PAID: paid again, success
    PAID --> PREPARING: Start
    PREPARING --> READY: Done
    READY --> COLLECTED: Collected
    PAID --> CANCELLED: Can't make + reason
    PREPARING --> CANCELLED: Can't make + reason
    COLLECTED --> [*]
    state CANCELLED {
        state "Refund pending" as RP
        [*] --> RP
        RP --> Refunded: Mark refunded
    }
  ```
  - A queue number is given only when payment succeeds, in the order payments complete; numbers restart each day (Bangkok date).
  - Staff session lasts 8 hours; 5 wrong logins in a row for one username block it for 3 minutes.
  - A sold-out drink can't be ordered or paid for: the server answers 409 naming the drink and stores nothing; an unknown variant still gets 400. Orders already paid are not changed.
- Simulations and exclusions:
  - Payment is simulated ("Simulate payment success" / "Simulate payment failure"); no real payment gateway.
  - Staff accounts are seeded; there is no sign-up.
  - Toppings are not included; some drinks are assumed iced-only until confirmed with the shop (see `_note` in `menu.json`).
  - No menu editing in the app: menu changes mean editing `menu.json` and re-running `seed.py`. The only change staff can make is to mark a whole drink sold out or back on (`/staff/menu`); a sold-out drink stays on the menu as "Sold out" and can't be ordered or paid for.
  - No staff roles: one shared shop account.
  - No real refunds, receipts or printing. Payment is simulated, so a refund is a recorded status: "Can't make" asks for a reason (sold out, shop closing, other) and the order's refund stays pending until staff press "Mark refunded" in the order history. In production this button would call the payment provider's refund API.
  - No BLENDED drinks are listed yet (the schema allows them).

## Setup, run and test
- Runtime versions and dependencies:
  - Python 3.13, Node 24 (npm 11), SQLite (Python built-in `sqlite3`).
  - Backend: FastAPI 0.163.1, uvicorn 0.54.0, pydantic 2.14.3, pytest 9.2.0 (full list: `backend/requirements.txt`).
  - Frontend: React 19.3, Vite 8.3, Tailwind CSS 4.3, oxlint 1.90 (`frontend/package.json`).
- Install:
  ```
  cd backend
  python -m venv .venv
  source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  python seed.py                   # creates backend/geta.db with the menu and test account

  cd ../frontend
  npm ci
  ```
- Run (two terminals):
  - Backend: `cd backend`, activate `.venv`, `uvicorn app.main:app --reload` → http://localhost:8000
  - Frontend: `cd frontend`, `npm run dev` → customer menu at http://localhost:5173, staff pages at http://localhost:5173/staff
  - Optional: `GETA_DB` sets the database file; `VITE_API_URL` sets the API address (default `/api`, which the Vite dev server proxies to `http://localhost:8000`).
- Test:
  - Backend: `cd backend && pytest -v`
  - Frontend: `cd frontend && npm run lint && npm run build`
  - CI (`.github/workflows/ci.yml`) runs both on every pull request into `main`.
- Sample data/test accounts:
  - `python seed.py` loads 45 drinks (80 priced variants) and the local test staff account **admin / admin**. Safe to rerun.
  - Test account is for local testing only.

## Reused work and limitations
- Libraries, starter templates, code and assets:
  - Vite React starter template (`npm create vite`). Changed: added Tailwind CSS v4 (`@tailwindcss/vite` in `vite.config.js`, `index.css` holds only `@import "tailwindcss"`); replaced the demo `App.jsx` with the menu page that loads `/menu` from the API (later replaced by `customer/OrderPage.jsx`; `App.jsx` removed 2026-11-24); added `/staff` pages (`StaffApp.jsx`, `StaffLogin.jsx`, `StaffHome.jsx`, `staffApi.js`) and a path check in `main.jsx`; set the page title to "Get A" and added the Plus Jakarta Sans font in `index.html`; removed the demo styles and images (no `App.css` or `src/assets/`). `frontend/README.md` is still the template's.
  - Tailwind CSS v4, FastAPI, uvicorn, pytest (see versions above).
  - Font: Plus Jakarta Sans (Google Fonts).
  - Menu items and prices transcribed from the Get A menu board photos (18 Nov 2026).
  - Mascot: generated with Claude, SVG artwork in React components with CSS animations (`frontend/src/shared/Mascot.jsx`, `MascotPeek.jsx`, `mascot.css`); not drawn by the team.
- Known limitations:
  - The login attempt limit is kept in memory, so restarting the server resets it.
  - `seed.py` always creates the admin / admin test account; it must not be used outside local testing.
  - The schema has no general migration step: the app (at startup) and `seed.py` only add the step 22 order columns (cancel reason, refund status, refunded time) to an older `backend/geta.db`, keeping every order; orders cancelled before that show "Refund pending" with no reason. Other schema changes may still need the database deleted and re-seeded.
  - CORS only allows `http://localhost:5173`.
  - The staff session token is kept in the browser's localStorage, so the shop device should not be shared with customers.
  - `seed.py` never deletes drinks that are removed from `menu.json` (old orders may reference them).
  - `backend/requirements.txt` pins `uvloop`, which does not install on Windows (see AGENTS.md).
  - No deployment setup (HTTPS, production database, production CORS); local use only.
  - Each customer is assumed to use their own phone: the browser remembers the orders it placed (at most 10, for 24 hours), so on a shared device the next person would see earlier customers' orders.
  - While a cancelled order's refund is pending, the menu shows a "Refund pending" notice that opens the order. Once staff press Mark refunded, the notice disappears (within 2 s) and the order leaves the browser's list, so the customer sees "Refunded" only by reopening the order link (`/order/<token>`). The cancelled screen does not refresh by itself.
  - The customer token is part of the order link (`/order/<token>`), so it appears in the browser history and address bar; anyone with the link can see that order (no login needed).
  - The customer menu loads which drinks are sold out when it opens; a drink switched off while a customer has the menu open still looks available until the page reloads, but the server refuses it with 409 at "Place order" or payment.
  - Pages update by asking the server every 2 s (polling), not instantly; the menu asks for each saved order separately, so one phone with 10 saved orders sends about 5 requests a second.
  - No shop opening hours (PLAN.md step 19, optional, not built): orders are accepted at any time.
  - No automated test for a server restart or two payments at the same moment (PLAN.md step 17, dropped), and no automated frontend tests; the customer and staff pages were checked by hand (EVIDENCE.md).
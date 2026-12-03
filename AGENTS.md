# Repository instructions

## Project context
- Get A: a drink-shop kiosk web app. Customers order and (simulated) pay without logging in; shop staff log in to run the order queue. Product details: README.md.
- Stack: FastAPI + SQLite (built-in `sqlite3`, no ORM) backend in `backend/`; React + Vite + Tailwind CSS frontend in `frontend/`.
- Versions: Python 3.13 and Node 24 (npm 11), the same locally and in CI.
- Windows: `requirements.txt` pins `uvloop`, which has no Windows support, so `pip install -r requirements.txt` may fail there; install the other packages without it or ask the team.

## Relevant files
- Folders are grouped by job: `core/` (shared helpers), `customer/` (no login), `staff/` (staff only), in both `backend/app/` and `backend/tests/`; the frontend uses `shared/`, `customer/` and `staff/` in `frontend/src/`.
- `backend/app/main.py`: FastAPI app, CORS, `GET /health`, `GET /menu`.
- `backend/app/schema.sql`: all tables and constraints (menu, variants, staff, sessions, orders, order items).
- `backend/app/core/db.py`: database connection (`GETA_DB` overrides the path), foreign keys on.
- `backend/app/core/security.py`: password hashing (PBKDF2-SHA256).
- `backend/app/core/shop_time.py`: Bangkok time and the business day of an order.
- `backend/app/customer/orders.py`: create order, simulated payment, view own order by `customer_token`.
- `backend/app/customer/validation.py`: every order and payment input rule; invalid input → 400 with a reason.
- `backend/app/staff/auth.py`: staff login/logout, `GET /staff/me`, `require_staff` dependency, session length and login attempt limit, `utc_now()` (the only clock read, replaced in tests).
- `backend/app/staff/queue.py`, `history.py`, `status.py`: staff queue, order history, and status changes (Start, Done, Collected, Can't make).
- `backend/seed.py`: creates tables and loads `backend/data/menu.json` and `backend/data/staff.json`.
- `backend/tests/core/`, `customer/`, `staff/`: tests for the matching code, e.g. `backend/tests/core/test_setup.py` (schema, seed and menu) and `backend/tests/staff/test_auth.py` (EVIDENCE.md SL-N, SL-R, SL-B, SL-A).
- `frontend/src/main.jsx`: picks the page from the path: `/staff...` (staff pages), `/order/<token>` (one order's status), `/orders` (the customer's active orders), otherwise the menu.
- `frontend/src/shared/`: `apiBase.js` (API address) and `ui.jsx` (shared UI pieces).
- `frontend/src/customer/`: `OrderPage.jsx` (menu and ordering, − n + per option on the menu cards, "View active orders (n)"), `OrderStatus.jsx` (payment and order status), `OrdersPage.jsx` (`/orders`, "Your orders"), `OrderRows.jsx` (the order rows on that page), `savedOrders.js` (loads the saved orders, removes finished or unknown ones), `orderStorage.js` (the list of orders this browser placed, in localStorage), `orderApi.js`.
- `frontend/src/staff/`: `StaffApp.jsx`, `StaffLogin.jsx`, `StaffHome.jsx` (queue), `StaffHistory.jsx`, `staffApi.js`.
- `.github/workflows/ci.yml`: CI for backend tests and frontend lint/build.
- `README.md`, `PLAN.md`, `EVIDENCE.md`: project documents written by the team.

## Change boundaries
- May change: code and tests for the step currently being worked on in PLAN.md.
- Must preserve:
  - Prices and totals come from the server only; never hard-code prices in the frontend.
  - Existing behaviour checked in EVIDENCE.md (all tests in `backend/tests/` must keep passing).
  - CI job names `backend` and `frontend` (used as required status checks).
  - `utc_now()` as the single clock read, so time can be controlled in tests.
  - Every staff-only endpoint uses `Depends(require_staff)`; customer endpoints (`/menu`, ordering, own order status) need no login. `/staff/login` and `/staff/logout` are public by design.
  - Payment stays simulated: no real payment gateway, API keys or card data.
  - No secrets in code. The only credentials in the repo are the local test account in `data/staff.json` (admin / admin, local testing only).
  - All time logic (sessions, login block, paid_at, daily queue date) uses `utc_now()`; never call `datetime.now()` directly.
- Ask first before:
  - Changing `schema.sql`, `seed.py`, `data/*.json` or the test account.
  - Changing or removing an existing test, or an expected outcome in EVIDENCE.md.
  - Adding a new dependency.
- Do not run git commands that change anything (add, commit, push, merge, rebase, reset, stash, switch); the team does all git work. Read-only commands (status, log, diff, show) are fine.
- Do not edit the Markdown documents unless asked; the team writes them.

## Commands
- Run:
  - Backend (one command per line; Windows PowerShell 5 doesn't support `&&`):
    - `cd backend`
    - Activate the venv: Windows `.venv\Scripts\Activate.ps1`, macOS `source .venv/bin/activate`
    - `python seed.py`
    - `uvicorn app.main:app --reload`
  - Frontend: `cd frontend && npm run dev`
- Test:
  - Backend: `cd backend && pytest -v`
  - Frontend: `cd frontend && npm run lint && npm run build`

## Working and review expectations
- Read PLAN.md first and work on one step at a time; propose a plan before writing code and wait for approval.
- Expected outcomes in EVIDENCE.md are written by the team before tests; write tests against them, not the other way round.
- Keep each change small and focused on one step, so it can be reviewed in one pull request.
- After each change, run the test commands and report the real output (number passed/failed, any errors).
- Report failures, skipped checks and anything uncertain plainly; do not claim something works without a check.
- Point out when the code and PLAN.md or EVIDENCE.md no longer match.
- For each behaviour, test a normal case, a rejected case and a boundary case.
- After a rejected action, check that stored data is unchanged (row counts and status before = after), not only the error code.
- Use a fake `utc_now()` (monkeypatch) for anything time-based; never `sleep` in tests.

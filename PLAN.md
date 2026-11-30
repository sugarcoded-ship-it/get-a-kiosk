# Implementation plan

## First workflow
- Customer: opens the menu → picks drinks (temperature, size, sweetness, quantity) → enters a pickup name → pays (simulated) → sees a queue number and order status.
- Shop: logs in → sees paid orders in the queue → Start → Done → Collected → the customer's status page shows Making, Ready for pickup, Enjoy.
- Rejected path: a failed payment never gets a queue number and never reaches the shop queue.

## Steps
| # | Change | Component | Check | Status |
|---|---|---|---|---|
| 1 | Backend skeleton, SQLite schema, seed script, `GET /health`, `GET /menu` | `backend/app/`, `seed.py` | `test_setup.py` | Done (a5c6257) |
| 2 | Frontend lists the menu from the API | `frontend/src/App.jsx` | Manual: menu shows at http://localhost:5173 | Done (dbb0be3) |
| 3 | Real shop menu with variants, orders and order items schema, test staff account | `schema.sql`, `data/menu.json`, `data/staff.json`, `seed.py` | `test_setup.py` (S1) | Done (e1ad39c) |
| 4 | Staff login, logout, `/staff/me`, `require_staff`, 8 h sessions | `backend/app/auth.py` | `test_auth.py` (SL-N, SL-R, SL-B, SL-A) | Done (b0d1dcb) |
| 5 | Staff login page and placeholder staff home | `frontend/src/Staff*.jsx`, `staffApi.js` | Manual SL-M | Done (0f4a861) |
| 6 | Login attempt limit (5 wrong → 3 min block) | `auth.py`, `StaffLogin.jsx` | `test_auth.py`, SL-M | Done (fb3ce94) |
| 7 | CI: backend tests, frontend lint/build on PRs | `.github/workflows/ci.yml` | CI run on PR #4 | Done (db4ad73) |
| 8 | Create order: server checks items and calculates total; status PENDING_PAYMENT | `POST /orders` in `backend/app/orders.py` (new router, included in `main.py`); tests in `backend/tests/test_orders.py` *(suggested)* | F1-N, F1-R, F1-B | Done (e4e40be) |
| 9 | Simulated payment success/failure; queue number on success | `POST /orders/{ref}/pay` with `{"result": "success" \| "failure"}` in `orders.py`; queue number from `utc_now()` → Bangkok date; tests in `test_orders.py` *(suggested)* | F1-N, F1-R, F1-B | Done (e4e40be) |
| 10 | Customer order page: cart, name, pay, status | `GET /orders/{ref}` in `orders.py`; `frontend/src/OrderPage.jsx`, `OrderStatus.jsx`, `orderApi.js`; `/order/...` path in `main.jsx` *(suggested)* | F1-A, M1 | Done (e4e40be) |
| 11 | Staff queue and order history endpoints (staff only) | Queue: `GET /staff/queue` in `backend/app/staff_queue.py` with `Depends(require_staff)`; tests in `backend/tests/test_staff_queue.py`. History: `GET /staff/orders` in `backend/app/staff_history.py` with `Depends(require_staff)`; tests in `backend/tests/test_staff_history.py`; page `frontend/src/StaffHistory.jsx` at `/staff/history` | F2-N, F2-B, F2-A; history: OH-N, OH-R, OH-B, OH-A, OH-M | History: Done (badb381) · Queue: Done (5b723e5) |
| 12 | Status changes: Start, Done, Collected (one step forward only), Can't make (from PAID or PREPARING) | `POST /staff/orders/{id}/start`, `/done`, `/collect`, `/cancel` in `staff_orders.py` (after step 11 is merged); one conditional `UPDATE … WHERE id = ? AND status IN (…)` so two tabs can't both succeed; times from `utc_now()`: ready_at, collected_at, cancelled_at (Start saves no time)  | F2-N, F2-R, F2-B | Done (68a57bc)|
| 13 | Staff queue page replaces placeholder staff home | `frontend/src/StaffHome.jsx` (+ `fetchQueue`, `changeStatus` in `staffApi.js`) | M1; queue page parts of F2-N, F2-B, F2-A | Done (bd051fb) |
| 14 | Full walkthrough on phone + laptop | whole app | M1 | Not started |
| 15 | Order history uses the business day (queue_date if paid, otherwise the Bangkok date of created_at); shared Bangkok time helpers | `backend/app/shop_time.py`, `staff_history.py`; tests in `test_shop_time.py`, `test_staff_history.py` | OH-N, OH-B | Done (4bc572d) |
| 16 | Order input validation: one place for order/payment input rules, one status code with a clear reason, reject quantity `"2"` / `1.0` | `backend/app/validation.py`, minimal change in `orders.py`; tests in `test_validation.py` | F1-R | Done (2562bf2) |
| 17 | Persistence and data-integrity tests: survives a new app instance, re-seed keeps orders, a menu price change leaves old orders unchanged, concurrent payments get distinct queue numbers, double-pay gives one number | `backend/tests/test_persistence.py` *(suggested)* | (to be added) | Dropped (2026-11-26) |
| 18 | Mark a drink sold out: staff switch a whole drink off or back on (every size and temperature at once, because the real cause is a missing ingredient); the customer menu shows it as "Sold out" and it can't be added; the server refuses to create an order with a sold-out drink, or to pay for an unpaid one, with 409, storing nothing and recording no payment; an unknown variant still gives 400; orders already paid are not changed | `GET /staff/menu`, `PATCH /staff/menu/{drink_id}` with `Depends(require_staff)` in `backend/app/staff/menu.py` (new): sets `menu_variants.available` on every variant of the drink in one transaction (no schema change); check on create and pay in the orders router; `GET /menu` also returns unavailable variants, with `available: false`; page `frontend/src/staff/StaffMenu.jsx` at `/staff/menu`; tests in `backend/tests/staff/test_sold_out.py` *(suggested)* | SO-N, SO-R, SO-B, SO-A, SO-M (to be added) | Done (e54984a) |
| 19 | Shop opening hours Mon–Sat; orders rejected when closed (optional) | `data/shop_hours.json`, `shop_time.py`, check in `orders.py` *(suggested)* | (to be added) | Not started |
| 20 | Files grouped by job (core, customer, staff); unused `App.jsx` removed; no behaviour change | `backend/app/`, `backend/tests/`, `frontend/src/` (imports and paths only) | all tests in `backend/tests/`; `npm run lint`, `npm run build` | Done (dccbe4a) |
| 21 | Customer can return to all their active orders: the browser keeps a list of the orders it placed (newest first, at most 10, none older than 24 h; the old single saved order is moved into it); "View active orders (n)" on the menu (hidden when there are none) always opens the new "Your orders" page (`/orders`); "← Back to menu" on the order status screens; the orders-ahead text says which ones are the customer's own ("your order #n"); COLLECTED, CANCELLED or unknown (404) orders are removed, a network error never removes one | `frontend/src/customer/orderStorage.js`, `savedOrders.js`, `OrderRows.jsx`, `OrdersPage.jsx`, `OrderPage.jsx`, `OrderStatus.jsx`, `orderApi.js`; `frontend/src/main.jsx`; `frontend/src/shared/ui.jsx` | MO-N, MO-R, MO-B, MO-A, MO-M | Done (8bec16d, 42922a7) |
| 22 | Cancel reason + refund status: "Can't make" requires a reason (SOLD_OUT, SHOP_CLOSING or OTHER); a cancelled order records cancel_reason and refund_status PENDING (it was paid); staff press "Mark refunded" → REFUNDED with refunded_at; the customer's cancelled screen shows the reason and "Refund pending" / "Refunded"; payment stays simulated, so a refund is a recorded status (in production "Mark refunded" would call the payment provider's refund API) | `schema.sql` (cancel_reason, refund_status, refunded_at; missing columns added to an existing database without losing orders); `POST /staff/orders/{id}/cancel` with {"reason": …} and new `POST /staff/orders/{id}/refund` in `backend/app/staff/status.py`, `Depends(require_staff)`, one conditional UPDATE each; `GET /orders/{token}` also returns cancel_reason and refund_status; history returns all three; `savedOrders.js`, `OrderPage.jsx`, `OrderStatus.jsx`, `StaffHome.jsx`, `StaffHistory.jsx`, `staffApi.js`; tests in `backend/tests/staff/test_refund.py` *(suggested)* | RF-N, RF-R, RF-B, RF-A, RF-M | Done (121affd, efc7bdf) |

## Plan review
- What the AI suggested for this plan:
  - **Order states and flow:** PENDING_PAYMENT → PAID → PREPARING → READY → COLLECTED, with
    PAYMENT_FAILED and CANCELLED as end states; status belongs to the whole order, and any
    move not in the flow is rejected with nothing changed.
  - **Server-side rules:** prices taken only from the database (any total sent by the browser
    is ignored); invalid option, sweetness, name or quantity rejected with 400; queue number
    and status set in one transaction; a repeated payment confirmation gives no second number.
  - **Daily queue number:** restarts at 1 each Bangkok day, based on the payment time, with
    timestamps stored in UTC.
  - **Two kinds of access:** a shop session token (`Authorization: Bearer`, expires after
    8 hours) for staff, and a random `customer_token` that is part of the order URL
    (`/order/<token>` in the app, `/orders/{token}` in the API), only opens the customer's
    own order and is never returned to the shop.
  - **"View active orders" always opens the list:** even with one active order, so the customer sees the same screen every time and the button's label matches what opens; the cost is one extra tap when there is only one order.
  - **Each customer uses their own phone:** the browser keeps the orders it placed; this assumes one device per customer (the shop has no shared tablet or kiosk); on a shared device the next person would see earlier customers' orders.
  - **One list of orders:** the list lives only on `/orders`; status pages link back to the menu instead of repeating it.
  - **A network error never removes an order:** only COLLECTED, CANCELLED or 404 remove one; entries older than 24 h or beyond 10 are dropped.
- What we changed or confirmed, and why:
  - **Real menu instead of placeholder:** replaced the placeholder menu (5 drinks, one price
    each) with all 45 drinks from the real Get A board (80 price options) and
    temperature/size variants, because a kiosk for a real shop must show what the shop
    actually sells, and user feedback on a fake menu would not be meaningful.
  - **No price formulas:** dropped the "Large = +5 THB" rule. Each option stores the exact
    board price, because the real prices don't follow one rule.
  - **Toppings left out for now:** the shop has 6 toppings (5–10 THB), but we kept them out
    of scope to finish the core workflow first.
  - **Simulated payment:** checkout uses a mock gateway (success/fail), because real payment
    needs a merchant account and is outside the course scope.
  - **Queue number restarts daily:** based on the Bangkok date of payment, with timestamps
    stored in UTC, so numbers stay short and don't reset at the wrong time.
  - **One shop account, no roles:** the shop is small, so roles would add complexity
    without helping the workflow. Sessions expire after 8 hours (about one shift).
  - **Login attempt limit added (AI-suggested):** block set to 3 minutes instead of 5 so the
    team can test it in reasonable time. It's counted per username, not per device, and
    kept in memory (see Chaiyanun's entry in EVIDENCE.md).
  - **CI added:** backend tests and frontend lint/build must pass on every PR before
    merging, so a broken change can't reach main unnoticed.
  - **"Can't make" also after Start:** allowed on PAID and PREPARING orders, not only PAID, because a drink can fail while it is being made (e.g. an ingredient runs out); otherwise the order would be stuck in PREPARING and the customer would see "Making" forever. Not allowed on READY, because the drink is already made.
  - **No time saved for Start:** the orders table has ready_at, collected_at and cancelled_at but no started_at; we kept it that way so step 12 needs no schema change.
  - **Queue in its own file:** `GET /staff/queue` is in `staff_queue.py` instead of `staff_orders.py`, because step 12 was being written in `staff_orders.py` at the same time; separate files avoid a merge conflict (the same reason the history is in `staff_history.py`).
  - **Queue shows orders from all days:** no date filter, oldest payment first, so a drink nobody picked up stays visible until staff press Collected, instead of silently disappearing from the queue at midnight while staying READY in the database.
  - **Strict input checks in one place:** `validation.py` holds every order and payment rule and returns 400 with a reason; scoped to the orders router and (since step 18) the staff menu router, so staff login, queue, history and status endpoints are unchanged; Pydantic's lax mode had accepted quantity "2", 1.0 and true.

## Progress and revisions
- 2026-11-16: steps 1–2 done.
- 2026-11-18: steps 3–6 done.
- 2026-11-19: step 7 done; PR #3 (staff login) and #4 (CI) merged; `pytest -v` → 34 passed.
- 2026-11-20: steps 8–10 done; PR #6 (customer ordering, mock payment, order status) merged.
- 2026-11-21: step 12 done; `pytest -v` → 143 passed.
- 2026-11-21: step 11 queue done; `pytest -v` → 158 passed.
- 2026-11-21: step 13 done; `npm run lint` and `npm run build` pass; checked in the browser.
- Remaining: step 14; optional step 19 (not started).
- Revisions:
  - 2026-11-19: EVIDENCE.md F1-N, F1-B and M1 examples changed from the placeholder menu (Iced Latte 45 ฿ + Thai Milk Tea 40 ฿ = 85 ฿) to real `menu.json` drinks, Latte · Iced × 1 (40 ฿) + Milk Tea · Iced · L × 2 (60 ฿) = 100 ฿, before steps 8–9 are built; S1 rewritten for the real schema (6 tables, 45 items, 80 variants, admin). Decided by Waranyu Chunhachatcharachai 6681376.
  - 2026-11-21: step 12 rules changed before the code was written: "Can't make" now works on PAID and PREPARING orders (was PAID only), and on a READY order it is refused (409); Start saves no time (there is no started_at column, so no schema change); a status change on an order id that doesn't exist → 404. EVIDENCE.md F2-N, F2-R and F2-B were updated to match, but only after the step 12 tests were written. Decided by Waranyu Chunhachatcharachai 6681376
  - 2026-11-23: order history now groups orders by business day (queue_date for paid orders, the Bangkok date of created_at otherwise) via the new `backend/app/shop_time.py`; found because the queue and the history used different days across midnight (an order created 23:59:50 and paid 00:00:10 got queue #1 of the new day but was listed on the previous day). EVIDENCE.md OH-N and OH-B were updated to match, after the change. Decided by Natthakul Yikusung 6680972
  - 2026-11-23: step 16: customer order input rules moved into `backend/app/validation.py`; invalid order or payment input now returns 400 with {"detail": reason} everywhere on the orders router (was a mix of 422 from FastAPI and 400 from `orders.py`); quantity and variant_id must be strict integers, because Pydantic's lax mode had accepted quantity "2", 1.0 and true; the customer pages show the reason. `test_orders.py` payment test changed from 422 to 400 (teammate's test; owner asked to review the PR). EVIDENCE.md F1-R was updated to match, after the change. Decided by Natthakul Yikusung 6680972
  - 2026-11-24: files grouped by job instead of one flat folder, so each folder matches who owns it and a change usually touches one folder. Backend: `app/core/` (db.py, security.py, shop_time.py), `app/customer/` (orders.py, validation.py), `app/staff/` (auth.py; staff_queue.py → queue.py, staff_history.py → history.py, staff_orders.py → status.py); tests in `tests/core/`, `tests/customer/`, `tests/staff/` (test file names unchanged). Frontend: `src/shared/` (apiBase.js, ui.jsx), `src/customer/` (OrderPage.jsx, OrderStatus.jsx, orderApi.js), `src/staff/` (Staff*.jsx, staffApi.js); unused `App.jsx` removed (not imported since e4e40be). Imports only, no behaviour change: `pytest -v` → 259 passed before and after, `npm run lint` and `npm run build` pass; the move alone gives the same bundle, and removing `App.jsx` only drops CSS for classes no other file uses (18.66 → 18.26 kB). Paths in rows 1–19 and earlier entries are the paths at the time. Decided by Natthakul Yikusung 6680972
  - 2026-11-24: found during a manual check: a customer with two paid orders could only see the latest one; the status page said "1 order ahead" but that was the customer's own earlier order, which they could no longer open. Added step 21 and moved it before step 17, because it affects customers directly, while step 17 adds tests for behaviour that already works. Decided by Waranyu Chunhachatcharachai 6681376
  - 2026-11-24: step 21 built: the browser keeps a list of the orders it placed instead of only the last one; "View active orders (n)" on the menu opens the new "Your orders" page (`/orders`); the order status screens got "← Back to menu"; the orders-ahead text names the customer's own orders ("your order #n"). A "Your other orders" list was first added to the status pages and then removed, so the list of orders lives in one place (`/orders`). Frontend only: `pytest -v` → 259 passed before and after; `npm run lint` and `npm run build` pass; manual check not done yet. Decided by Waranyu Chunhachatcharachai 6681376
  - 2026-11-24: Docs corrected to match the code: the customer token is in the URL, not an X-Customer-Token header (`/order/<token>` in the app, `GET /orders/{token}` and `POST /orders/{token}/pay` in the API). Decided by Waranyu Chunhachatcharachai 6681376
  - 2026-11-26: step 17 (persistence and data-integrity tests) dropped. Data is kept in a single SQLite file, queue numbers are protected by UNIQUE(queue_date, queue_number) and given in the same transaction as the payment, and the remaining time went to step 21 and the documents. There is no automated test yet for a restart or for two payments at the same moment. Decided by Waranyu Chunhachatcharachai 6681376
  - 2026-11-29: checkpoint feedback (27 Nov): the lecturer asked what happens to the customer's money when staff cancel an order. Our answer has two parts: prevent (step 18, the sold-out switch, so customers can't order or pay for a drink the shop can't make) and handle (cancel reason and refund status, a separate step). Tasks swapped: the sold-out switch is now Natthakul's; refund status and cancel reason are Waranyu's. Step 18 is no longer optional and now works per drink, not per option, because a missing ingredient stops every size and temperature of that drink together. It reuses the existing `menu_variants.available` flag (the switch sets it on all of the drink's variants), so there is no schema change. Decided by Natthakul and Waranyu
  - 2026-11-30: step 22 added, the "handle" half of the 27 Nov checkpoint answer: every cancelled paid order records why (cancel_reason) and whether the money has been given back (refund_status NONE / PENDING / REFUNDED, refunded_at). "Can't make" now needs a reason, so a call without one gets 400 (it was 200); existing step 12 tests that cancel without a body are updated to send a reason. Expected outcomes RF-N, RF-R, RF-B, RF-A and RF-M were written in EVIDENCE.md before the code. Decided by Waranyu Chunhachatcharachai 6681376
  - 2026-11-30: step 22 extended: the customer menu shows a "Refund pending" notice for each cancelled order whose refund is pending (tapping it opens the order, which shows the reason); such an order now stays in the browser's saved list until it is refunded, so MO-R's expected outcome changed (was: every CANCELLED order removed) before the MO manual checks were run. "Your orders" (`/orders`) is unchanged. Frontend only (`savedOrders.js`, `OrderPage.jsx`, `OrderStatus.jsx`): `pytest -q` → 354 passed; `npm run lint` and `npm run build` pass. Decided by Waranyu Chunhachatcharachai 6681376
  - [other changes to the approach]

# Development evidence

## Behaviour checks

### Setup and schema

#### S1 — Database setup and constraints
- Behaviour being checked: seeding creates all tables safely and the database rejects clearly invalid data.
- Expected outcome, written before AI-generated test code: after `python seed.py` there are 6 tables (menu_items, menu_variants, staff_users, staff_sessions, orders, order_items), 45 menu items with 80 variants and 1 staff account `admin` whose password is stored hashed; running seed again keeps 45, 80 and 1 and does not reset a variant's `available` flag; an integrity error is raised for a variant with temperature other than HOT/ICED/BLENDED, size other than ONE/M/L, or a duplicate drink + temperature + size; an order with status 'BOGUS', an empty, whitespace-only or 21-character customer_name, a queue number without a queue date, or the same queue number twice on one date; an order item with sweetness 30, quantity 0 or 11, or an unknown variant. A 20-character name, quantity 10 with sweetness 25, and the same queue number on different dates are accepted. `GET /menu` returns 45 drinks ordered by category then name with exact prices (e.g. Latte Hot 35 ฿ / Iced 40 ฿, Milk Tea Iced M 25 ฿ / L 30 ฿).
- Test reference and command, or manual steps: `backend/tests/core/test_setup.py`, run with `pytest -v` in backend/: `test_seed_creates_all_tables`, `test_seed_loads_menu_items_and_variants`, `test_seeding_twice_does_not_duplicate_menu`, `test_seeding_does_not_overwrite_availability`, `test_seed_loads_hashed_admin_staff_password`, `test_invalid_variant_rejected` (WARM-ONE, HOT-XL, HOT-ONE), `test_invalid_order_rejected` (status-bogus, name-empty, name-whitespace, name-21-chars, queue-number-without-date), `test_customer_name_of_20_chars_allowed`, `test_same_queue_number_on_same_date_rejected`, `test_same_queue_number_on_different_dates_allowed`, `test_invalid_order_item_rejected` (sweetness-30, quantity-0, quantity-11), `test_valid_order_item_allowed`, `test_order_item_with_unknown_variant_rejected`, `test_get_menu_variant_prices`, `test_get_menu_ordered_by_category_then_name`
- Actual result: passed (2026-11-19, 34 passed in total, 23 of them S1; 1 warning: StarletteDeprecationWarning about httpx in the test client).
- Correction and rerun, if needed: the menu was changed to the real shop menu with variants (e1ad39c), so this expected outcome was rewritten on 2026-11-19. Before, it said 5 tables, 5 menu items, 1 "shop" account, and an order item with an unknown menu item. Decided by Waranyu Chunhachatcharachai 6681376, because a kiosk for a real shop must show what the shop actually sells, and user feedback on a fake menu would not be meaningful (PLAN.md, "Real menu instead of placeholder"). Not tested yet, so not claimed here: price ≥ 0, available is 0 or 1, unique customer_token, totals ≥ 0, queue_number > 0. Since step 18, `GET /menu` no longer hides unavailable variants: it returns them with `available: false` (see SO-N).

### Feature 1 - Ordering and simulated payment

#### F1-N — Feature 1: normal case
- Behaviour being checked: A customer orders drinks, enters a pickup name, pays through the mock gateway and receives a queue number. 
- Expected outcome, written before AI-generated test code: customer "Natt" orders Latte · Iced × 1, 50% sweet (40 ฿) and Milk Tea · Iced · L × 2, 25% sweet (2 × 30 = 60 ฿); the order is saved as PENDING_PAYMENT with total 100 ฿ and no queue number; after "Simulate payment success" the order becomes PAID, gets the next queue number (e.g. #12 if the last paid order was #11) and records paid_at; the status page shows "#12 — Paid, in the queue" with the items and the name Natt.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

#### F1-R — Feature 1: rejected action
- Behaviour being checked: failed payments and invalid orders never reach the shop.
- Expected outcome, written before AI-generated test code: after "Simulate payment failure" the order becomes PAYMENT_FAILED, has no queue number, does not appear in the shop queue, and the customer sees "Payment didn't go through"; invalid order or payment input is rejected with exactly 400 and {"detail": "<reason>"}: customer_name 1–20 characters after trimming (empty or only spaces refused), at least 1 item, quantity a strict integer 1–10 ("2", 1.0, true and null refused), sweetness_percent 0 / 25 / 50 / 100 (default 100 when missing; 30, "50" and 50.0 refused), variant_id a strict integer ("7" and true refused) that exists (otherwise "Unknown or unavailable menu variant"; a known variant of a sold-out drink → 409, see SO-R), payment result exactly "success" or "failure"; after any rejection the orders and order_items tables are unchanged (same row count as before) and a rejected payment leaves the order unchanged.
- Test reference and command, or manual steps: `backend/tests/customer/test_validation.py` (a valid, a rejected and a boundary case for every rule; exact 400, the reason text and row counts checked after each rejection; `/staff/login` still returns 422, so other routers are unchanged), run with `pytest -v` in backend/. Payment failure: `test_orders.py::test_payment_failure_gets_no_queue_number` (PAYMENT_FAILED, no queue_number, queue_date or paid_at stored), `test_orders.py::test_failed_payment_can_be_retried`, `test_staff_queue.py::test_only_paid_preparing_ready_in_the_queue` (a PAYMENT_FAILED order is not in the queue), `test_staff_queue.py::test_unpaid_order_joins_queue_only_after_payment` (a failed order is not in the queue until it is paid). Manual: place an order at http://localhost:5173, press "Simulate payment failure", then check /staff and /staff/history.
- Actual result: passed (2026-11-23, 259 passed in total, 72 of them in `test_validation.py`; 1 warning: StarletteDeprecationWarning about httpx in the test client). Check that the tests can fail: quantity "2" temporarily let through again → 2 tests failed (`test_quantity_rejected[2]`, `test_bad_quantity_in_second_item_names_that_item`); restored → passed. Manual check in the browser (2026-11-23): after "Simulate payment failure", order #28 showed "Payment didn't go through" ("Order #28 was not sent to the shop and no money was taken") with "Try again" and "Start a new order"; orders #28 and #29 were not in the staff queue, and the history for 23/11/2026 listed both as PAYMENT FAILED with no queue number and no paid time.
- Correction and rerun, if needed: none needed. Rule changed 2026-11-23: 422/400 mix → 400 everywhere on the orders router; expected outcome updated after the change.

#### F1-B — Feature 1: boundary / interaction
- Behaviour being checked: the server calculates the total itself, and queue numbers follow the order in which payments complete.
- Expected outcome, written before AI-generated test code: if the client sends a wrong price or total (e.g. 1 ฿ for a Latte), the saved total is still calculated from menu prices (40 + 2 × 30 = 100 ฿); if order A is created before order B but B is paid first, B gets #n and A gets #n+1; paying the same order twice does not change its queue number or create a second one. Accepted boundaries: a 20-character name, quantity 10, and the name "  Natt  " saved as "Natt". Daily reset, with a fake `utc_now()`: an order paid at 2026-11-20T16:59:00Z (23:59 Bangkok, 20 Nov) gets #n with queue_date 2026-11-20; the next order paid at 2026-11-20T17:00:00Z (00:00 Bangkok, 21 Nov) gets #1 with queue_date 2026-11-21; an order paid at 2026-11-21T00:00:00Z (UTC midnight, 07:00 Bangkok) gets #2, not #1.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

#### F1-A — Feature 1: access
- Behaviour being checked: customers do not need to log in to order, but they can only see their own order and cannot use shop actions.
- Expected outcome, written before AI-generated test code: a customer with no login can view the menu, create an order and view that order's status; viewing an order returns only that order's details, never other customers' orders; calling the shop queue, order history or status-change endpoints without a shop login returns 401 and changes nothing.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

### Feature 2 — Shop queue and order status

#### F2-N — Feature 2: normal case
- Behaviour being checked: shop staff move a paid order through the queue and the customer sees each change.
- Expected outcome, written before AI-generated test code: the logged-in shop sees only PAID / PREPARING / READY orders, oldest payment first; for order #12, Start → PREPARING (no time saved), Done → READY with ready_at saved, Collected → COLLECTED with collected_at saved (leaves the queue); the saved times come from utc_now() (a fake clock in tests); the customer's status page updates to Making, then "Ready for pickup", then "Enjoy, Natt!"; the order history shows #12 as COLLECTED.
- Test reference and command, or manual steps:
  - Queue (step 11): `cd backend && pytest -v tests/test_staff_queue.py`; manual: paid an order as "ghost1", then called `GET /staff/queue` as admin from PowerShell.
  - Queue page (step 13): manual in the browser: paid an order on the customer page, then used `/staff` with the customer's status page open in another window.
  - Step 12: `cd backend && pytest -v tests/staff/test_staff_orders.py`: `test_start_done_collected` (Start → PREPARING with no time saved; Done → READY with ready_at; Collected → COLLECTED with collected_at; times from a fake `utc_now()`). Not covered by these tests: the customer's status page (Making, "Ready for pickup", "Enjoy, Natt!") and the order history showing COLLECTED (manual, M1).
- Actual result:
  - Queue (step 11): 15 passed, full suite 158 passed (2026-11-21); with the real Start / Done / Collected the queue showed PAID → PREPARING → READY → gone. Manual: ghost1, PAID, queue number 1, 175 ฿, drinks listed, no `customer_token`.
  - Queue page (step 13): the order appeared in "To make" without a reload; Start → "Making", Done → "Ready for pickup", Collected → gone; the customer's page followed (Making, Ready, Enjoy) (2026-11-21).
  - Step 12: passed (2026-11-30, 44 passed in `test_staff_orders.py`, 354 in total; 1 warning: StarletteDeprecationWarning about httpx in the test client). Customer page and history parts: Pending (M1).
- Correction and rerun, if needed: queue and queue page: none needed; step 12: none needed.

#### F2-R — Feature 2: rejected action
- Behaviour being checked: status changes can only move one step forward.
- Expected outcome, written before AI-generated test code: trying PAID → READY, PAID → COLLECTED, READY → PREPARING, "Can't make" on a READY order, or marking an order COLLECTED a second time is rejected (409) and the status stays the same; any status action on a PENDING_PAYMENT, PAYMENT_FAILED, COLLECTED or CANCELLED order is rejected (409) and nothing changes; any status action on an order id that doesn't exist → 404.
- Test reference and command, or manual steps: `cd backend && pytest -v tests/staff/test_staff_orders.py`: `test_wrong_step_rejected_and_nothing_changes` (PAID → READY, PAID → COLLECTED, READY → PREPARING, Can't make on READY, plus PREPARING → PREPARING, PREPARING → COLLECTED and READY → READY), `test_no_button_works_on_unpaid_or_finished_orders` (all 4 buttons on PENDING_PAYMENT, PAYMENT_FAILED, COLLECTED and CANCELLED, which includes Collected a second time), `test_unknown_order_returns_404_and_nothing_changes` (all 4 buttons). Each compares every orders and order_items row before and after.
- Actual result: passed (2026-11-30, 27 of the 44 tests in `test_staff_orders.py`; 354 passed in total; 1 warning: StarletteDeprecationWarning).
- Correction and rerun, if needed: none needed. Since step 22, Can't make needs a reason, so these tests send {"reason": "OTHER"} with it (helper `_press`); their expected results are unchanged.

#### F2-B — Feature 2: boundary / interaction
- Behaviour being checked: "Can't make" cancellation, and what the queue and history show.
- Expected outcome, written before AI-generated test code: "Can't make" on a PAID or a PREPARING order (with a reason, see RF-N) sets it to CANCELLED, saves cancelled_at and removes it from the queue; the order history shows every order newest first, including PENDING_PAYMENT, PAYMENT_FAILED and CANCELLED, but those never appear in the queue; if two shop tabs press Start on the same order at the same time, only one succeeds.
- Test reference and command, or manual steps:
  - Queue (step 11): `cd backend && pytest -v tests/test_staff_queue.py`
  - Queue page (step 13): manual in the browser, including `/staff` open in two tabs.
  - Step 12: `cd backend && pytest -v tests/staff/test_staff_orders.py`: `test_cant_make_on_paid_or_preparing` (PAID and PREPARING → CANCELLED with cancelled_at from a fake `utc_now()`), `test_second_tab_pressing_start_is_rejected`, `test_two_tabs_press_start_at_the_same_moment` (two threads released together: one 200, one 409). Leaving the queue is covered by the queue tests above; the history part by OH-N.
- Actual result:
  - Queue (step 11): unpaid, failed, collected and cancelled orders never appear; empty queue → `{"orders": []}`; an uncollected READY order from 23:59 the previous Bangkok day stays first; after the real Can't make the order leaves the queue; the queue changes no rows. All passed (2026-11-21).
  - Queue page (step 13): a failed payment never appeared; Can't make asked first (Cancel changed nothing, OK removed the card); Start pressed in two tabs → the second showed "already changed" (2026-11-21).
  - Step 12: passed (2026-11-30, 4 of the 44 tests in `test_staff_orders.py`; 354 in total).
- Correction and rerun, if needed: queue and queue page: none needed; step 12: none needed. Since step 22, Can't make sends {"reason": "OTHER"} in these tests; expected results unchanged (the reason itself is checked in RF-N).

#### F2-A — Feature 2: access
- Behaviour being checked: only a logged-in shop account can use the shop pages.
- Expected outcome, written before AI-generated test code: logging in as the test account admin / admin creates a session and opens the queue; a wrong password shows "Invalid username or password" and creates no session; without a session, or after Log out, the queue, history and status-change endpoints return 401 and the old session token no longer works.
- Test reference and command, or manual steps:
  - Queue (step 11): `cd backend && pytest -v tests/test_staff_queue.py`; manual: `GET /staff/queue` with no token from PowerShell.
  - Queue page (step 13): manual in the browser.
  - Step 12: `cd backend && pytest -v tests/staff/test_staff_orders.py`: `test_buttons_need_staff_login` (Start, Done, Collected and Can't make with no token, a made-up token and a logged-out token → 401, every row unchanged). Not covered by these tests: an expired session on Start / Done / Collected (Can't make with an expired session is in `test_refund.py`, RF-A).
- Actual result:
  - Queue (step 11): no token, a customer token, an expired session (exactly 8 h) and a logged-out token → 401, rows unchanged; manual: 401 `{"detail":"Not logged in"}` (2026-11-21).
  - Queue page (step 13): admin / admin opened the queue; Log out → back to the login page (2026-11-21).
  - Step 12: passed (2026-11-30, 12 of the 44 tests in `test_staff_orders.py`; 354 in total). Expired session on Start / Done / Collected: Pending.
- Correction and rerun, if needed: queue and queue page: none needed; step 12: none needed. Since step 22, Can't make sends a reason in these tests; the 401 comes before the body is checked (RF-A), so expected results are unchanged.

### Manual walkthrough

#### M1 — Full workflow on the website
- Behaviour being checked: one customer and the shop complete a full order in the browser, plus one failed payment.
- Expected outcome, written before AI-generated test code: on a phone, a customer orders Latte · Iced × 1 (50% sweet) and Milk Tea · Iced · L × 2 (25% sweet), total 100 ฿, pays with "Simulate payment success" and sees a queue number; on a laptop, the shop logs in, sees the order in "To make", presses Start, Done and Collected, and the customer's page changes to Making, Ready and "Enjoy"; a second order paid with "Simulate payment failure" shows "Payment didn't go through", never appears in the queue, and appears in the order history as PAYMENT_FAILED.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

### Staff login

Setup for every check: a fresh test database with the local test account admin / admin and no sessions. `ghost` is a username that doesn't exist. Automated tests: `backend/tests/staff/test_auth.py`, run with `pytest -v` in backend/.

#### SL-N — Staff login: normal case
- Behaviour being checked: staff log in with the right username and password and get a session that lasts 8 hours.
- Expected outcome, written before AI-generated test code: admin / admin → 200 with a token and username "admin"; exactly 1 new session row, expiring 8 hours after it was created; `GET /staff/me` with that token → 200 "admin".
- Test reference and command, or manual steps: `test_correct_login_creates_8_hour_session`
- Actual result: passed (2026-11-18, 34 passed).
- Correction and rerun, if needed: none needed.

#### SL-R — Staff login: rejected action
- Behaviour being checked: bad logins are refused without revealing which usernames exist, and password guessing is limited.
- Expected outcome, written before AI-generated test code: a wrong password, or the unknown username ghost, → the same 401 "Invalid username or password", no token, no session row. After 5 wrong tries in a row for one username (ghost too), the next try → 429 "Too many attempts. Try again in a few minutes.", even with the right password, and no session row.
- Test reference and command, or manual steps: `test_wrong_password_rejected`, `test_unknown_username_rejected_with_same_message`, `test_repeated_wrong_logins_block_username_for_3_minutes`, `test_unknown_username_is_blocked_the_same_way`
- Actual result: passed (2026-11-18, 34 passed).
- Correction and rerun, if needed: none needed. Check that the tests can fail: with the limit temporarily set to 6, 3 tests failed; restored → passed.

#### SL-B — Staff login: boundary / interaction
- Behaviour being checked: the time limits work at the exact moment, and the login limit doesn't affect anything else.
- Expected outcome, written before AI-generated test code: a session still works 7 h 59 min after login; at exactly 8 h → 401, and its row is deleted (other sessions untouched). A block still applies 2 min 59 s after the 5th wrong try (retrying doesn't make it longer); at exactly 3 min, admin / admin works again. 4 wrong + 1 correct + 4 wrong → no block, because a correct login resets the count. While admin is blocked, ghost still gets 401 (not 429), and an already logged-in admin token still works.
- Test reference and command, or manual steps: `test_expired_token_rejected_and_removed`, `test_repeated_wrong_logins_block_username_for_3_minutes`, `test_correct_login_resets_failed_count`, `test_block_does_not_affect_other_usernames_or_existing_sessions` (a fake clock replaces `utc_now()`, so no real waiting)
- Actual result: passed (2026-11-18, 34 passed).
- Correction and rerun, if needed: none needed. Check that the tests can fail: expiry `>=` changed to `>` → failed; count not reset after a correct login → failed; restored → passed.

#### SL-A — Staff login: access
- Behaviour being checked: staff-only endpoints need a valid token, and logging out ends the session.
- Expected outcome, written before AI-generated test code: `GET /staff/me` with no token, or a made-up token → 401, nothing changes. After `POST /staff/logout` → 200, the session row is deleted, and the same token → 401. Logging out again → still 200 (logout always succeeds).
- Test reference and command, or manual steps: `test_staff_endpoint_without_valid_token_rejected` (no header, made-up token), `test_token_rejected_after_logout`
- Actual result: passed (2026-11-18, 34 passed).
- Correction and rerun, if needed: none needed. Check that the tests can fail: logout temporarily not deleting the row → failed; restored → passed.

#### SL-M — Staff login: manual check in the browser
- Behaviour being checked: the real staff pages work for a person.
- Expected outcome, written before AI-generated test code: on /staff the fields start empty; wrong password or ghost → "Invalid username or password"; admin / admin → "Signed in as admin"; refresh → still signed in; Log out → login page (and it stays there after refresh); "← Customer menu" → the menu; a changed `geta.staffToken` in Local Storage → back to login after refresh; 5 wrong tries → "Too many attempts. Try again in a few minutes.", even with the right password, while another username still works.
- Test reference and command, or manual steps: Terminal 1: `cd backend`, `.venv\Scripts\Activate.ps1`, `uvicorn app.main:app --reload`. Terminal 2: `cd frontend`, `npm run dev`. Open http://localhost:5173/staff and try each step.
- Actual result: 2026-11-18, localhost: every step behaved as expected (ghost, then admin, were blocked after 5 tries). The unblock after 3 minutes was only checked by the automated test.
- Correction and rerun, if needed: none needed.

### Order history

Setup for every automated check: a fresh test database with the menu and the test account admin / admin; orders are placed through `POST /orders` and `/orders/{token}/pay` at times set by a fake `utc_now()`. PREPARING, READY, COLLECTED and CANCELLED are set directly in the database, because the status changes (step 12) aren't built yet. Automated tests: `backend/tests/staff/test_staff_history.py`, run with `pytest -v` in backend/. These checks cover the history part of F2-B and F2-A; the queue part stays with those entries.

#### OH-N — Order history: normal case
- Behaviour being checked: a logged-in shop sees every order created on one Bangkok day, in any status, newest first.
- Expected outcome, written before AI-generated test code: with admin logged in, `GET /staff/orders?date=YYYY-MM-DD` returns every order whose business day is that date (paid orders: queue_date, the Bangkok date of paid_at; orders with no queue_date: the Bangkok date of created_at), in all 7 states (PENDING_PAYMENT, PAYMENT_FAILED, PAID, PREPARING, READY, COLLECTED, CANCELLED), newest first; each order has id, queue_date (null if not paid), queue_number (null if not paid), customer_name, status, total_baht, created_at, paid_at, ready_at, collected_at, cancelled_at and items (drink name, temperature, size, sweetness_percent, quantity, line_total_baht); `status=PAID` returns only PAID orders; with no date it uses today's Bangkok date.
- Test reference and command, or manual steps: `test_all_states_newest_first`, `test_order_fields_and_items`, `test_status_filter` (one run per state), `test_default_date_is_today_in_bangkok`. Also covers: a day with no orders → empty list (`test_empty_day_returns_empty_list`); Natt's paid order shows #1, 100 ฿, Latte · Iced × 1 50% (40 ฿) + Milk Tea · Iced · L × 2 25% (60 ฿), and a failed payment has no queue number and no paid_at.
- Actual result: passed (2026-11-21, 99 passed in total, 32 of them in `test_staff_history.py`; 1 warning: StarletteDeprecationWarning about httpx in the test client). Rerun 2026-11-23: 187 passed in total, 36 of them in `test_staff_history.py`; 1 warning (same).
- Correction and rerun, if needed: none needed. Rule changed 2026-11-23: paid orders now use queue_date; expected outcome updated after the change.  Since step 22, each order also has cancel_reason, refund_status and refunded_at (checked in RF-N, `test_history_lists_reason_and_refund`).

#### OH-R — Order history: rejected action
- Behaviour being checked: invalid filters are refused, and the history never shows customer tokens or changes data.
- Expected outcome, written before AI-generated test code: an invalid date format or an unknown status → 400; no response contains `customer_token`; calling the endpoint changes nothing in the database.
- Test reference and command, or manual steps: `test_invalid_date_or_status_400_and_nothing_changes` (12 cases: 21-11-2026, 2026/11/21, 20261121, 2026-11-31, 2026-13-01, 2026-1-5, empty, "today"; statuses DONE, paid, empty, UNKNOWN; orders and order_items unchanged after each), `test_customer_token_never_in_response` (no `customer_token` key and no order's token value in any response), `test_history_changes_nothing` (every orders and order_items row the same before and after).
- Actual result: passed (2026-11-21, 99 passed).
- Correction and rerun, if needed: none needed. Check that the tests can fail: `customer_token` temporarily added to the SELECT → 2 tests failed; restored → passed.

#### OH-B — Order history: boundary / interaction
- Behaviour being checked: an order belongs to its business day: queue_date for paid orders (the same day as its queue number), otherwise the Bangkok day it was created on (timestamps are stored in UTC).
- Expected outcome, written before AI-generated test code: an unpaid order created at 2026-11-20T17:30Z belongs to 21 Nov (Bangkok) and one created at 2026-11-20T16:59Z belongs to 20 Nov; an order created at 23:59:50 and paid at 00:00:10 Bangkok time gets queue #1 of the new day and is listed on the new day, not the previous one; an unpaid or PAYMENT_FAILED order created at 23:59:50 stays on the day it was created; status=PAID follows the same rule; orders from other days are not listed.
- Test reference and command, or manual steps: `test_bangkok_midnight_boundary` (16:59Z and 17:00Z on 19 and 20 Nov, 17:30Z on 20 Nov, each listed only on its own Bangkok day), `test_default_date_is_today_in_bangkok`, `test_paid_across_midnight_listed_on_new_day`, `test_unpaid_order_stays_on_created_day`, `test_payment_failed_order_uses_created_day`, `test_status_filter_uses_business_day`; Bangkok date helpers in `backend/tests/core/test_shop_time.py`. Also covers: timestamps with microseconds (16:59:59.999999Z → 20 Nov, 17:00:00.000001Z → 21 Nov, `test_microsecond_timestamps_still_match_the_day`) and a leap day 2028-02-29 accepted with an empty list (`test_leap_day_accepted`). A fake clock replaces `utc_now()`, so no real waiting.
- Actual result: passed (2026-11-21, 99 passed). Rerun 2026-11-23: 187 passed; 1 warning (StarletteDeprecationWarning). Check that the new tests can fail: history filter temporarily switched back to created_at → 2 tests failed (`test_paid_across_midnight_listed_on_new_day`, `test_status_filter_uses_business_day`); filter temporarily changed to queue_date only (no created_at fallback) → 10 tests failed, including `test_unpaid_order_stays_on_created_day` and `test_payment_failed_order_uses_created_day`; restored → passed.
- Correction and rerun, if needed: none needed. Check that the tests can fail: Bangkok shift temporarily changed from +7 hours to +0 hours → 3 tests failed; restored → passed. Rule changed 2026-11-23: paid orders now use queue_date; expected outcome updated after the change.

#### OH-A — Order history: access
- Behaviour being checked: only a logged-in shop account can read the history.
- Expected outcome, written before AI-generated test code: `GET /staff/orders` with no token, with a customer's order token, or with an expired session → 401.
- Test reference and command, or manual steps: `test_no_token_401_and_nothing_changes`, `test_customer_token_401_and_nothing_changes`, `test_expired_session_401`, `test_logged_out_token_401`. Also covers: orders unchanged after each 401; a session still works 1 second before 8 hours and gets 401 at exactly 8 hours; after Log out the old token → 401.
- Actual result: passed (2026-11-21, 99 passed).
- Correction and rerun, if needed: none needed.

#### OH-M — Order history: manual check in the browser
- Behaviour being checked: the history page works for a person on a laptop and a phone.
- Expected outcome, written before AI-generated test code: /staff/history while logged out → login page; admin / admin → the Order history page with "Signed in as admin"; today's orders newest first, including a failed payment (no queue number, "PAYMENT FAILED"), with drinks, options, sweetness, total and times in Bangkok time; the status filter narrows the list; a day with no orders → "No orders on this day"; backend stopped → an error message with "Try again"; a cleared or changed `geta.staffToken` in Local Storage → login page on the next load; at 768 px and wider a table, narrower one card per order, and the header wraps; "Queue" opens /staff; no status buttons on the page.
- Test reference and command, or manual steps: Terminal 1: `cd backend`, activate `.venv`, `python seed.py`, `uvicorn app.main:app --reload`. Terminal 2: `cd frontend`, `npm run dev`. At http://localhost:5173 place one order with "Simulate payment success" and one with "Simulate payment failure", then open http://localhost:5173/staff/history and try each step; for phone width use the browser's device mode or a phone on the same Wi-Fi.
- Actual result: desktop checked in the browser (2026-11-23): the /staff/history page showed the table with date and status filters, "2 orders", status badges, items with options and sweetness, totals, "—" for missing queue number / paid time, "Created 20:31" in Bangkok time, and the footnote. Phone layout and the rest of the expected outcome checked in the browser (2026-11-30, by Natthakul): behaved as described.
- Correction and rerun, if needed: none needed. Since step 22 the page has one button: "Mark refunded", only on a cancelled order whose refund is pending; it records the refund and never changes the order's status (checked in RF-M). The expected outcome's "no status buttons" still holds.

### Multiple active orders

Setup for every check: Terminal 1: `cd backend`, activate `.venv`, `python seed.py`, `uvicorn app.main:app --reload`. Terminal 2: `cd frontend`, `npm run dev`. Open http://localhost:5173 in a phone-sized window; staff actions at http://localhost:5173/staff in another browser. The frontend has no test runner, so these checks are manual. Automated checks run for step 21 (2026-11-24): `npm run lint` (0 warnings) and `npm run build` pass; `pytest -v` → 259 passed before and after (backend unchanged).

#### MO-N — Multiple orders: normal case
- Behaviour being checked: a customer with several orders in one browser can find and open every active one.
- Expected outcome, written after the step 21 code, before the manual check: after paying order A and then order B, the menu shows "View active orders (2)", which opens "Your orders" (/orders) with B then A, each with its queue number, short status and drink names; tapping a row opens that order's status page; B's page says "1 order ahead of you — your order #<A's queue number>" and shows no list of other orders; "← Back to menu" on a status page returns to the menu and the order is still counted and listed.
- Test reference and command, or manual steps: place and pay A, then B; check the menu button and /orders; open each row; read the orders-ahead text on B; press "← Back to menu" and check the count.
- Actual result: passed in the browser (2026-11-30, Waranyu with Natthakul, phone + laptop, fresh database from `python seed.py`, one session together with the MO checks): after paying A and then B the menu showed "View active orders (2)", which opened "Your orders" with B then A, each with its queue number, short status and drink names; each row opened its order; B's page said "1 order ahead of you — your order #<A>" with no list of other orders; "← Back to menu" returned to the menu with the orders still counted and listed.
- Correction and rerun, if needed: none needed.

#### MO-R — Multiple orders: rejected action
- Behaviour being checked: finished or unknown orders leave the list, and nothing else removes one.
- Expected outcome, written after the step 21 code, before the manual check: an order that becomes COLLECTED, or CANCELLED with no refund pending (seen on its page, or on /orders or the menu within 30 s), or whose token the server answers with 404 is removed from the list and the menu count drops; a CANCELLED order with a refund pending leaves "View active orders" (the count drops) but stays saved as a "Refund pending" notice on the menu until staff press Mark refunded (see RF-M); "Start a new order" on a failed payment removes only that order; going back to the menu, a network error or a stopped backend never removes an order (rows show "Couldn't load right now" and fill in again once the backend is back). Changed 2026-11-30, after step 22, before the MO manual checks were run: the original outcome was "an order that becomes COLLECTED or CANCELLED … is removed from the list"; a cancelled order with a pending refund now stays saved so the menu can show it. Decided by Waranyu Chunhachatcharachai 6681376
- Test reference and command, or manual steps: with /orders open, staff Start → Done → Collected on one order and "Can't make" on another; change one token inside `geta.orders` in DevTools → Local Storage and reload; press "Start a new order" on a failed payment; stop the backend, reload /orders, restart it.
- Actual result: passed in the browser (2026-11-30, Waranyu with Natthakul, phone + laptop, fresh database from `python seed.py`, one session together with the MO checks), against the expected outcome as changed on 2026-11-30: after Start → Done → Collected the order left /orders within 30 s and the menu count dropped; after Can't make the order left "View active orders" and stayed as the "Refund pending" notice on the menu, which disappeared after Mark refunded (see RF-M); an order whose token was changed in `geta.orders` was removed on reload; "Start a new order" on a failed payment removed only that order; going back to the menu removed nothing; with the backend stopped, /orders showed "Couldn't load right now" and removed nothing, and the rows filled in again after a restart. A 404 while paying was checked separately in Pakawun's entry ("404 while paying", 2026-11-25) and not repeated here.
- Correction and rerun, if needed: none needed.

#### MO-B — Multiple orders: boundary / interaction
- Behaviour being checked: one order, no orders, unpaid orders, the limits, and an order saved before step 21.
- Expected outcome, written after the step 21 code, before the manual check: with exactly one active order the button reads "View active orders (1)" and still opens the list; with none the button is hidden and /orders shows "No active orders" with a link to the menu; unpaid orders (PENDING_PAYMENT, PAYMENT_FAILED) stay listed as "Not paid yet"; at most 10 orders are kept (the newest) and entries older than 24 h are dropped; an order saved under the old single key `geta.orderToken` appears in the list once and the old key is removed; a page refresh keeps the list; in a private window ordering and paying still work.
- Test reference and command, or manual steps: one paid order → press the button; finish every order → check the menu and /orders; pay one order with "Simulate payment failure"; in DevTools delete `geta.orders`, set `geta.orderToken` to an active order's token and reload the menu; refresh each page; repeat an order in a private window.
- Actual result: passed in the browser (2026-11-30, Waranyu with Natthakul, phone + laptop, fresh database from `python seed.py`, one session together with the MO checks): with no orders there was no button and /orders showed "No active orders" with a link to the menu; with one paid order the button read "View active orders (1)" and opened the list; an unpaid order (Cancel on the mock payment screen) and a failed payment were listed as "Not paid yet"; an order saved under `geta.orderToken` appeared once and the old key was removed; a refresh kept the list; ordering and paying in a private window worked. Not checked by hand: the cap of 10 orders and the 24 h rule (only the storage script below). Storage rules only (newest first, cap of 10, 24 h, old key moved and removed, broken JSON, blocked storage): 10 of 10 checks passed in a throwaway Node script with a fake localStorage on `orderStorage.js` (2026-11-24; script not kept in the repo).
- Correction and rerun, if needed: none needed.

#### MO-A — Multiple orders: access
- Behaviour being checked: no login is needed, and a browser lists only the orders it placed.
- Expected outcome, written after the step 21 code, before the manual check: the menu, /orders and every status page work without a login; another browser that placed no orders shows no "View active orders" button and "No active orders" on /orders, even while the first browser has active orders; opening an order's link (/order/<token>) in another browser shows that order but does not add it to that browser's list.
- Test reference and command, or manual steps: place an order in browser 1; open the menu and /orders in browser 2; paste browser 1's order link into browser 2, then check browser 2's menu and /orders.
- Actual result: passed in the browser (2026-11-30, Waranyu with Natthakul, phone + laptop, fresh database from `python seed.py`, one session together with the MO checks): the menu, /orders and every status page worked without a login; a private window that had placed no orders showed no "View active orders" button and "No active orders" while the phone had active orders; the phone's order link opened that order in the private window but did not add it to that window's list.
- Correction and rerun, if needed: none needed.

#### MO-M — Multiple orders: manual check in the browser
- Behaviour being checked: the new controls work for a person on a phone and with a keyboard.
- Expected outcome, written after the step 21 code, before the manual check: at phone width "← Back to menu" is at the top of the queue (paid, making, ready), payment failed, collected, cancelled and not-found screens, is easy to tap (at least 44 px) and works with Tab + Enter; it is not on the dark mock payment screen (its existing "Cancel" goes to the menu and the order stays "Not paid yet"); the menu button and the /orders rows look like the other customer pages and nothing scrolls sideways.
- Test reference and command, or manual steps: browser device mode or a phone on the same Wi-Fi; go through each status screen and use the keyboard on one of them.
- Actual result: passed in the browser (2026-11-30, Waranyu with Natthakul, phone + laptop, fresh database from `python seed.py`, one session together with the MO checks): at phone width "← Back to menu" was at the top of the paid, making, ready, payment failed, collected, cancelled and not-found screens, at least 44 px tall, and worked with Tab + Enter; it was not on the dark mock payment screen, whose "Cancel" went to the menu with the order "Not paid yet"; nothing scrolled sideways. Not a separate step in this session: whether the menu button and the /orders rows look like the other customer pages.
- Correction and rerun, if needed: none needed.

### Sold-out switch

Setup for every automated check: a fresh test database with the menu and the test account admin / admin; orders are placed through `POST /orders` and `/orders/{token}/pay` at times set by a fake `utc_now()`. Latte has two variants (Hot 35 ฿, Iced 40 ฿); Natt's order is Latte · Iced × 1 + Milk Tea · Iced · L × 2 = 100 ฿. Automated tests: `backend/tests/staff/test_sold_out.py`, run with `pytest -v` in backend/.

#### SO-N — Sold-out switch: normal case
- Behaviour being checked: staff switch a whole drink off and on again, and customers see it.
- Expected outcome, written before AI-generated test code: with admin logged in, `PATCH /staff/menu/latte` with {"available": false} → 200 {"id": "latte", "name": "Latte", "available": false, "paid_orders_affected": 0}; both Latte variants are stored with available = 0 and no other drink's variants change; `GET /staff/menu` and `GET /menu` still list all 45 drinks, Latte with available false and both its variants available false, prices unchanged; `PATCH` with {"available": true} → both variants back to 1, and Natt's order is then created (201, 100 ฿) and paid (PAID with a queue number).
- Test reference and command, or manual steps: `cd backend && pytest -v tests/staff/test_sold_out.py`: `test_switch_off_sets_every_variant_of_the_drink_and_nothing_else` (200 with the exact body, both Latte variants 0, every other variant and every price unchanged), `test_menus_still_list_a_sold_out_drink_with_available_false` (`GET /menu` and `GET /staff/menu`: 45 drinks, Latte and both its variants available false, prices 35 and 40), `test_switch_back_on_allows_ordering_and_paying_again` (both variants back to 1; Natt's order 201 with 100 ฿, then PAID with queue #1).
- Actual result: passed (2026-11-30, 3 tests; 34 passed in `test_sold_out.py`, 354 in total; 1 warning: StarletteDeprecationWarning about httpx in the test client).
- Correction and rerun, if needed: none needed.

#### SO-R — Sold-out switch: rejected action
- Behaviour being checked: the server refuses to take an order or a payment for a sold-out drink, before anything is stored or paid.
- Expected outcome, written before AI-generated test code: with Latte sold out, `POST /orders` with Natt's order → 409 {"detail": "items[0]: Latte is sold out"}; with Latte as the second item → "items[1]: Latte is sold out"; orders and order_items row counts unchanged. An order created while Latte was available (PENDING_PAYMENT, and separately PAYMENT_FAILED), then Latte switched off: `POST /orders/{token}/pay` with "success" or "failure" → 409 with the same kind of detail; the order row is unchanged (same status, queue_number, queue_date and paid_at all null) and no other order changes. An unknown variant (99999) still → 400 "Unknown or unavailable menu variant" (unchanged); an unknown drink, `PATCH /staff/menu/ghost-drink` with a valid body → 404 {"detail": "Drink not found"}, no variant changes.
- Test reference and command, or manual steps: `cd backend && pytest -v tests/staff/test_sold_out.py`: `test_order_with_sold_out_drink_409_and_nothing_stored` (Latte first → "items[0]: Latte is sold out", Latte second → "items[1]: …"; no order or order item stored), `test_paying_after_drink_went_sold_out_409_and_order_unchanged` (PENDING_PAYMENT and PAYMENT_FAILED × "success" and "failure": 409, every order row unchanged, status, queue_number, queue_date and paid_at as before; an order without Latte can still be paid), `test_paying_names_the_position_of_the_sold_out_drink`, `test_unknown_variant_still_400_and_checked_before_sold_out` (99999 → 400 "Unknown or unavailable menu variant"), `test_unknown_drink_404_and_nothing_changes` ("ghost-drink" → 404 "Drink not found", no variant changes).
- Actual result: passed (2026-11-30, 9 tests; 354 in total). Check that the tests can fail (2026-11-30): sold-out check in `create_order` switched off → 4 failed (`test_switch_back_on_allows_ordering_and_paying_again`, both `test_order_with_sold_out_drink_409_and_nothing_stored` cases, `test_one_variant_off_in_the_database`); sold-out check in `pay_order` switched off → 5 failed (the 4 `test_paying_after_drink_went_sold_out_409_and_order_unchanged` cases and `test_paying_names_the_position_of_the_sold_out_drink`); restored → 34 passed.
- Correction and rerun, if needed: none needed.

#### SO-B — Sold-out switch: boundary / interaction
- Behaviour being checked: repeated or invalid switch requests, and orders that were already paid.
- Expected outcome, written before AI-generated test code: switching Latte off twice → 200 both times with the same stored state; an invalid body → 400 with {"detail": "<where>: <reason>"}: missing "available" → "available: is required"; 1, 0, "true", "false" or null → "available: must be true or false"; a body that is not a JSON object → "request body must be a JSON object"; variants unchanged after each. Orders already PAID, PREPARING or READY that contain Latte are not changed by switching it off (same status, queue number and total), stay in the queue and can still be moved with Start / Done / Collected; paying an already PAID order again still returns 200 with nothing changed (no 409). `paid_orders_affected`: with 2 PAID or PREPARING orders today containing Latte, plus 1 READY order with Latte, 1 PAID order with Latte from yesterday (Bangkok date) and 1 PAID order without Latte → 2. A drink with only one variant set to 0 directly in the database is listed in `GET /menu` with available true and that variant available false; ordering that variant → 409 "items[0]: Latte is sold out".
- Test reference and command, or manual steps: `cd backend && pytest -v tests/staff/test_sold_out.py`: `test_switching_off_twice_is_fine` (same response and stored state), `test_invalid_body_400_and_nothing_changes` (10 cases: {}, a misspelled key, 1, 0, "true", "false", null, a list, a bare false, broken JSON; exact detail text; variants unchanged), `test_paid_orders_are_not_changed_and_can_still_move` (PAID, PREPARING and READY Latte orders unchanged, still in the queue, then Start / Done / Collected work), `test_paying_an_already_paid_order_again_still_200`, `test_paid_orders_affected_counts_todays_paid_and_preparing_with_the_drink` (→ 2, with a READY, a yesterday, a non-Latte and an unpaid order also present), `test_one_variant_off_in_the_database` (Latte still available, that variant false; ordering it → 409 "items[0]: Latte is sold out").
- Actual result: passed (2026-11-30, 15 tests; 354 in total).
- Correction and rerun, if needed: none needed.

#### SO-A — Sold-out switch: access
- Behaviour being checked: only a logged-in shop account can see or change availability; customers need no login to see it.
- Expected outcome, written before AI-generated test code: `GET /staff/menu` and `PATCH /staff/menu/latte` with no token, a made-up token, a customer's order token, an expired session (exactly 8 h) or a logged-out token → 401, and no variant changes; `GET /menu` with no login → 200 with the `available` fields.
- Test reference and command, or manual steps: `cd backend && pytest -v tests/staff/test_sold_out.py`: `test_staff_menu_needs_login` (no token, a made-up token, a customer's order token, an expired session at exactly 8 h, a logged-out token → 401 for `GET /staff/menu` and `PATCH /staff/menu/latte`, variants unchanged), `test_expired_session_works_one_second_before_8_hours`, `test_public_menu_needs_no_login`.
- Actual result: passed (2026-11-30, 7 tests; 354 in total).
- Correction and rerun, if needed: none needed.

#### SO-M — Sold-out switch: manual check in the browser
- Behaviour being checked: staff and customers can use the switch and see its effect in the real pages.
- Expected outcome, written before AI-generated test code: /staff/menu while logged out → login page; admin / admin → the Menu page with every drink grouped by category, each with a switch, and the search box narrows the list by name; switching Latte off shows "Sold out"; the Queue and Order history pages have a "Menu" link and the Menu page links back; after a reload the customer menu shows Latte greyed with "Sold out" and tapping it does nothing; a Latte already in the cart → "Place order" shows "items[0]: Latte is sold out"; an unpaid Latte order's payment screen shows the same message and the order stays "Not paid yet"; with a paid Latte order today, switching Latte off warns "1 paid order today contains Latte"; switching it back on → ordering and paying work again; at phone width nothing scrolls sideways.
- Test reference and command, or manual steps: in the browser on /staff/menu, the customer menu, the Queue and Order history pages, and at phone width, following the expected outcome above.
- Actual result: passed in the browser (2026-11-30, checked by Natthakul): every part of the expected outcome behaved as described.
- Correction and rerun, if needed: none needed.

### Cancel reason and refund status

Setup for every automated check: a fresh test database with the menu and the test account admin / admin; orders are placed through `POST /orders` and `/orders/{token}/pay` at times set by a fake `utc_now()`. Natt's order is Latte · Iced × 1 + Milk Tea · Iced · L × 2 = 100 ฿, paid at 2026-11-30T03:00:00Z (10:00 Bangkok) as #1. PREPARING and READY are reached with the real Start and Done. Automated tests: `backend/tests/staff/test_refund.py`, run with `pytest -v` in backend/.

#### RF-N — Refund status: normal case
- Behaviour being checked: "Can't make" records why the order was cancelled and that money is owed, and staff can record the refund.
- Expected outcome, written before AI-generated test code: with admin logged in, `POST /staff/orders/{id}/cancel` with {"reason": "SOLD_OUT"} on Natt's PAID order at 03:05Z → 200 with status CANCELLED, cancelled_at 03:05Z, cancel_reason "SOLD_OUT", refund_status "PENDING", refunded_at null; the same works with "SHOP_CLOSING" and "OTHER", and from PREPARING. Total (100 ฿), queue number and paid_at are unchanged. `GET /orders/{token}` → status CANCELLED, cancel_reason "SOLD_OUT", refund_status "PENDING"; the customer's screen shows "Sorry, we can't make this order", "Reason: a drink is sold out" ("the shop is closing" / "other reason") and "Refund pending · 100 ฿". `POST /staff/orders/{id}/refund` at 03:20Z → 200 with refund_status "REFUNDED", refunded_at 03:20Z, status still CANCELLED; the customer's screen then shows "Refunded · 100 ฿"; the order history lists the order with cancel_reason, refund_status and refunded_at.
- Test reference and command, or manual steps: `cd backend && pytest -v tests/staff/test_refund.py`: `test_cant_make_records_reason_and_pending_refund` (SOLD_OUT, SHOP_CLOSING, OTHER: status, cancelled_at 03:05Z, reason, PENDING and refunded_at null, in the response and the row), `test_cant_make_from_preparing_records_reason`, `test_cancel_keeps_total_queue_number_and_paid_at`, `test_customer_sees_reason_and_refund_status` (`GET /orders/{token}`), `test_mark_refunded_sets_refunded_and_time` (REFUNDED, refunded_at 03:20Z, still CANCELLED; the customer's order shows REFUNDED), `test_history_lists_reason_and_refund`. The customer's screen texts are checked in RF-M.
- Actual result: passed (2026-11-30, 8 tests; 61 passed in `test_refund.py`, 354 in total; 1 warning: StarletteDeprecationWarning about httpx in the test client). Screen texts: see RF-M.
- Correction and rerun, if needed: none needed.

#### RF-R — Refund status: rejected action
- Behaviour being checked: "Can't make" without a valid reason, and "Mark refunded" on an order that is not waiting for a refund, are refused with nothing changed.
- Expected outcome, written before AI-generated test code: `POST /staff/orders/{id}/cancel` on a PAID order with no body, {} → 400 {"detail": "reason: is required"}; with "sold_out", "REFUNDED", "", null or 1 → 400 {"detail": "reason: must be SOLD_OUT, SHOP_CLOSING or OTHER"}; a body that is not a JSON object → 400 {"detail": "request body must be a JSON object"}; after each, the order row is unchanged (status PAID, cancelled_at, cancel_reason and refunded_at null, refund_status "NONE"). "Can't make" with a valid reason on a READY order → 409, unchanged (existing rule). `POST /staff/orders/{id}/refund` on an order that is PENDING_PAYMENT, PAYMENT_FAILED, PAID, PREPARING, READY or COLLECTED → 409 {"detail": "Can't refund an order whose refund status is NONE"}; on an already REFUNDED order → 409 "… is REFUNDED", refunded_at keeps its first value; an order id that doesn't exist (99999) → 404 {"detail": "Order not found"} for both endpoints (cancel with a valid reason). Orders row count and every other order unchanged after each rejection.
- Test reference and command, or manual steps: `test_refund.py`: `test_cancel_without_valid_reason_400_and_nothing_changes` (10 cases: no body, {}, "sold_out", "REFUNDED", "", null, 1, [], "SOLD_OUT" as the whole body, a body that is not JSON; exact detail text; every row unchanged and the order still PAID with refund NONE), `test_cant_make_ready_with_reason_still_409`, `test_refund_when_not_pending_409` (PENDING_PAYMENT, PAYMENT_FAILED, PAID, PREPARING, READY, COLLECTED), `test_refund_twice_409_keeps_first_refunded_at`, `test_unknown_order_404_and_nothing_changes` (cancel with a valid reason, refund).
- Actual result: passed (2026-11-30, 20 tests; 354 in total). Check that the tests can fail (2026-11-30): refund UPDATE without `AND refund_status = 'PENDING'` → 8 failed: the 6 `test_refund_when_not_pending_409` cases (the database CHECK refused the change, but with an error instead of 409), `test_refund_twice_409_keeps_first_refunded_at` and `test_two_tabs_mark_refunded_at_the_same_moment` (RF-B); missing-body check removed → 1 failed (`test_cancel_without_valid_reason_400_and_nothing_changes[no-body]`); restored → 61 passed.
- Correction and rerun, if needed: none needed.

#### RF-B — Refund status: boundary / interaction
- Behaviour being checked: two staff tabs at once, how a refund interacts with the other status buttons, and a database created before this step.
- Expected outcome, written before AI-generated test code: two threads press "Mark refunded" on the same PENDING order at the same moment → exactly one 200 and one 409, one refunded_at stored; two threads press "Can't make" on the same PAID order at the same moment with different reasons → one 200 and one 409, and the stored cancel_reason is the winner's. A CANCELLED order with refund PENDING or REFUNDED never appears in the queue, and Start, Done, Collected and Can't make on it → 409, unchanged. The database rejects cancel_reason "BROKEN" and refund_status "BOGUS" (integrity error). Existing database: a `geta.db` made with the old schema (orders without the three columns) holding one PAID and one CANCELLED order → after the app starts (and again after `python seed.py`) the columns exist, both orders are kept with every old value unchanged, the PAID order has cancel_reason null and refund_status "NONE", and the old CANCELLED order has cancel_reason null and refund_status "PENDING" (it was paid, and nothing recorded a refund); the customer sees "Refund pending" with no reason line; seeding again keeps cancel_reason, refund_status and refunded_at of every order.
- Test reference and command, or manual steps: `test_refund.py`: `test_two_tabs_mark_refunded_at_the_same_moment`, `test_two_tabs_cant_make_at_the_same_moment_with_different_reasons` (threads released together: one 200, one 409, the winner's reason stored), `test_cancelled_order_not_in_queue_and_buttons_409` (refund PENDING and REFUNDED × Start, Done, Collected, Can't make), `test_db_rejects_bad_reason_and_refund_status` (BROKEN, BOGUS, a reason or a refund on a PAID order, REFUNDED without refunded_at, refunded_at without REFUNDED), `test_old_database_gains_columns_when_the_app_starts`, `test_old_database_gains_columns_when_seeded_and_seeding_again_keeps_them` (a frozen copy of the old orders table with one PAID and one CANCELLED order), `test_reseeding_keeps_refund_fields`, `test_fresh_and_upgraded_databases_have_the_same_columns`. "The customer sees 'Refund pending' with no reason line": the server part (cancel_reason null, PENDING) is in the app-start test; the screen is checked in RF-M.
- Actual result: passed (2026-11-30, 20 tests; 354 in total). Check that the tests can fail (2026-11-30): upgrade without the update that sets old cancelled orders to PENDING → 2 failed (both `test_old_database_*` tests); refund UPDATE without its PENDING condition → `test_two_tabs_mark_refunded_at_the_same_moment` failed (see RF-R); restored → 61 passed.
- Correction and rerun, if needed: none needed.

#### RF-A — Refund status: access
- Behaviour being checked: only a logged-in shop account can cancel with a reason or mark a refund; a customer sees only their own order's reason and refund status.
- Expected outcome, written before AI-generated test code: `POST /staff/orders/{id}/cancel` (valid reason) and `POST /staff/orders/{id}/refund` with no token, a made-up token, a customer's order token, an expired session (exactly 8 h) or a logged-out token → 401, and the order row is unchanged. `GET /orders/{token}` with no login → 200 with cancel_reason and refund_status of that order only; another customer's token returns their own order (refund_status "NONE"), never Natt's; no staff response contains `customer_token`.
- Test reference and command, or manual steps: `test_refund.py`: `test_cancel_and_refund_need_staff_login` (cancel and refund × no token, a made-up token, a customer's order token, an expired session at exactly 8 h, a logged-out token → 401, every row unchanged), `test_no_token_401_before_the_body_is_checked`, `test_customer_sees_only_own_order_refund_fields`, `test_staff_responses_never_contain_customer_token` (cancel and refund responses; the history is covered by OH-R).
- Actual result: passed (2026-11-30, 13 tests; 354 in total).
- Correction and rerun, if needed: none needed.

#### RF-M — Refund status: manual check in the browser
- Behaviour being checked: staff and the customer can use and see the reason and refund status on a laptop and a phone.
- Expected outcome, written before AI-generated test code: on the phone, Natt pays the 100 ฿ order; on the laptop at /staff, "Can't make" asks for a reason ("A drink is sold out", "The shop is closing", "Other reason") with a way to back out; backing out changes nothing; choosing "A drink is sold out" removes the card from the queue; within 5 s the phone shows "Sorry, we can't make this order", "Reason: a drink is sold out" and "Refund pending · 100 ฿"; back on the phone's menu, a "Refund pending · Order #n · 100 ฿" notice appears above "View active orders" (the cancelled order is no longer counted there), and tapping it opens the order with the reason; /staff/history shows the order CANCELLED with "Sold out · Refund pending" and a "Mark refunded" button (only on orders whose refund is pending); pressing it shows "Refunded" with the Bangkok time and the button disappears; within 30 s the menu notice disappears (no "Refunded" message on the menu); reopening the order link on the phone shows "Refunded · 100 ฿"; pressing "Mark refunded" in two tabs → the second shows "already changed"; at phone width nothing scrolls sideways.
- Test reference and command, or manual steps: Terminal 1: `cd backend`, activate `.venv`, `rm geta.db`, `python seed.py`, `uvicorn app.main:app --reload`. Terminal 2: `cd frontend`, `npm run dev`; the phone opens the Network address Vite prints. Pay Natt's 100 ฿ order on the phone; at /staff press Can't make (Back, Esc and Tab first, then "A drink is sold out"); watch the phone's order page and menu; Mark refunded at /staff/history in two tabs; watch the menu and reopen the order link; Start then Can't make with "The shop is closing" on a second order; phone width in the browser's device mode. Run in the same session as MO-N, MO-R, MO-B, MO-A and MO-M.
- Actual result: passed in the browser (2026-11-30, Waranyu with Natthakul, phone + laptop, fresh database from `python seed.py`, one session together with the MO checks): Can't make showed the three reasons and Back; Back and Esc changed nothing and Tab stayed in the dialog; "A drink is sold out" removed the card; within 5 s the phone showed "Sorry, we can't make this order", "Reason: a drink is sold out" and "Refund pending · 100 ฿"; the menu showed the "Refund pending · Order #n · 100 ฿" notice above "View active orders" (the order no longer counted), and tapping it opened the order with the reason; /staff/history showed "Sold out · Refund pending" with "Mark refunded" on that order only; pressing it showed "Refunded" with the Bangkok time and the button disappeared; the second tab showed "already changed"; the menu notice disappeared within 30 s with no "Refunded" message; reopening the link showed "Refunded · 100 ฿"; Can't make from PREPARING with "The shop is closing" showed "Reason: the shop is closing"; at phone width nothing scrolled sideways, including /staff/history.
- Correction and rerun, if needed: none needed.

## Member contributions
### Chaiyanun
- My technical contribution:
  - Staff login: `POST /staff/login`, `/staff/logout`, `GET /staff/me`, a reusable `require_staff` check for staff-only endpoints, 8-hour sessions, and a login attempt limit; 11 backend tests (SL-N, SL-R, SL-B, SL-A); the staff login page and a placeholder staff home.
  - Staff queue (step 11): `GET /staff/queue`, staff only: PAID, PREPARING and READY orders from all days, oldest payment first, without `customer_token`; 15 backend tests. Code and tests written by the AI from my approved plan.
  - Queue page (step 13): `/staff` in three columns (To make, Making, Ready for pickup) with Start, Done, Collected and Can't make; refreshes every 5 s. Code written by the AI from my approved plan.
- References:
  - Staff login: `backend/app/auth.py`, `backend/tests/test_auth.py`, `frontend/src/staffApi.js`, `frontend/src/Staff*.jsx`; commits b0d1dcb, 0f4a861, fb3ce94. Built on Earth's `security.py`, staff tables and test account (not changed by me).
  - Staff queue: `backend/app/staff_queue.py`, `backend/tests/test_staff_queue.py`, 2 lines in `main.py`; commits 5b723e5, bd051fb (real-button tests). Built on Pakawun's `orders.py` (not changed by me).
  - Queue page: `frontend/src/StaffHome.jsx`, `fetchQueue` and `changeStatus` in `staffApi.js`; commit bd051fb; uses Waranyu's step 12 endpoints. Also a one-line fix in Pakawun's `OrderStatus.jsx` (the current step had no ✓).
- What I inspected:
  - Staff login: the AI's plan before any code; the real `pytest` output after each step; deliberate breaks that showed the tests fail when the code is wrong; the pages in my own browser (SL-M). I questioned why blocking `ghost` didn't block `admin` (intended: the count is per username).
  - Staff queue: the plan and every diff; deliberate breaks (wrong sort: 3 failed; no `require_staff`: 4 failed; no PREPARING: 3 failed); a manual call on the running server. After step 12 was merged, I added 2 tests that use its real buttons instead of setting statuses directly.
  - Queue page: the plan and the diff; `npm run lint` and `npm run build` pass; every button, the two-tab case and Log out in my own browser.
- My decision and reason:
  - Staff login: added a login attempt limit (AI-suggested for deployment), because the login page is public and `admin` is easy to guess. I chose a 3-minute block instead of 5 so we can test it ourselves; per username rather than per device, because campus Wi-Fi shares IP addresses; and kept in memory, so there's no schema change in Earth's area. Code and tests went in one commit, so only tested code was committed. I regrouped my checks into the team's normal / rejected / boundary / access format to match Feature 1 and 2.
  - Staff queue: own file `staff_queue.py`, to avoid a conflict with Waranyu's step 12 in `staff_orders.py`; orders from all days, so a drink nobody picked up doesn't vanish at midnight while still READY.
  - Queue page: three columns instead of one list, so staff see new / making / ready at a glance; Can't make asks first because it can't be undone; copied the header instead of sharing it, so Natthakul's `StaffHistory.jsx` stays unchanged.
- Supporting evidence:
  - Staff login: SL-N, SL-R, SL-B, SL-A, SL-M; `pytest -v` → 34 passed (2026-11-18).
  - Staff queue: F2-N, F2-B, F2-A (queue parts); `pytest -v` → 158 passed (2026-11-21).
  - Queue page: F2-N, F2-B, F2-A (queue page parts), checked in the browser (2026-11-21).

### Natthakul Yikusung
- My technical contribution:
  - Repo setup: `.gitignore`; backend skeleton (FastAPI `GET /health`, `GET /menu`, SQLite connection and first schema, `seed.py`, password hashing, setup tests); Vite React frontend with Tailwind v4 that lists the menu from the API; project document templates (AGENTS.md, PLAN.md, EVIDENCE.md, PROJECT.md, README.md); CI for backend tests and frontend lint/build; a shared API base (`/api`) with a Vite proxy so the app works from other devices on the same Wi-Fi.
  - Order history (step 11): `GET /staff/orders`, staff only (`require_staff`): every order of one Bangkok day in any state, optional status filter, invalid date or status → 400, newest first, never returns `customer_token`, read-only; 32 backend tests at the time (OH-N, OH-R, OH-B, OH-A); the `/staff/history` page, styled from our design prototype, with a table on desktop, cards on phones, and any 401 back to the login page.
  - Business day (step 15): shared Bangkok time helpers in `core/shop_time.py`; the history lists a paid order on its queue_date and an unpaid one on the Bangkok date it was created, so the queue and the history agree across midnight.
  - Order input validation (step 16): every order and payment input rule in one place; any invalid input on the orders router → exactly 400 with {"detail": reason}; quantity and variant_id must be strict integers; the customer pages show the reason.
  - Files grouped by job (step 20): `core/`, `customer/`, `staff/` in the backend, its tests and the frontend; unused `App.jsx` removed; no behaviour change.
  - Sold-out switch (step 18, the "prevent" half of our answer to the 27 Nov checkpoint): `GET /staff/menu` and `PATCH /staff/menu/{drink_id}`, staff only, switch every size and temperature of a drink at once using the existing `menu_variants.available` flag (no schema change); the server refuses to create or pay for an order with a sold-out drink (409 naming the drink, nothing stored, no payment recorded); `GET /menu` returns sold-out drinks with `available: false`; the response counts today's paid orders that contain the drink (`paid_orders_affected`); the `/staff/menu` page with a switch per drink and a search box; the customer menu shows the drink greyed with "Sold out"; 34 backend tests (SO-N, SO-R, SO-B, SO-A).
  - Mascot (PR #18): the AI-generated Get A mascot, animated SVG artwork, in the customer menu header (peek-a-boo) and on the order status page (paid, making, ready, cancelled, payment failed and collected).
- References:
  - Repo setup: `.gitignore`; `backend/app/__init__.py`, `backend/app/main.py`, `backend/app/schema.sql`, `backend/app/core/db.py` (was `backend/app/db.py`), `backend/app/core/security.py` (was `backend/app/security.py`), `backend/data/menu.json`, `backend/pytest.ini`, `backend/requirements.txt`, `backend/seed.py`, `backend/tests/core/test_setup.py` (was `backend/tests/test_setup.py`); `frontend/.gitignore`, `frontend/.oxlintrc.json`, `frontend/README.md`, `frontend/index.html`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.js`, `frontend/public/favicon.svg`, `frontend/src/index.css`, `frontend/src/main.jsx`, `frontend/src/App.jsx` (removed in dccbe4a); `AGENTS.md`, `EVIDENCE.md`, `PLAN.md`, `PROJECT.md`, `README.md`; `.github/workflows/ci.yml`; `frontend/src/shared/apiBase.js` (was `frontend/src/apiBase.js`), `frontend/src/customer/orderApi.js` (was `frontend/src/orderApi.js`) (Pakawun's file), `frontend/src/staff/staffApi.js` (was `frontend/src/staffApi.js`) (Chaiyanun's file); commits 92ba0f1, f658590, a5c6257, dbb0be3, cfd01e8, dac626b, 5361277, db4ad73, 3535f94. The real menu, orders schema and admin test account that replaced my placeholder are Earth's (e1ad39c).
  - Order history: `backend/app/staff/history.py` (was `backend/app/staff_history.py`), `backend/tests/staff/test_staff_history.py` (was `backend/tests/test_staff_history.py`), `frontend/src/staff/StaffHistory.jsx` (was `frontend/src/StaffHistory.jsx`), `backend/app/main.py`, `frontend/index.html`, `fetchHistory` in `frontend/src/staff/staffApi.js` (was `frontend/src/staffApi.js`) (Chaiyanun's file), the `/staff/history` route in `frontend/src/staff/StaffApp.jsx` (was `frontend/src/StaffApp.jsx`) (Chaiyanun's file); `EVIDENCE.md`, `PLAN.md`, `README.md`; commits badb381, 806338c, d164b16. Built on Chaiyanun's `require_staff` and `staffFetch` (not changed by me).
  - Business day: `backend/app/core/shop_time.py` (was `backend/app/shop_time.py`), `backend/tests/core/test_shop_time.py` (was `backend/tests/test_shop_time.py`), `backend/app/staff/history.py` (was `backend/app/staff_history.py`), `backend/tests/staff/test_staff_history.py` (was `backend/tests/test_staff_history.py`); `EVIDENCE.md`, `PLAN.md`; commits 4bc572d, 088a6bd.
  - Validation: `backend/app/customer/validation.py` (was `backend/app/validation.py`), `backend/tests/customer/test_validation.py` (was `backend/tests/test_validation.py`), `backend/app/customer/orders.py` (was `backend/app/orders.py`) (Pakawun's file), `backend/tests/customer/test_orders.py` (was `backend/tests/test_orders.py`) (Pakawun's file), `frontend/src/customer/OrderPage.jsx` (was `frontend/src/OrderPage.jsx`) (Pakawun's file), `frontend/src/customer/OrderStatus.jsx` (was `frontend/src/OrderStatus.jsx`) (Pakawun's file), `frontend/src/customer/orderApi.js` (was `frontend/src/orderApi.js`) (Pakawun's file); `EVIDENCE.md`, `PLAN.md`; commit 2562bf2. Changed Pakawun's payment test in `test_orders.py` from 422 to 400; he reviewed the PR.
  - Files grouped by job: imports and paths in backend/app/, backend/tests/, frontend/src/ (no behaviour change); removed frontend/src/App.jsx; commit dccbe4a.
  - Sold-out switch: `backend/app/staff/menu.py` (new), `backend/app/core/availability.py`, `backend/app/customer/validation.py`, `backend/app/main.py` (`/menu`: Waranyu's part, per PR #17), the sold-out check on create and pay in `backend/app/customer/orders.py` (Pakawun's file) [INK: confirm he OK'd it], `backend/tests/staff/test_sold_out.py`, `backend/tests/core/test_setup.py`, `backend/tests/customer/test_validation.py`, `backend/tests/customer/test_orders.py` (Pakawun's file; comments only), `backend/tests/staff/test_staff_orders.py` (Waranyu's file; comments and a blank line only), `frontend/src/staff/StaffMenu.jsx`, `frontend/src/staff/menuApi.js`, `frontend/src/staff/StaffApp.jsx` (Chaiyanun's file), a "Menu" link in `frontend/src/staff/StaffHome.jsx` (Chaiyanun's file) and `frontend/src/staff/StaffHistory.jsx`, greyed drinks in `frontend/src/customer/OrderPage.jsx` (Pakawun's file); `EVIDENCE.md`, `PLAN.md`, `README.md`; commits fd97f55, 35dbc5f, e54984a, merged in PR #17 (2026-11-29).
  - Mascot: `frontend/src/shared/Mascot.jsx`, `frontend/src/shared/MascotPeek.jsx`, `frontend/src/shared/mascot.css`, `frontend/src/shared/Confetti.jsx`, `frontend/src/shared/DrinkCup.jsx`, `frontend/src/customer/OrderPage.jsx` (Pakawun's file), `frontend/src/customer/OrderStatus.jsx` (Pakawun's file); commits 3d7a257, 84193fb, merged in PR #18 (2026-11-29).
  - Step 22 changes in my files, approved by me: Waranyu's startup hook in `main.py`, the refund fields and "Mark refunded" in `staff/history.py` and `StaffHistory.jsx`, 3 keys in `test_staff_history.py`.
- What I inspected:
  - Order history: the AI's plan before any code, where it flagged that my brief didn't match the repo (test login is admin / admin; PLAN.md step 11 names `GET /staff/orders`; `require_staff` deletes an expired session row); the real `pytest -v` and `npm run lint && npm run build` output after each change; deliberate breaks that showed the tests fail when the code is wrong (Bangkok shift +7 h → +0 h: 3 failed; `customer_token` added to the SELECT: 2 failed). The page on a laptop (2026-11-23) and at phone width (2026-11-30) (OH-M).
  - Business day: found that the queue and the history used different days across midnight (an order created 23:59:50 and paid 00:00:10 got queue #1 of the new day but was listed on the previous day). Deliberate breaks: filter switched back to created_at → 2 failed; queue_date only, with no created_at fallback → 10 failed.
  - Validation: found that Pydantic's lax mode accepted quantity "2", 1.0 and true. Deliberate break: quantity "2" let through again → 2 failed. Checked a failed payment in the browser (F1-R, 2026-11-23).
  - Files grouped by job: `pytest -v` → 259 passed before and after; checked why the CSS bundle shrank (18.66 → 18.26 kB: only CSS for classes in the removed `App.jsx`).
  - Sold-out switch: wrote SO-N, SO-R, SO-B, SO-A and SO-M before any test code, then read the AI's plan before any code. Deliberate breaks: the check on create switched off → 4 failed; the check on pay switched off → 5 failed; restored → 34 passed. Went through SO-M myself in the browser.
- My decision and reason:
  - Order history: kept the PLAN.md path `GET /staff/orders` but put it in its own files, so it doesn't conflict with the teammate's queue code in `staff_orders.py`; used admin / admin instead of adding an account, so `staff.json` and `seed.py` stay unchanged; the read-only check compares database rows using a valid token, because the existing auth deletes expired sessions by design. Approved adding font weight 500 in `index.html` (shared with the customer pages) and a small created/finished-time line under the paid time.
  - Business day: a paid order is listed on its queue_date, so it appears on the same day as its queue number; an unpaid order has no queue_date, so it uses the Bangkok date it was created.
  - Validation: one place and one status code (400 with a reason) for every input error, so the customer pages can show one kind of message; scoped to the orders router, so staff login, queue, history and status endpoints stay unchanged.
  - Files grouped by job: each folder matches who owns it, so a change usually touches one folder; imports only, so the tests prove nothing changed.
  - Sold-out switch per drink, not per option: a missing ingredient stops every size and temperature of that drink together. Reused the `available` flag, so no schema change was needed. A sold-out drink → 409, while an unknown variant stays 400: 400 is for a bad request (the customer sent something wrong); a sold-out drink is a valid request that conflicts with the shop's current state, which can change back. Greyed with "Sold out" instead of hidden: customers can see the drink exists and is only out for now, instead of thinking it was removed from the menu. Orders already paid are not changed, only counted in a warning, because staff decide about them with Can't make (now with a reason and refund status, step 22).
- Supporting evidence:
  - Order history: OH-N, OH-R, OH-B, OH-A, OH-M; `pytest -v` → 99 passed (2026-11-21).
  - Business day: OH-N, OH-B; 187 passed (2026-11-23).
  - Validation: F1-R; 259 passed, 72 in `test_validation.py` (2026-11-23).
  - Sold-out switch: SO-N, SO-R, SO-B, SO-A, SO-M; `pytest` 354 passed on 2026-11-30 (34 in `test_sold_out.py`); `npm run lint` and `npm run build` pass.
  
### Pakawun
- My technical contribution:
  - Behaviour checks: the first F1, F2 and M1 entries in EVIDENCE.md.
  - Customer ordering and payment: `POST /orders`, `GET /orders/{token}`, `POST /orders/{token}/pay` (simulated payment, queue number on success, PAYMENT_FAILED on failure, a failed order can be paid again); 20 backend tests; the customer menu, drink details, order and pickup-name screens, the mock payment gateway and the order status page; app icons and web manifest.
  - Saved order token: the status page forgets an order the server answers with 404 or that is COLLECTED / CANCELLED; 6 backend tests that the token keeps working with no login and that unknown or near-miss tokens get 404.
  - Review of the customer pages after step 21: checked `OrderPage.jsx` and `OrderStatus.jsx` against the step 21 removal rules and the existing `ApiError` messages; fixed a 404 while paying.
- References:
  - Ordering and payment: `backend/app/customer/orders.py` (was `orders.py`), `backend/tests/customer/test_orders.py`, `frontend/src/customer/OrderPage.jsx`, `OrderStatus.jsx`, `frontend/public/` icons and manifest; commit e4e40be.
  - Saved order token: `OrderStatus.jsx` (commit 3ab88e2), `backend/tests/customer/test_customer_token.py` (commit 2e55274).
  - Behaviour checks: commit 22e06e6.
  - 404 while paying: `PaymentScreen` in `frontend/src/customer/OrderStatus.jsx`; commit [hash]. Built on Waranyu's step 21 `orderStorage.js` and `savedOrders.js` (not changed by me).
- What I inspected:
  - 404 while paying: the AI's review of the two customer pages, which found three issues: (1) a 404 while paying showed "Could not reach the server" and kept the order, against step 21's "only COLLECTED, CANCELLED or 404 remove one" (there since e4e40be); (2) a 404 during the 5 s refresh of an order already on screen is ignored; (3) a 500 on first load says "Cannot reach the server". I checked the diff and the real test output, and a deliberate break: with the fix line removed, 6 checks failed (the network message and the order kept); restored, 28 passed.
- My decision and reason:
  - 404 while paying: fixed only issue (1), because it is the only one that breaks a rule in PLAN.md; (2) is minor because `/orders` and the menu still remove the order within 30 s, and (3) is wording only and older than step 21. The payment screen reuses the existing "not found" path, so removing an order stays in one place. Tested in a throwaway headless-Chrome script instead of adding a frontend test tool, because a new dependency needs the team's approval.
- Supporting evidence:
  - 404 while paying: MO-R; 28 of 28 browser checks passed (normal, 404, backend stopped, 409 cancelled, 404 on the only saved order); `pytest -v` → 259 passed; `npm run lint` and `npm run build` pass (2026-11-25).
  - Ordering and payment: [F1 entries and the pytest result at the time]

### Waranyu Chunhachatcharachai
- My technical contribution:
  - Real menu and schema (step 3): replaced the placeholder menu with the 45 drinks and 80 priced variants of the Get A board (`menu.json`), the orders and order_items tables with their constraints, and the local test account admin / admin; setup tests (S1).
  - Status changes (step 12): `POST /staff/orders/{id}/start`, `/done`, `/collect` and `/cancel` (Can't make), staff only; each is one conditional UPDATE, so two tabs can't both succeed; times from `utc_now()`; tests in `test_staff_orders.py`.
  - Multiple active orders (step 21): the browser keeps a list of the orders it placed; "View active orders (n)" on the menu and the "Your orders" page (`/orders`); "← Back to menu" on the status screens; "your order #n" in the orders-ahead text.
  - Cancel reason and refund status (step 22, branch feat/refund): Can't make needs a reason; cancel_reason, refund_status and refunded_at, added to existing databases at startup and by `seed.py`; `POST /staff/orders/{id}/refund` (Mark refunded); the reason dialog on the queue page; the refund line and Mark refunded in the order history; the reason and refund status on the customer's cancelled screen; a "Refund pending" notice on the menu; 61 tests in `test_refund.py`.
- References:
  - Step 3: `backend/app/schema.sql`, `backend/data/menu.json`, `backend/data/staff.json`, `backend/seed.py`, `backend/tests/test_setup.py` (now `tests/core/`); commit e1ad39c. Replaced Natthakul's placeholder menu and first schema.
  - Step 12: `backend/app/staff_orders.py` (now `staff/status.py`), `backend/tests/test_staff_orders.py` (now `tests/staff/`), 2 lines in `main.py`; commit 68a57bc, merged in PR #8; docs 444b4aa. Built on Chaiyanun's `require_staff` and `utc_now()` (not changed).
  - Step 21: new `frontend/src/customer/orderStorage.js`, `savedOrders.js`, `OrderRows.jsx`, `OrdersPage.jsx`; changes in Pakawun's `OrderPage.jsx`, `OrderStatus.jsx`, `orderApi.js`, and in `main.jsx` and `shared/ui.jsx`; commits 8bec16d, 42922a7; docs 8cccff9.
  - Step 22: my files `schema.sql`, `core/db.py`, `staff/status.py`, `customer/savedOrders.js`, new `tests/staff/test_refund.py`, `staff/cancelReasons.js`, `staff/CancelReasonDialog.jsx`, and the test helper in `test_staff_orders.py`. Changed with the owner's OK: Natthakul's `main.py` (startup), `staff/history.py`, `StaffHistory.jsx`, `test_staff_history.py` (3 keys); Pakawun's `customer/orders.py`, `OrderStatus.jsx`, `OrderPage.jsx`, `test_customer_token.py` (helper); Chaiyanun's `staffApi.js`, `StaffHome.jsx`, `test_staff_queue.py` (helper). Built on Chaiyanun's `require_staff`, `utc_now()` and `staffFetch`, Pakawun's customer order view, and Natthakul's `REQUIRED_REASON` / `BODY_REASON` in `validation.py` (imported, not changed). Commits 9e915ee, 121affd, efc7bdf, ad8e23b.
- What I inspected:
  - Step 12: F2-R did not yet say that "Can't make" on a READY order is refused, although the step 12 tests check it (409); I added it to F2-R (444b4aa, "fix F2-R"). Before writing code I changed the rules (PLAN revision 2026-11-21): Can't make on PAID and PREPARING, refused on READY; Start saves no time; an unknown order id → 404; F2-N, F2-R and F2-B updated to match.
  - Step 21: found in a manual check that a customer with two paid orders could only open the latest one (PLAN 2026-11-24). A "Your other orders" list was first added to the status pages and then removed, so the list lives in one place (`/orders`).
  - Step 22: read the Phase 0 drafts and the Phase 1 plan before any code. The plan showed that Can't make without a body would change from 200 to 400, so I approved updating the step 12 test helper to send a reason, with expected outcomes unchanged. It also showed the app never ran `init_db()` at startup, so a teammate who only ran uvicorn would get a 500; I added a startup hook in `main.py` with Natthakul's OK. I checked that the 3 deliberate breaks fail the tests and the restored code passes (354 passed).
- My decision and reason:
  - Can't make also after Start: a drink can fail while it's being made (an ingredient runs out); otherwise the order is stuck in PREPARING. No started_at: no schema change was needed for step 12.
  - Old cancelled orders → PENDING: Can't make only works on PAID or PREPARING, so every one of them was paid and nothing recorded a refund.
  - Not using `ValidationRoute` on the status router: it would also change Start, Done and Collected (e.g. 422 → 400). Only Can't make's body is checked, reusing Natthakul's messages.
  - Pending-refund orders stay in the saved list (MO-R changed before the MO checks ran, with a dated note), so the customer sees "Refund pending" on the menu without keeping the link. No "Refunds" section on /orders: the smallest change before submission; the menu notice and the order page already show the refund, so a second list on /orders was not needed.
- Supporting evidence: F2-N, F2-R, F2-B, F2-A (step 12 parts); RF-N, RF-R, RF-B, RF-A, RF-M; MO-N, MO-R, MO-B, MO-A, MO-M; `pytest` 354 passed on 2026-11-30 (61 in `test_refund.py`); deliberate breaks caught; `npm run lint` and `npm run build` pass.

## AI use
- Tools used:
  - Waranyu Chunhachatcharachai: Claude Code (model Claude Opus 5.5).
  - Natthakul Yikusung: Claude Code (model Claude Opus 5.5).
  - [other members: add the tools you used]
- How they helped (across the project):
  - Planning: the AI suggested the first plan (order states and flow, prices and totals only from the server, a daily queue number in Bangkok time, a shop login and a separate customer token); the team kept, changed or dropped each part (see PLAN.md "Plan review"), for example the real shop menu instead of a placeholder, no price formulas, and a 3-minute login block instead of 5.
  - Plan before code: for each step the AI read the repository and proposed a plan, which the member approved or changed before any code was written (AGENTS.md). This caught problems early, for example a brief that didn't match the repository (order history), or that "Can't make" without a reason would change existing tests (step 22).
  - Code and tests: the AI wrote code and tests from the approved plans (for example staff login, the queue and queue page, step 22), against expected outcomes the team wrote in EVIDENCE.md before the tests. It ran `pytest`, `npm run lint` and `npm run build` and reported the real counts, and broke the code on purpose to show the tests fail when the code is wrong.
  - Suggestions and review: it suggested the login attempt limit (added, with our own settings) and reviewed the customer pages after step 21, finding three issues, of which we fixed the one that broke a rule in PLAN.md.
- What we did ourselves: wrote or edited every expected outcome, made the design decisions, agreed changes to each other's files, ran every browser check, and did all git work (commits, pull requests, merges). Results in EVIDENCE.md are only what a test run or a person actually observed.
- One problem: during step 22, a local `uvicorn --reload` server restarted when the AI edited `main.py` and upgraded that member's local `geta.db` (new columns; old cancelled orders became PENDING). No orders were lost; the AI found the cause and reported it.

## User feedback
- User role: [intended user or clearly identified proxy]
- Task attempted: [realistic task]
- Observation: [what happened during usage]
- Response: [change made, or reason no change was needed]

## Checkpoint update

### Checkpoint feedback (27 Nov) → sold-out switch
- Feedback: at the 27 Nov checkpoint the lecturer asked what happens to the customer's money when staff cancel an order.
- Problem: when an ingredient runs out, staff can only press "Can't make" after the customer has already paid; the order becomes CANCELLED, but the app has no refunds, so it was unclear what happens to the money. Nothing stopped the next customer from ordering and paying for the same drink.
- Decision: two parts. Prevent (this entry, PLAN.md step 18, Natthakul): staff mark a drink sold out, and the server, not only the page, refuses to create or pay for an order containing it. Handle (PLAN.md step 22, Waranyu): every cancelled paid order records why and whether the refund is pending or done; see "Cancel reason and refund status" (RF-N, RF-R, RF-B, RF-A, RF-M).
- What will be checked (SO-N, SO-R, SO-B, SO-A, SO-M; expected outcomes written before the tests):
  - a logged-in staff member switches a drink off and on again; the customer menu shows it as "Sold out" and it can't be added;
  - creating an order with a sold-out drink → 409 naming the drink; no order or order item is stored;
  - an unknown variant still gives 400 (unchanged); a known variant of a sold-out drink gives 409 naming the drink;
  - paying an unpaid order whose drink became sold out → 409; the order stays unpaid, with no queue number and no paid_at;
  - switching the drink back on → ordering and paying work again;
  - orders already paid that contain the drink are not changed;
  - switching without a staff login → 401; an unknown drink → 404; a value other than true / false is rejected; nothing changes after any rejection.
- Status: done. Prevent: step 18, merged in PR #17 (2026-11-29). Handle: step 22 (branch feat/refund).
- Result:
  ```mermaid
  flowchart LR
    A[An ingredient runs out] --> B[Staff switch the drink off<br/>/staff/menu]
    B -->|prevent · step 18| C[New orders and payments<br/>with that drink → 409<br/>nothing stored, no money taken]
    A --> D[Orders already paid<br/>with that drink]
    D --> E[Staff press Can't make<br/>and choose a reason]
    E -->|handle · step 22| F[CANCELLED · Refund pending<br/>customer sees the reason]
    F --> G[Staff press Mark refunded<br/>→ Refunded]
  ```
  - Prevent (step 18, Natthakul Yikusung, 2026-11-30): SO-N, SO-R, SO-B and SO-A passed (34 tests in `backend/tests/staff/test_sold_out.py`, 354 in total), and SO-M passed in the browser. Staff switch a whole drink off and on; the customer menu shows it as "Sold out"; the server refuses to create or pay for an order with it (409 naming the drink), storing nothing and recording no payment; orders already paid are not changed.
  - Handle (step 22, Waranyu Chunhachatcharachai, 2026-11-30): RF-N, RF-R, RF-B and RF-A passed (61 tests in `backend/tests/staff/test_refund.py`, 354 in total), and RF-M passed in the browser on a phone and a laptop. Can't make now needs a reason (missing or unknown → 400, nothing changes) and records it with refund PENDING; Mark refunded → REFUNDED with refunded_at, once only (a second press, or two tabs at once → 409); the customer's order shows its own reason and refund status, never another order's, and the menu shows "Refund pending" until the refund is marked; databases from before step 22 gain the columns with every order kept, and old cancelled orders become "Refund pending".

## Final status
- What works: [completed behaviour and links to supporting checks]
- What remains unfinished: [behaviour and limitations]
- What user feedback revealed: [brief takeaway or link to the entry above]
- What we would improve next: [priorities]
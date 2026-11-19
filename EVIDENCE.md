# Development evidence

## Behaviour checks

### Setup and schema

#### S1 — Database setup and constraints
- Behaviour being checked: seeding creates all tables safely and the database rejects clearly invalid data.
- Expected outcome, written before AI-generated test code: after `python seed.py` there are 6 tables (menu_items, menu_variants, staff_users, staff_sessions, orders, order_items), 45 menu items with 80 variants and 1 staff account `admin` whose password is stored hashed; running seed again keeps 45, 80 and 1 and does not reset a variant's `available` flag; an integrity error is raised for a variant with temperature other than HOT/ICED/BLENDED, size other than ONE/M/L, or a duplicate drink + temperature + size; an order with status 'BOGUS', an empty, whitespace-only or 21-character customer_name, a queue number without a queue date, or the same queue number twice on one date; an order item with sweetness 30, quantity 0 or 11, or an unknown variant. A 20-character name, quantity 10 with sweetness 25, and the same queue number on different dates are accepted. `GET /menu` returns 45 drinks ordered by category then name with exact prices (e.g. Latte Hot 35 ฿ / Iced 40 ฿, Milk Tea Iced M 25 ฿ / L 30 ฿).
- Test reference and command, or manual steps: `backend/tests/test_setup.py`, run with `pytest -v` in backend/: `test_seed_creates_all_tables`, `test_seed_loads_menu_items_and_variants`, `test_seeding_twice_does_not_duplicate_menu`, `test_seeding_does_not_overwrite_availability`, `test_seed_loads_hashed_admin_staff_password`, `test_invalid_variant_rejected` (WARM-ONE, HOT-XL, HOT-ONE), `test_invalid_order_rejected` (status-bogus, name-empty, name-whitespace, name-21-chars, queue-number-without-date), `test_customer_name_of_20_chars_allowed`, `test_same_queue_number_on_same_date_rejected`, `test_same_queue_number_on_different_dates_allowed`, `test_invalid_order_item_rejected` (sweetness-30, quantity-0, quantity-11), `test_valid_order_item_allowed`, `test_order_item_with_unknown_variant_rejected`, `test_get_menu_variant_prices`, `test_get_menu_ordered_by_category_then_name`
- Actual result: passed (2026-11-19, 34 passed in total, 23 of them S1; 1 warning: StarletteDeprecationWarning about httpx in the test client).
- Correction and rerun, if needed: the menu was changed to the real shop menu with variants (e1ad39c), so this expected outcome was rewritten on 2026-11-19. Before, it said 5 tables, 5 menu items, 1 "shop" account, and an order item with an unknown menu item. [who decided and why]. Not tested yet, so not claimed here: price ≥ 0, available is 0 or 1, unique customer_token, totals ≥ 0, queue_number > 0, and `GET /menu` hiding unavailable variants.

### Feature 1 - Ordering and simulated payment

#### F1-N — Feature 1: normal case
- Behaviour being checked: A customer orders drinks, enters a pickup name, pays through the mock gateway and receives a queue number. 
- Expected outcome, written before AI-generated test code: customer "Natt" orders Latte · Iced × 1, 50% sweet (40 ฿) and Milk Tea · Iced · L × 2, 25% sweet (2 × 30 = 60 ฿); the order is saved as PENDING_PAYMENT with total 100 ฿ and no queue number; after "Simulate payment success" the order becomes PAID, gets the next queue number (e.g. #12 if the last paid order was #11) and records paid_at; the status page shows "#12 — Paid, in the queue" with the items and the name Natt.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

#### F1-R — Feature 1: rejected action
- Behaviour being checked: failed payments and invalid orders never reach the shop.
- Expected outcome, written before AI-generated test code: after "Simulate payment failure" the order becomes PAYMENT_FAILED, has no queue number, does not appear in the shop queue, and the customer sees "Payment didn't go through"; creating an order with an empty or whitespace-only name, a 21-character name (after trimming), quantity 0 or 11, sweetness 30 (only 0 / 25 / 50 / 100 allowed), no items, an unknown menu variant, or a variant with available = 0 is rejected with a 4xx error, and the orders and order_items tables are unchanged (same row count as before).
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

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
- Expected outcome, written before AI-generated test code: the logged-in shop sees only PAID / PREPARING / READY orders, oldest payment first; for order #12, Start → PREPARING, Done → READY, Collected → COLLECTED (leaves the queue); the customer's status page updates to Making, then "Ready for pickup", then "Enjoy, Natt!"; the order history shows #12 as COLLECTED.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

#### F2-R — Feature 2: rejected action
- Behaviour being checked: status changes can only move one step forward.
- Expected outcome, written before AI-generated test code: trying PAID → READY, PAID → COLLECTED, READY → PREPARING, or marking an order COLLECTED a second time is rejected (409) and the status stays the same; any status action on a PENDING_PAYMENT, PAYMENT_FAILED, COLLECTED or CANCELLED order is rejected.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

#### F2-B — Feature 2: boundary / interaction
- Behaviour being checked: "Can't make" cancellation, and what the queue and history show.
- Expected outcome, written before AI-generated test code: "Can't make" on a PAID order sets it to CANCELLED and removes it from the queue; the order history shows every order newest first, including PENDING_PAYMENT, PAYMENT_FAILED and CANCELLED, but those never appear in the queue; if two shop tabs press Start on the same order at the same time, only one succeeds.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

#### F2-A — Feature 2: access
- Behaviour being checked: only a logged-in shop account can use the shop pages.
- Expected outcome, written before AI-generated test code: logging in as the test account admin / admin creates a session and opens the queue; a wrong password shows "Invalid username or password" and creates no session; without a session, or after Log out, the queue, history and status-change endpoints return 401 and the old session token no longer works.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

### Manual walkthrough

#### M1 — Full workflow on the website
- Behaviour being checked: one customer and the shop complete a full order in the browser, plus one failed payment.
- Expected outcome, written before AI-generated test code: on a phone, a customer orders Latte · Iced × 1 (50% sweet) and Milk Tea · Iced · L × 2 (25% sweet), total 100 ฿, pays with "Simulate payment success" and sees a queue number; on a laptop, the shop logs in, sees the order in "To make", presses Start, Done and Collected, and the customer's page changes to Making, Ready and "Enjoy"; a second order paid with "Simulate payment failure" shows "Payment didn't go through", never appears in the queue, and appears in the order history as PAYMENT_FAILED.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

### Staff login

Setup for every check: a fresh test database with the local test account admin / admin and no sessions. `ghost` is a username that doesn't exist. Automated tests: `backend/tests/test_auth.py`, run with `pytest -v` in backend/.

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

## Member contributions
### [Student name — each member writes their own entry]
- My technical contribution: [what I implemented, tested, debugged or integrated]
- References: [relevant code, tests or commits; identify your part in any shared work]
- What I inspected: [part of my work or an AI suggestion I reviewed]
- My decision and reason: [what I accepted, corrected, rejected or changed; why]
- Supporting evidence: [check or observation supporting that decision]

### Chaiyanun
- My technical contribution:
  - Staff login: `POST /staff/login`, `/staff/logout`, `GET /staff/me`, a reusable `require_staff` check for staff-only endpoints, 8-hour sessions, and a login attempt limit; 11 backend tests (SL-N, SL-R, SL-B, SL-A); the staff login page and a placeholder staff home.
- References:
  - Staff login: `backend/app/auth.py`, `backend/tests/test_auth.py`, `frontend/src/staffApi.js`, `frontend/src/Staff*.jsx`; commits b0d1dcb, 0f4a861, fb3ce94. Built on Earth's `security.py`, staff tables and test account (not changed by me).
- What I inspected:
  - Staff login: the AI's plan before any code; the real `pytest` output after each step; deliberate breaks that showed the tests fail when the code is wrong; the pages in my own browser (SL-M). I questioned why blocking `ghost` didn't block `admin` (intended: the count is per username).
- My decision and reason:
  - Staff login: added a login attempt limit (AI-suggested for deployment), because the login page is public and `admin` is easy to guess. I chose a 3-minute block instead of 5 so we can test it ourselves; per username rather than per device, because campus Wi-Fi shares IP addresses; and kept in memory, so there's no schema change in Earth's area. Code and tests went in one commit, so only tested code was committed. I regrouped my checks into the team's normal / rejected / boundary / access format to match Feature 1 and 2.
- Supporting evidence:
  - Staff login: SL-N, SL-R, SL-B, SL-A, SL-M; `pytest -v` → 34 passed (2026-11-18).

## AI use
- Tools used: [names]
- How they helped: [tasks they supported]

## User feedback
- User role: [intended user or clearly identified proxy]
- Task attempted: [realistic task]
- Observation: [what happened during usage]
- Response: [change made, or reason no change was needed]

## Checkpoint update
[Pending. Complete this section using the checkpoint instructions when released.]

## Final status
- What works: [completed behaviour and links to supporting checks]
- What remains unfinished: [behaviour and limitations]
- What user feedback revealed: [brief takeaway or link to the entry above]
- What we would improve next: [priorities]
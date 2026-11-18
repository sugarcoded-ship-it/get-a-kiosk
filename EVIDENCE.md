# Development evidence

## Behaviour checks

### Setup and schema

#### S1 — Database setup and constraints
- Behaviour being checked: seeding creates all tables safely and the database rejects clearly invalid data.
- Expected outcome, written before AI-generated test code: after `python seed.py` there are 5 tables (menu_items, staff_users, staff_sessions, orders, order_items), 5 menu items and 1 shop account; running seed again keeps 5 and 1; inserting status 'BOGUS', quantity 0, an empty or whitespace-only customer_name, or an order item with an unknown menu item raises an integrity error.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

### Feature 1 - Ordering and simulated payment

#### F1-N — Feature 1: normal case
- Behaviour being checked: A customer orders drinks, enters a pickup name, pays through the mock gateway and receives a queue number. 
- Expected outcome, written before AI-generated test code: customer "Natt" orders Latte · Iced × 1 (45 ฿) and Thai Milk Tea · Iced × 1 (40 ฿); the order is saved as PENDING_PAYMENT with total 85 ฿ and no queue number; after "Simulate payment success" the order becomes PAID, gets the next queue number (e.g. #12 if the last paid order was #11) and records paid_at; the status page shows "#12 — Paid, in the queue" with the items and the name Natt.  
- Actual result: Pending.
- Correction and return, if needed: Pending.

#### F1-R — Feature 1: rejected action
- Behaviour being checked: failed payments and invalid orders never reach the shop.
- Expected outcome, written before AI-generated test code: after "Simulate payment failure" the order becomes PAYMENT_FAILED, has no queue number, does not appear in the shop queue, and the customer sees "Payment didn't go through"; creating an order with an empty or whitespace-only name, quantity 0, no items, or an unknown menu item is rejected with a 4xx error and no order is saved.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

#### F1-B — Feature 1: boundary / interaction
- Behaviour being checked: the server calculates the total itself, and queue numbers follow the order in which payments complete.
- Expected outcome, written before AI-generated test code: if the client sends a wrong price or total (e.g. 1 ฿ for a Latte), the saved total is still calculated from menu prices (45 + 40 = 85 ฿); if order A is created before order B but B is paid first, B gets #n and A gets #n+1; paying the same order twice does not change its queue number or create a second one.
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
- Expected outcome, written before AI-generated test code: logging in as "shop" with the correct password creates a session and opens the queue; a wrong password shows "Invalid username or password" and creates no session; without a session, or after Log out, the queue, history and status-change endpoints return 401 and the old session token no longer works.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

### Manual walkthrough

#### M1 — Full workflow on the website
- Behaviour being checked: one customer and the shop complete a full order in the browser, plus one failed payment.
- Expected outcome, written before AI-generated test code: on a phone, a customer orders Latte · Iced × 1 and Thai Milk Tea · Iced × 1 (85 ฿), pays with "Simulate payment success" and sees a queue number; on a laptop, the shop logs in, sees the order in "To make", presses Start, Done and Collected, and the customer's page changes to Making, Ready and "Enjoy"; a second order paid with "Simulate payment failure" shows "Payment didn't go through", never appears in the queue, and appears in the order history as PAYMENT_FAILED.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

### Staff login

Shared setup for L1–L6: a fresh temporary database seeded with `python seed.py` data, so `staff_sessions` starts empty and the only staff account is the test account admin / admin.

#### L1 — Correct login creates an 8-hour session
- Behaviour being checked: staff can log in with the right username and password, and the session lasts 8 hours.
- Expected outcome, written before AI-generated test code: `POST /staff/login` with admin / admin returns 200 with a non-empty `token` and `username` "admin". `staff_sessions` then has exactly 1 row: that token, username admin, and `expires_at` exactly 8 hours after `created_at`. `GET /staff/me` with `Authorization: Bearer <token>` returns 200 with username "admin".
- Test reference and command, or manual steps: `backend/tests/test_auth.py::test_correct_login_creates_8_hour_session` — run `pytest -v` in backend/ (2026-11-18: 30 passed, 1 warning — the httpx deprecation warning that was already there)
- Actual result: Passed: 200 with token and username admin, exactly 1 session row with expires_at − created_at = 8 h, and /staff/me returned admin.
- Correction and rerun, if needed: None needed.

#### L2 — Wrong password is rejected
- Behaviour being checked: a known username with the wrong password cannot log in.
- Expected outcome, written before AI-generated test code: `POST /staff/login` with admin / wrong-password returns 401 with detail "Invalid username or password", the response has no token, and `staff_sessions` still has 0 rows.
- Test reference and command, or manual steps: `backend/tests/test_auth.py::test_wrong_password_rejected` — run `pytest -v` in backend/ (2026-11-18: 30 passed, 1 warning — the httpx deprecation warning that was already there)
- Actual result: Passed: 401 "Invalid username or password", no token in the response, 0 session rows.
- Correction and rerun, if needed: None needed.

#### L3 — Unknown username is rejected with the same message
- Behaviour being checked: a username that doesn't exist cannot log in, and the error doesn't reveal whether the username exists.
- Expected outcome, written before AI-generated test code: `POST /staff/login` with ghost / admin returns 401 with exactly the same detail as L2, "Invalid username or password", and `staff_sessions` still has 0 rows.
- Test reference and command, or manual steps: `backend/tests/test_auth.py::test_unknown_username_rejected_with_same_message` — run `pytest -v` in backend/ (2026-11-18: 30 passed, 1 warning — the httpx deprecation warning that was already there)
- Actual result: Passed: 401 with exactly the same body as the wrong-password response, 0 session rows.
- Correction and rerun, if needed: None needed.

#### L4 — Staff endpoint without a valid token is rejected
- Behaviour being checked: staff-only endpoints refuse requests that aren't logged in.
- Expected outcome, written before AI-generated test code: `GET /staff/me` with no `Authorization` header returns 401. With `Authorization: Bearer made-up-token` it also returns 401. `staff_sessions` is unchanged (0 rows).
- Test reference and command, or manual steps: `backend/tests/test_auth.py::test_staff_endpoint_without_valid_token_rejected[no-header]` and `[made-up-token]` — run `pytest -v` in backend/ (2026-11-18: 30 passed, 1 warning — the httpx deprecation warning that was already there)
- Actual result: Passed: both returned 401, 0 session rows.
- Correction and rerun, if needed: None needed.

#### L5 — Token stops working after logout
- Behaviour being checked: logging out ends the session.
- Expected outcome, written before AI-generated test code: after logging in as admin, `POST /staff/logout` with that token returns 200 and its row is removed from `staff_sessions`. `GET /staff/me` with the same token then returns 401. Logging out again with the same, now unknown, token still returns 200 (logout always succeeds) and changes nothing.
- Test reference and command, or manual steps: `backend/tests/test_auth.py::test_token_rejected_after_logout` — run `pytest -v` in backend/ (2026-11-18: 30 passed, 1 warning — the httpx deprecation warning that was already there)
- Actual result: Passed: logout 200 and the row was deleted, /staff/me with the old token 401, second logout 200 with nothing changed.
- Correction and rerun, if needed: None needed. Check that the test can fail: temporarily stopped logout from deleting the row → this test failed; restored the code → passed again.

#### L6 — Expired token is rejected and removed
- Behaviour being checked: a session stops working 8 hours after login and its expired row is deleted.
- Expected outcome, written before AI-generated test code: log in as admin, then set the test clock forward. At 7 h 59 min after login, `GET /staff/me` still returns 200 and the row is still there. At exactly 8 h after login (or later), it returns 401 and that token's row is deleted from `staff_sessions`. No other session rows are changed.
- Test reference and command, or manual steps: `backend/tests/test_auth.py::test_expired_token_rejected_and_removed` (fake clock in place of `utc_now()`) — run `pytest -v` in backend/ (2026-11-18: 30 passed, 1 warning — the httpx deprecation warning that was already there)
- Actual result: Passed: 200 at login + 7 h 59 min with both rows still there; 401 at exactly + 8 h, the old row deleted and the newer session row unchanged.
- Correction and rerun, if needed: None needed. Check that the test can fail: temporarily changed the expiry check from `>=` to `>` (still valid at exactly 8 h) → this test failed; restored the code → 30 passed.

#### L7 — Repeated wrong logins block that username for 3 minutes
- Behaviour being checked: password guessing is limited. After 5 wrong logins in a row for a username, that username cannot log in for 3 minutes, even with the right password.
- Expected outcome, written before AI-generated test code: 5 logins as admin with a wrong password each return 401 "Invalid username or password". The 6th attempt, using the correct password admin / admin, returns 429 "Too many attempts. Try again in a few minutes." and no token. Trying again during the block doesn't make it longer. With the test clock at 2 min 59 s after the 5th wrong attempt, admin / admin still returns 429. At 3 min after it, admin / admin returns 200 with a token. No session row is created while blocked. An unknown username (ghost) behaves the same way: 5 wrong attempts, then 429. That way the limit doesn't reveal which usernames exist.
- Test reference and command, or manual steps: `backend/tests/test_auth.py::test_repeated_wrong_logins_block_username_for_3_minutes` and `::test_unknown_username_is_blocked_the_same_way` (fake clock) — run `pytest -v` in backend/ (2026-11-18: 34 passed, 1 warning — the httpx deprecation warning that was already there). Manual: on /staff, enter a wrong password 5 times; the 6th try shows "Too many attempts. Try again in a few minutes." in the red box, not "Cannot reach the server".
- Actual result: Automated: passed. 5 × 401 "Invalid username or password", then 429 "Too many attempts. Try again in a few minutes." with the correct password; still 429 at + 2 min 59 s with 0 session rows; 200 with a token and 1 row at + 3 min. ghost: 5 × 401, then 429, 0 rows. Manual browser check (2026-11-18, localhost): ghost with wrong passwords 123, 1234, … → after 5 tries the red box showed "Too many attempts. Try again in a few minutes."; admin / admin still logged in straight away (other usernames not blocked, as in L8). admin with a wrong password 5 times → admin / admin was then refused with the same message. The unblock after 3 minutes was checked only by the automated test, not by hand.
- Correction and rerun, if needed: None needed. Check that the tests can fail: temporarily set the limit to 6 wrong tries → 3 tests failed; restored the code → 34 passed.

#### L8 — The login limit doesn't affect anything else
- Behaviour being checked: the limit only counts wrong attempts in a row for one username, and it never logs out someone who is already logged in.
- Expected outcome, written before AI-generated test code: 4 wrong admin logins, then a correct one (200), then 4 more wrong ones: no block, because the correct login resets the count, so admin / admin still returns 200. While admin is blocked, a different username is not blocked: ghost with a wrong password still gets 401, not 429. While admin is blocked, a token from an earlier admin login still works: `GET /staff/me` returns 200 and its session row is unchanged.
- Test reference and command, or manual steps: `backend/tests/test_auth.py::test_correct_login_resets_failed_count` and `::test_block_does_not_affect_other_usernames_or_existing_sessions` — run `pytest -v` in backend/ (2026-11-18: 34 passed, 1 warning — the httpx deprecation warning that was already there)
- Actual result: Passed. 4 wrong, then correct (200), then 4 wrong, then correct (200): no block. While admin was blocked (429), ghost with a wrong password got 401, and the earlier admin token still got 200 from /staff/me with its session row unchanged.
- Correction and rerun, if needed: None needed. Check that the test can fail: temporarily stopped a correct login from resetting the count → test_correct_login_resets_failed_count failed; restored the code → 34 passed.

#### L9 — Staff pages work in the browser
- Behaviour being checked: a staff member can log in, stay logged in, and log out using the real pages, and any rejected token sends them back to the login page.
- Expected outcome, written before AI-generated test code: (written as a checklist before the manual test) 1. /staff shows the login page with empty Username and Password fields. 2. admin / wrong password, submitted with Enter, shows the red box "Invalid username or password". 3. ghost / admin shows the same message. 4. admin / admin shows the staff home with "Signed in as admin". 5. Refreshing the page keeps me signed in (the saved token is checked with GET /staff/me). 6. Log out returns to the login page, and refreshing stays on login. 7. "← Customer menu" opens the customer menu, which looks the same as before. 8. Changing the saved `geta.staffToken` in DevTools → Application → Local Storage to any other value and refreshing returns to the login page.
- Test reference and command, or manual steps: manual. Terminal 1: `cd backend`, `.venv\Scripts\Activate.ps1`, `uvicorn app.main:app --reload`. Terminal 2: `cd frontend`, `npm run dev`. Open http://localhost:5173/staff and follow steps 1–8. Before the manual test (2026-11-18), `npm run lint` and `npm run build` passed, and a real server on a temporary DB answered the browser's CORS preflight for the `Authorization` header.
- Actual result: 2026-11-18, localhost: all 8 steps behaved as expected.
- Correction and rerun, if needed: None needed.

### [Check name]
- Behaviour being checked: [rule or user task]
- Expected outcome, written before AI-generated test code: [concrete result]
- Test reference and command, or manual steps: [how to repeat the check]
- Actual result: [what happened]
- Correction and rerun, if needed: [change and subsequent result]

## Member contributions
### [Student name — each member writes their own entry]
- My technical contribution: [what I implemented, tested, debugged or integrated]
- References: [relevant code, tests or commits; identify your part in any shared work]
- What I inspected: [part of my work or an AI suggestion I reviewed]
- My decision and reason: [what I accepted, corrected, rejected or changed; why]
- Supporting evidence: [check or observation supporting that decision]

### Chaiyanun
- My technical contribution:
  - Staff login: `POST /staff/login`, `/staff/logout`, `GET /staff/me`, a reusable `require_staff` check for staff-only endpoints, 8-hour sessions, and a login attempt limit; 11 backend tests (L1–L8); the staff login page and a placeholder staff home.
- References:
  - Staff login: `backend/app/auth.py`, `backend/tests/test_auth.py`, `frontend/src/staffApi.js`, `frontend/src/Staff*.jsx`; commits 7c62150, 78000ca and the login-limit commit. Built on Earth's `security.py`, staff tables and test account (not changed by me).
- What I inspected:
  - Staff login: the AI's plan before any code; the real `pytest` output after each step; deliberate breaks that showed the tests fail when the code is wrong; the pages in my own browser (L9). I questioned why blocking `ghost` didn't block `admin` (intended: the count is per username).
- My decision and reason:
  - Staff login: added a login attempt limit (AI-suggested for deployment), because the login page is public and `admin` is easy to guess. I chose a 3-minute block instead of 5 so we can test it ourselves; per username rather than per device, because campus Wi-Fi shares IP addresses; and kept in memory, so there's no schema change in Earth's area. Code and tests went in one commit, so only tested code was committed.
- Supporting evidence:
  - Staff login: L1–L9; `pytest -v` → 34 passed (2026-11-18).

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
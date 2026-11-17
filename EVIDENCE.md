# Development evidence

## Behaviour checks

### Setup and schema

#### S1 — Database setup and constraints
- Behaviour being checked: seeding creates all tables safely and the database rejects clearly invalid data.
- Expected outcome, written before AI-generated test code: after `python seed.py` there are 5 tables (menu_items, staff_users, staff_sessions, orders, order_items), 5 menu items and 1 shop account; running seed again keeps 5 and 1; inserting status 'BOGUS', quantity 0, an empty or whitespace-only customer_name, or an order item with an unknown menu item raises an integrity error.
- Test reference and command, or manual steps: Pending
- Actual result: Pending
- Correction and rerun, if needed: Pending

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
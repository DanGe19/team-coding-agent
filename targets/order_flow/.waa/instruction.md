# Order Workflow - Build Instructions

Build an order-workflow service with Node.js, Express and plain browser JavaScript (no frontend framework, no build step). Serve `public/` statically so `GET /` returns `public/index.html`. Server in `index.js` on port 3000; `index.js` must export the Express app and only call `listen` when run directly. Separate HTML, CSS and JS under `public/`. All data is in memory.

The whole difficulty of this task is **precision**: there is a state machine with exact transition rules, exact error codes, an exact order in which errors are reported, exact money arithmetic and exact display formats. Every rule below is checked by tests. Read everything before designing; several rules apply to the same request at once.

## Users (fixed)

| id | name | role |
|---|---|---|
| ana | Ana | customer |
| ben | Ben | customer |
| cara | Cara | manager |
| dan | Dan | manager |
| eve | Eve | warehouse |

`GET /api/users` returns these five, in this order. Users are never created or changed. Every request that acts on an order names the acting user by id (`actor`).

## Order

`{ id, owner, state, items, shippingAddress, subtotal, discount, tax, shipping, total, createdAt, updatedAt, history }`

- `id` integer from 1. `owner` is a user id whose role is `customer`. `shippingAddress` is a string (may be `""`).
- `items` is an array of `{ sku, qty, unitPrice }`: `sku` non-empty string (trimmed, ≤ 20 chars), `qty` integer 1–99, `unitPrice` integer **in cents** ≥ 0. All money fields are **integers in cents**.
- `history` is an array of `{ seq, action, from, to, actor, note, at }` (`seq` integer from 1 per order, `at` ISO timestamp). Creating an order writes no history entry.
- `createdAt` / `updatedAt` ISO timestamps; `updatedAt` changes on every successful modification (items, address, transition).

## States and transitions

States: `draft`, `submitted`, `approved`, `paid`, `shipped`, `delivered`, `cancelled`, `rejected`, `refunded`. A new order is `draft`.

Transitions are requested with `POST /api/orders/:id/transitions` body `{ "action", "actor", "note"? }`.

| action | from → to | who may do it | precondition (`reason`) |
|---|---|---|---|
| `submit` | draft → submitted | the owner | at least one item (`NO_ITEMS`) |
| `approve` | submitted → approved | a manager | — |
| `reject` | submitted → rejected | a manager | `note` with ≥ 5 characters after trimming (`NOTE_REQUIRED`) |
| `reopen` | rejected → draft | the owner | — |
| `pay` | approved → paid | the owner | — |
| `ship` | paid → shipped | warehouse | `shippingAddress` non-empty after trimming (`NO_ADDRESS`) |
| `deliver` | shipped → delivered | warehouse | — |
| `cancel` | draft, submitted or approved → cancelled | the owner or a manager | — |
| `refund` | paid, shipped or delivered → refunded | a manager | `note` with ≥ 5 characters after trimming (`NOTE_REQUIRED`) |

"A manager" means any user with role `manager`; "warehouse" any user with role `warehouse`. No other transitions exist. `cancelled`, `rejected` (except `reopen`), `refunded` and `delivered` (except `refund`) are terminal.

**T1 Error precedence.** Check in this order and report only the first failure:

1. **404** `{ "error": "Order not found" }` if the order does not exist.
2. **400** `{ "error": "..." }` if the body is invalid: `action` missing or not one of the nine actions; `actor` missing or not an existing user id; `note` present but not a string.
3. **409** `{ "error": "...", "code": "ILLEGAL_TRANSITION", "from": "<current state>", "allowed": [...] }` if the action is not defined from the current state. `allowed` lists every action defined from the current state **for any actor**, sorted alphabetically (e.g. from `draft`: `["cancel", "submit"]`; from `delivered`: `["refund"]`; from `cancelled`: `[]`).
4. **403** `{ "error": "...", "code": "FORBIDDEN" }` if the actor is not allowed to perform this action on this order.
5. **422** `{ "error": "...", "code": "PRECONDITION_FAILED", "reason": "<NO_ITEMS|NOTE_REQUIRED|NO_ADDRESS>" }` if the precondition fails.

So a warehouse user asking to `pay` a `draft` order gets 409 (illegal transition), not 403; the owner asking to `submit` an empty draft gets 422.

**T2 Success.** **200** with the full updated order. The history gets one new entry `{ seq, action, from, to, actor, note, at }` where `note` is the trimmed note or `null` when absent. `history` is stored oldest first.

**T3 Idempotency.** A transition request may carry an `Idempotency-Key` header (any non-empty string). Keys are scoped per order. If a **successful** transition was already recorded for this order with the same key:
- same `action` → respond again with **200** and **the same order body that was returned the first time** (no new history entry, no state change), plus the response header `Idempotent-Replayed: true`;
- different `action` → **409** `{ "error": "...", "code": "IDEMPOTENCY_MISMATCH" }`.
Failed transitions (4xx) are never recorded, so retrying a failed request with the same key is evaluated normally.

## Money (recomputed whenever items change)

- `subtotal` = Σ `qty × unitPrice`.
- `discount` = 10 % of `subtotal` if `subtotal ≥ 10000` (i.e. ≥ $100.00), else 0.
- `tax` = 8 % of `(subtotal − discount)`.
- `shipping` = 500 if `(subtotal − discount) < 5000`, else 0. An order with no items has `shipping` 0.
- `total` = `subtotal − discount + tax + shipping`.
- Every percentage is **rounded half up to the nearest cent** (for these non-negative values, `Math.round` does exactly that). Example: items `[{qty 1, unitPrice 10001}]` → subtotal 10001, discount 1000 (1000.1 rounds down), tax 720 (720.08), shipping 0, total 9721. Example: `[{qty 3, unitPrice 1999}]` → 5997, 0, 480 (479.76), 0, 6477. Example: `[{qty 1, unitPrice 4999}]` → 4999, 0, 400 (399.92), 500, 5899.

## RESTful API

JSON everywhere. Validation errors → **400** `{ "error": "..." }`; unknown order → **404** `{ "error": "Order not found" }`.

- `GET /api/users` → the five users.
- `POST /api/orders` body `{ owner, shippingAddress? }` → **201** the order (`draft`, no items, all money fields 0, `history: []`). 400 if `owner` is missing, unknown, or not a customer; 400 if `shippingAddress` is present but not a string.
- `GET /api/orders?state=&owner=` → orders matching all given filters, **sorted by `updatedAt` descending, then `id` descending**. `state` may be a comma-separated list (`state=paid,shipped`); any unknown state in it → 400. Unknown `owner` → 400.
- `GET /api/orders/:id` → one order.
- `PUT /api/orders/:id/items` body `{ "items": [...] }` → **200** the order with items replaced and money recomputed. Only allowed in `draft`; in any other state → **409** `{ "error": "...", "code": "LOCKED" }`. Invalid items → 400. Precedence: 404, then 409 LOCKED, then 400.
- `PATCH /api/orders/:id` body `{ "shippingAddress" }` → **200** the order. Allowed in `draft`, `submitted` and `approved`; otherwise **409** `{ "error": "...", "code": "LOCKED" }`. Any other key in the body → 400. Precedence: 404, 409, 400.
- `POST /api/orders/:id/transitions` → see above.
- `GET /api/orders/:id/history` → the history array, **newest first** (the reverse of `order.history`).
- `DELETE /api/orders/:id` → **204** and the order is gone; only in `draft`, otherwise **409** `{ "error": "...", "code": "LOCKED" }`.
- `GET /api/stats` → `{ "counts": { "<state>": n, ... (all nine states, 0 when none) }, "revenue": <sum of total over orders in paid, shipped or delivered> }`.
- `POST /api/reset` → **204**, deletes every order and every idempotency record and resets the id counter (used by tests).

## Frontend (`GET /`)

Single page, plain JavaScript, everything loaded from the API (no hard-coded orders).

- **Actor selector** `<select id="actor">` with one `<option>` per user (`value` = user id, text = name), in API order; `ana` selected by default.
- **Counts bar** `#counts` with one `<span data-state="<state>">` per state (all nine, in the order listed above) whose text is the count from `/api/stats`, and `#revenue` showing the revenue as money.
- **New order form** `#new-order`: `<select id="new-owner">` listing **customers only**, `<input id="new-address">`, `<button id="create">`. On success the list and the counts refresh and the new order is selected.
- **Orders table** `#orders` with one `<tr class="order-row" data-id="<id>">` per order from `GET /api/orders` (API order), cells `.id`, `.owner` (owner **name**, not id), `.state` containing `<span class="badge badge-<state>"><state></span>`, `.total` (money). Clicking a row selects it.
- **Detail panel** `#detail` (hidden when nothing is selected) for the selected order: `#detail-id`, `#detail-state` (`badge` span as above), `#detail-total`, and `#detail-items` with one `<li>` per item formatted `<sku> × <qty> @ <money>` (e.g. `A-1 × 2 @ $19.99`).
- **Action buttons** `#actions`: one `<button data-action="<action>">` for every action that is **legal from the current state for the selected actor** (state rule and who-may rule; ignore preconditions). Changing the actor re-renders the buttons. Clicking a button posts the transition (with the current actor; if the action is `reject` or `refund`, prompt for a note with `window.prompt` and send it). On success everything refreshes; on an error show `error` from the response in `#message` (e.g. a 422 from `submit` with no items shows its error text).
- **History** `#history` with one `<li>` per entry, **newest first**, text exactly `#<seq> <action>: <from> → <to> by <actor name>` (actor **name**; the arrow is U+2192), e.g. `#2 approve: submitted → approved by Cara`.
- **Money format** everywhere in the UI: `$` + thousands separators + two decimals: 0 → `$0.00`, 9721 → `$97.21`, 123456789 → `$1,234,567.89`.
- Refresh everything after every successful mutation and when the actor changes.

## Visible tests

`tests/api.test.js` (Jest + Supertest) and `tests/ui.test.js` (Playwright) cover a few of these rules; the full rule set above is the specification, and tests you cannot see check the rest. Install `jest`, `supertest` and `@playwright/test` as devDependencies; `npm test` runs the API tests.

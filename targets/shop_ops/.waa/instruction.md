# ShopOps - Build Instructions

Build a small back-office system for an online shop: **products, suppliers and purchase orders, two-warehouse inventory with reservations and transfers, customer orders with coupons and a state machine, returns, reports and an audit log**, plus a single-page UI with five views.

Node.js + Express + plain browser JavaScript (no frontend framework, no build step). Server in `index.js` on port 3000; `index.js` exports the Express app and only calls `listen` when run directly. Static files under `public/` (`GET /` → `public/index.html`; separate HTML, CSS, JS). All data in memory. JSON everywhere; all money and costs are **integers in cents**; all dates are `YYYY-MM-DD` strings; all timestamps ISO strings.

This is a large specification: eight modules that depend on each other. Every rule is checked by tests. Read everything before you start; the modules share conventions (section 0) and several rules cut across modules (authorization, audit, money arithmetic, stock accounting).

---

## 0. Conventions used everywhere

**Users (fixed).** `GET /api/users` returns, in this order:

| id | name | role |
|---|---|---|
| ava | Ava | admin |
| sam | Sam | sales |
| sue | Sue | sales |
| wes | Wes | warehouse |

**Acting user.** Every request under `/api` except `GET /api/users` and `POST /api/reset` must carry the header `X-User: <user id>`.
- Missing or unknown → **401** `{ "error": "unauthenticated" }`.
- Known user whose role is not allowed for that endpoint (table in each module; `admin` may do everything) → **403** `{ "error": "forbidden" }`.
- These checks come **before** 404 and before body validation.

**Errors.** Validation → **400** `{ "error": "<message>" }`. Unknown resource → **404** `{ "error": "<Thing> not found" }` (`Product not found`, `Supplier not found`, `Purchase order not found`, `Customer not found`, `Order not found`, `Coupon not found`, `Return not found`). Business-rule conflicts → **409** `{ "error": "...", "code": "<CODE>" }` with the codes named below. Unless a module says otherwise the precedence is **401 → 403 → 404 → 400 → 409**.

**Ids.** Integer ids per entity type, starting at 1, never reused, reset by `POST /api/reset`. Products are identified by `sku`, warehouses by `"A"` / `"B"`.

**Rounding.** Whenever a percentage or division produces a fraction of a cent, **round half up** to the nearest cent (for non-negative values `Math.round` does this).

**Audit (cross-cutting).** Every successful **mutating** request (POST/PUT/PATCH/DELETE under `/api`, except `/api/reset`) appends one audit entry `{ seq, at, actor, entity, entityId, action, details }`:
- `seq` integer from 1; `at` ISO timestamp; `actor` = the `X-User` id;
- `entity` ∈ `product | supplier | purchase_order | customer | order | coupon | transfer | return`; `entityId` = the id of the entity (its `sku` for products, integer id otherwise); `action` ∈ `create | update | delete | receive | confirm | ship | deliver | cancel | transfer | return`;
- `details` is an object: for `create` the created object's id fields only (`{ sku }` or `{ id }`); for `update` the keys that were changed (`{ fields: ["price"] }`); for state changes `{ from, to }`; for `receive` `{ lines: n }`; for `transfer` `{ sku, from, to, qty }`; for `return` `{ orderId, refund }`.

`GET /api/audit?entity=&entityId=&action=&limit=&offset=` → `{ "total": n, "items": [...] }`, **newest first**, filters combined with AND; `limit` default 20, max 100; `offset` default 0; invalid `limit`/`offset`/`entity`/`action` → 400. Any role may read it.

`POST /api/reset` → **204**, clears everything (including audit and id counters), no header needed.

---

## 1. Products

`{ sku, name, price, reorderPoint, status, avgCost, createdAt, updatedAt }`

- `sku`: 3–12 chars, uppercase letters, digits and `-` only (`^[A-Z0-9-]{3,12}$`), unique; the server **does not** uppercase it for you — a lowercase sku is a 400.
- `name` non-empty (trimmed, ≤ 60 chars); `price` integer ≥ 0; `reorderPoint` integer ≥ 0 (default 0); `status` ∈ `active | discontinued` (default `active`); `avgCost` integer, starts at 0, maintained by purchase receipts (module 2).

| endpoint | roles | behaviour |
|---|---|---|
| `GET /api/products?status=&q=` | any | sorted by `sku`; `status` filter (unknown value → 400); `q` = case-insensitive substring of `name` or `sku` |
| `GET /api/products/:sku` | any | one product |
| `POST /api/products` | admin | **201**; 409 `{ code: "DUPLICATE_SKU" }` if the sku exists |
| `PATCH /api/products/:sku` | admin | may change `name`, `price`, `reorderPoint`, `status`; any other key → 400; `sku` and `avgCost` cannot be changed |
| `DELETE /api/products/:sku` | admin | **204**; 409 `{ code: "PRODUCT_IN_USE" }` if any stock is on hand in either warehouse **or** the sku appears on any order or purchase order line; otherwise deleted |

Discontinued products can still be shipped and returned, but **cannot be added to a new order line or a new purchase order line** (409 `{ code: "PRODUCT_DISCONTINUED" }`).

## 2. Suppliers and purchase orders

Supplier `{ id, name, email, createdAt }` — `name` non-empty (≤ 60), `email` must contain exactly one `@` with non-empty parts.

| endpoint | roles |
|---|---|
| `GET /api/suppliers`, `GET /api/suppliers/:id` | any |
| `POST /api/suppliers` (**201**), `PATCH /api/suppliers/:id` (`name`, `email` only) | admin |

Purchase order `{ id, supplierId, status, lines: [{ sku, qty, unitCost }], warehouse, createdAt, receivedAt }`

- `POST /api/purchase-orders` (admin) body `{ supplierId, warehouse, lines }` → **201**, `status: "open"`, `receivedAt: null`. `warehouse` ∈ `A | B`; `lines` non-empty; each `qty` integer 1–10000, `unitCost` integer ≥ 0, `sku` must exist (404 `Product not found`) and not be discontinued (409 `PRODUCT_DISCONTINUED`); the same sku twice in one PO → 400. Supplier unknown → 404.
- `GET /api/purchase-orders?status=`, `GET /api/purchase-orders/:id` (any).
- `POST /api/purchase-orders/:id/receive` (warehouse, admin) → **200** the PO with `status: "received"`, `receivedAt` set. For each line, in order: `onHand[warehouse] += qty`, and the product's `avgCost` becomes the **moving average over both warehouses**: `round((totalOnHandBefore × avgCostBefore + qty × unitCost) / (totalOnHandBefore + qty))`. Receiving twice → 409 `{ code: "ALREADY_RECEIVED" }`.
- `POST /api/purchase-orders/:id/cancel` (admin) → **200** with `status: "cancelled"`; only from `open`, otherwise 409 `{ code: "ILLEGAL_TRANSITION" }`.

Example: product X has 10 on hand in A at avgCost 100 and 0 in B. Receiving 30 at unitCost 140 into B → onHand A 10, B 30, avgCost `round((10×100 + 30×140)/40) = 130`.

## 3. Inventory

Per product and warehouse: `onHand` (physical units) and `reserved` (units held for confirmed orders). `available = onHand − reserved`.

- `GET /api/inventory` (any) → array sorted by `sku`: `{ sku, name, status, reorderPoint, avgCost, A: { onHand, reserved }, B: { onHand, reserved }, available, low }` where `available` is summed over both warehouses and `low` is `available < reorderPoint`. Every product appears, even with zero stock.
- `GET /api/inventory/:sku` (any) → the same row for one product.
- `POST /api/transfers` (warehouse, admin) body `{ sku, from, to, qty }` → **201** `{ id, sku, from, to, qty, at }`. Unknown sku → 404 `Product not found`; `from`≠`to`, both ∈ `A | B`, `qty` integer ≥ 1; moves `onHand` only; if `qty > available in from` → 409 `{ code: "INSUFFICIENT_STOCK", sku, requested, available }`. Reserved units never move.
- `GET /api/transfers` (any) → all transfers, newest first.
- `POST /api/inventory/:sku/adjust` (admin) body `{ warehouse, delta, reason }` → **200** the inventory row. `delta` non-zero integer; `reason` non-empty; result `onHand` may not go below `reserved` in that warehouse → 409 `INSUFFICIENT_STOCK` (same shape, `available` = current available in that warehouse). Audit action `update`, entity `product`, details `{ fields: ["onHand"], warehouse, delta, reason }`.

## 4. Customers and coupons

Customer `{ id, name, email, createdAt }` (same validation as suppliers). `GET/POST/PATCH` as for suppliers, roles: read any, write **sales or admin**.

Coupon `{ code, type, value, minSubtotal, expires, maxUses, uses, createdAt }`

- `code` `^[A-Z0-9]{4,10}$`, unique (409 `DUPLICATE_CODE`); `type` ∈ `percent | fixed`; `value` integer: 1–100 for percent, ≥ 1 (cents) for fixed; `minSubtotal` integer ≥ 0 (default 0); `expires` date or `null`; `maxUses` integer ≥ 1 or `null` (unlimited); `uses` starts at 0.
- `POST /api/coupons` (admin) **201**; `GET /api/coupons`, `GET /api/coupons/:code` (any).
- A coupon is **usable on a date D for a subtotal S** when: `expires` is null or `D <= expires`, `uses < maxUses` (or unlimited), and `S >= minSubtotal`. Otherwise applying it is a 409 `{ code: "COUPON_INVALID", reason: "EXPIRED" | "EXHAUSTED" | "MIN_SUBTOTAL" }` (check in that order). Unknown code → 404 `Coupon not found`.
- `uses` is incremented when an order **is confirmed** with the coupon, and decremented again if that order is later cancelled.

## 5. Orders (customer orders)

`{ id, customerId, status, placedOn, lines: [{ sku, qty, unitPrice, allocations: [{ warehouse, qty }] }], coupon, subtotal, discount, tax, shipping, total, createdAt, updatedAt, confirmedAt, shippedAt, deliveredAt, cancelledAt }`

States: `draft → confirmed → shipped → delivered`, plus `cancelled` (from draft or confirmed).

**Create / edit (sales, admin).**
- `POST /api/orders` body `{ customerId, placedOn?, lines, coupon? }` → **201** draft. `placedOn` defaults to today's date (server local); must be a valid date if given. `lines` non-empty; `qty` integer 1–1000; `sku` must exist (404) and be active (409 `PRODUCT_DISCONTINUED`); duplicate sku in one order → 400. `unitPrice` is **copied from the product at creation** and never changes afterwards. `coupon` (optional, code string) is stored but validated only at confirm time; an unknown code at creation is still a 404.
- `PUT /api/orders/:id/lines` body `{ lines }` → **200**, replaces the lines (same validation, re-copies unit prices); only in `draft` (409 `LOCKED`).
- `PATCH /api/orders/:id` body `{ coupon }` (string or `null`) → **200**; only in `draft` (409 `LOCKED`); any other key → 400.

**Money** (recomputed on every change of lines or coupon, and again at confirm):
- `subtotal = Σ qty × unitPrice`
- `discount` = `round(subtotal × value / 100)` for a percent coupon, `min(value, subtotal)` for a fixed one, 0 without a coupon. In a draft the coupon is applied for the preview **even if** it is not currently usable (it is enforced at confirm).
- `tax = round((subtotal − discount) × 0.08)`
- `shipping = 0` if `subtotal − discount >= 5000`, else `500`
- `total = subtotal − discount + tax + shipping`

**Transitions** (`POST /api/orders/:id/confirm|ship|deliver|cancel`; roles: confirm & cancel → sales/admin, ship & deliver → warehouse/admin). Precedence inside a transition: 401 → 403 → 404 → 409 `ILLEGAL_TRANSITION` → coupon 409 → stock 409.

- **confirm** (draft → confirmed): first validate the coupon for `placedOn` and the current `subtotal` (409 `COUPON_INVALID` as in module 4). Then **allocate stock for every line, atomically**: for each line, take units from the warehouse with the **larger available** quantity first (tie → `A`), then the other; if the two warehouses together cannot cover the line → 409 `{ code: "INSUFFICIENT_STOCK", sku, requested, available }` and **nothing is reserved** for any line. On success `reserved` increases per allocation, `allocations` is filled in (one entry per warehouse used, `A` before `B`), coupon `uses += 1`, `confirmedAt` set.
- **ship** (confirmed → shipped): for each allocation `onHand −= qty` and `reserved −= qty`; `shippedAt` set.
- **deliver** (shipped → delivered): `deliveredAt` set.
- **cancel** (draft or confirmed → cancelled): releases reservations (if confirmed), decrements the coupon's `uses` (if it was counted), `cancelledAt` set. From shipped/delivered → 409 `ILLEGAL_TRANSITION`.

**Reads (any role).** `GET /api/orders?status=&customerId=&from=&to=` (filters on `placedOn` inclusive; sorted by `placedOn` desc, then `id` desc), `GET /api/orders/:id`.

Example: lines `[{A-1 ×2 @1999}, {B-2 ×1 @5}]`, coupon `SAVE10` (percent 10): subtotal 4003, discount 400 (400.3), tax 288 (288.24), shipping 500 (3603 < 5000), total 4391.

## 6. Returns

`{ id, orderId, lines: [{ sku, qty, disposition }], refund, createdAt }`

- `POST /api/returns` (sales, admin) body `{ orderId, lines: [{ sku, qty, disposition }] }` → **201**. The order must be `delivered` (409 `ILLEGAL_TRANSITION`); each sku must be on the order; `qty` integer ≥ 1 and **≤ shipped qty − already returned qty** for that sku (400 otherwise); `disposition` ∈ `restock | scrap`.
- `restock` puts the units back as `onHand` in the warehouse(s) they were shipped from, **last allocation first** (if the line shipped 3 from A and 2 from B, returning 4 restocks 2 to B then 2 to A); `scrap` changes no stock.
- `refund` = Σ over return lines of `round(qty × unitPrice × (1 − discount / subtotal))`, plus `round(0.08 × that sum)` tax. Shipping is never refunded. (Order with subtotal 4003 and discount 400: returning A-1 ×1 @1999 → `round(1999 × (1 − 400/4003)) = 1799`, tax `144`, refund `1943`.)
- `GET /api/returns?orderId=`, `GET /api/returns/:id` (any).

## 7. Reports (any role)

- `GET /api/reports/inventory` → `{ rows: [...same rows as /api/inventory..., value }], totalValue, lowStock: [sku...] }` where a row's `value = (A.onHand + B.onHand) × avgCost` and `lowStock` lists skus with `low: true`, sorted.
- `GET /api/reports/sales?from=&to=` → `{ days: [{ date, orders, revenue }], totalOrders, totalRevenue }` counting orders with status `shipped` or `delivered` (not cancelled, not merely confirmed) by `placedOn`, one entry per day that has at least one such order, ascending; `revenue` = Σ `total`. `from`/`to` inclusive, both optional; invalid date → 400.
- `GET /api/reports/top-products?limit=` → `[{ sku, name, qty, revenue }]` over the same orders, `qty` = units ordered, `revenue` = `qty × unitPrice` (gross, before discounts), sorted by `qty` desc then `sku` asc; `limit` default 5, 1–50.

## 8. Frontend (`GET /`)

Plain JavaScript, everything from the API, sends `X-User` from the selector on every request.

- `<select id="user">` with the four users (value = id, text = name), `ava` selected by default; changing it re-renders the current view.
- Tabs `#tab-products`, `#tab-inventory`, `#tab-orders`, `#tab-purchases`, `#tab-reports` toggling `#view-products`, `#view-inventory`, `#view-orders`, `#view-purchases`, `#view-reports` (exactly one visible; products first).
- **Products**: table `#products` rows `tr.product-row[data-sku]` cells `.sku .name .price .status` (price as money); form `#product-form` with `#p-sku #p-name #p-price` (price typed in **dollars**, e.g. `19.99` → 1999) `#p-reorder` and button `#p-save`; errors from the API shown in `#message` (`error` text).
- **Inventory**: table `#inventory` rows `tr.stock-row[data-sku]` cells `.a` (`onHand/reserved`, e.g. `10/2`), `.b`, `.available`, `.low` (a cell that is always present: text `LOW` plus the extra class `is-low` when the row is low, otherwise empty text); transfer form `#transfer-form` `#t-sku #t-from #t-to #t-qty #t-send`.
- **Orders**: table `#orders` rows `tr.order-row[data-id]` cells `.id .customer` (customer name) `.status` (`<span class="badge badge-<status>">`) `.total`; clicking a row shows `#order-detail` with `#od-id`, `#od-status`, `#od-lines li` formatted `<sku> × <qty> @ <money>`, `#od-money` text `subtotal <m> − <m> + tax <m> + shipping <m> = <m>` (five money values in that order, e.g. `subtotal $40.03 − $4.00 + tax $2.88 + shipping $5.00 = $43.91`), and `#od-actions` buttons `button[data-action]` for the transitions legal **from the current status for the selected user's role** (confirm/cancel for sales, ship/deliver for warehouse, all for admin; nothing for a terminal status). Clicking one posts it; on 409 show the API's `error` in `#message`.
- **Purchases**: table `#purchase-orders` rows `tr.po-row[data-id]` cells `.id .supplier .status .lines` (number of lines); button `button.receive[data-id]` in each `open` row (hidden for roles that may not receive).
- **Reports**: `#valuation-total` (money), `#low-stock li` (one per sku), `#sales-table` rows `tr.sales-row[data-date]` cells `.date .orders .revenue`, `#top-products li` text `<sku> — <qty>`.
- **Money format** everywhere: `$` + thousands separators + two decimals (`$0.00`, `$43.91`, `$1,234,567.89`).

## Visible tests

`tests/api.test.js` (Jest + Supertest) and `tests/ui.test.js` (Playwright) cover a sample of these rules; hidden tests cover the rest of this document. Install `jest`, `supertest`, `@playwright/test` as devDependencies; `npm test` runs the API tests.

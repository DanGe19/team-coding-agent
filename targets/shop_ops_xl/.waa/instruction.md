# ShopOps XL - Build Instructions

Build a back-office system for an online shop: **products with price history and scheduled price changes, product bundles, suppliers and purchase orders, two-warehouse inventory with reservations and transfers, customers with loyalty tiers, coupons, customer orders with a state machine and backorders, invoices and payments, shipments with tracking, returns with credit notes, reports, notifications and an audit log**, driven by a simulated clock, plus a single-page UI with eight views.

Node.js + Express + plain browser JavaScript (no frontend framework, no build step). Server in `index.js` on port 3000; `index.js` exports the Express app and only calls `listen` when run directly. Static files under `public/` (`GET /` → `public/index.html`; separate HTML, CSS, JS). All data in memory. JSON everywhere; all money and costs are **integers in cents**; all dates are `YYYY-MM-DD` strings; all timestamps ISO strings.

This is a large specification: sixteen modules that depend on each other. Every rule is checked by tests. Read everything before you start; the modules share conventions (section 0) and several rules cut across modules (authorization, audit, money arithmetic, stock accounting).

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

**Errors.** Validation → **400** `{ "error": "<message>" }`. Unknown resource → **404** `{ "error": "<Thing> not found" }` (`Product not found`, `Supplier not found`, `Purchase order not found`, `Customer not found`, `Order not found`, `Coupon not found`, `Return not found`, `Bundle not found`, `Invoice not found`, `Shipment not found`, `Notification not found`, `Price change not found`). Business-rule conflicts → **409** `{ "error": "...", "code": "<CODE>" }` with the codes named below. Unless a module says otherwise the precedence is **401 → 403 → 404 → 400 → 409**.

**Ids.** Integer ids per entity type, starting at 1, never reused, reset by `POST /api/reset`. Products are identified by `sku`, warehouses by `"A"` / `"B"`.

**Rounding.** Whenever a percentage or division produces a fraction of a cent, **round half up** to the nearest cent (for non-negative values `Math.round` does this).

**Audit (cross-cutting).** Every successful **mutating** request (POST/PUT/PATCH/DELETE under `/api`, except `/api/reset`) appends one audit entry `{ seq, at, actor, entity, entityId, action, details }`:
- `seq` integer from 1; `at` ISO timestamp; `actor` = the `X-User` id;
- `entity` ∈ `product | supplier | purchase_order | customer | order | coupon | transfer | return | bundle | invoice | shipment`; `entityId` = the id of the entity (its `sku` for products and bundles, its `number` for invoices, integer id otherwise); `action` ∈ `create | update | delete | receive | confirm | ship | deliver | cancel | transfer | return | payment | void | event`;
- `details` is an object: for `create` the created object's id fields only (`{ sku }`, `{ id }` or `{ number }`); for `update` the keys that were changed (`{ fields: ["price"] }`); for state changes `{ from, to }`; for `receive` `{ lines: n }`; for `transfer` `{ sku, from, to, qty }`; for `return` `{ orderId, refund }`; for `payment` `{ amount, method }`; for `void` `{ reason }`; for `event` `{ status }`. Reading endpoints, `PUT /api/clock`, and marking notifications read are **not** audited; a scheduled price change that the clock applies **is** audited (module 15).

`GET /api/audit?entity=&entityId=&action=&limit=&offset=` → `{ "total": n, "items": [...] }`, **newest first**, filters combined with AND; `limit` default 20, max 100; `offset` default 0; invalid `limit`/`offset`/`entity`/`action` → 400. Any role may read it.

`POST /api/reset` → **204**, clears everything (including audit, id counters, the clock and notifications), no header needed.

**Today.** Wherever this document says *today*, it means the simulated clock's date (module 9), never the real date.

---

## 1. Products

`{ sku, name, price, reorderPoint, status, avgCost, createdAt, updatedAt }`

- `sku`: 3–12 chars, uppercase letters, digits and `-` only (`^[A-Z0-9-]{3,12}$`), unique; the server **does not** uppercase it for you — a lowercase sku is a 400.
- `name` non-empty (trimmed, ≤ 60 chars); `price` integer ≥ 0; `reorderPoint` integer ≥ 0 (default 0); `status` ∈ `active | discontinued` (default `active`); `avgCost` integer, starts at 0, maintained by purchase receipts (module 2). Every change of `price` (creation included) is recorded in the price history (module 15).

| endpoint | roles | behaviour |
|---|---|---|
| `GET /api/products?status=&q=` | any | sorted by `sku`; `status` filter (unknown value → 400); `q` = case-insensitive substring of `name` or `sku` |
| `GET /api/products/:sku` | any | one product |
| `POST /api/products` | admin | **201**; 409 `{ code: "DUPLICATE_SKU" }` if the sku exists |
| `PATCH /api/products/:sku` | admin | may change `name`, `price`, `reorderPoint`, `status`; any other key → 400; `sku` and `avgCost` cannot be changed |
| `DELETE /api/products/:sku` | admin | **204**; 409 `{ code: "PRODUCT_IN_USE" }` if any stock is on hand in either warehouse, **or** the sku appears on any order or purchase order line, **or** it is a component of a bundle; otherwise deleted |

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

Customer `{ id, name, email, tier, lifetime, createdAt }` (same validation as suppliers; `tier` and `lifetime` are maintained by module 11 and cannot be set or patched — 400). `GET/POST/PATCH` as for suppliers, roles: read any, write **sales or admin**.

Coupon `{ code, type, value, minSubtotal, expires, maxUses, uses, createdAt }`

- `code` `^[A-Z0-9]{4,10}$`, unique (409 `DUPLICATE_CODE`); `type` ∈ `percent | fixed`; `value` integer: 1–100 for percent, ≥ 1 (cents) for fixed; `minSubtotal` integer ≥ 0 (default 0); `expires` date or `null`; `maxUses` integer ≥ 1 or `null` (unlimited); `uses` starts at 0.
- `POST /api/coupons` (admin) **201**; `GET /api/coupons`, `GET /api/coupons/:code` (any).
- A coupon is **usable on a date D for an amount S** (S = the order's `base`, module 5) when: `expires` is null or `D <= expires`, `uses < maxUses` (or unlimited), and `S >= minSubtotal`. Otherwise applying it is a 409 `{ code: "COUPON_INVALID", reason: "EXPIRED" | "EXHAUSTED" | "MIN_SUBTOTAL" }` (check in that order). Unknown code → 404 `Coupon not found`.
- `uses` is incremented when an order **is confirmed** with the coupon, and decremented again if that order is later cancelled.

## 5. Orders (customer orders)

`{ id, customerId, status, placedOn, tierAtOrder, lines: [{ sku, qty, unitPrice, kind, allocations: [{ warehouse, qty }], components: [{ sku, qty, allocations }] }], coupon, subtotal, tierDiscount, discount, tax, shipping, total, invoiceNumber, createdAt, updatedAt, confirmedAt, backorderedAt, shippedAt, deliveredAt, cancelledAt }`

States: `draft → confirmed → shipped → delivered`, plus `backordered` (module 12) and `cancelled` (from draft, backordered or confirmed). `kind` is `product` or `bundle` (module 10); a product line has `components: []`; `invoiceNumber` is `null` until confirmed.

**Create / edit (sales, admin).**
- `POST /api/orders` body `{ customerId, placedOn?, lines, coupon? }` → **201** draft. `placedOn` defaults to *today* (the clock); must be a valid date if given. `lines` non-empty; `qty` integer 1–1000; `sku` must exist as a product **or a bundle** (404 `Product not found`) and be active (409 `PRODUCT_DISCONTINUED`, also for a bundle with a discontinued component); duplicate sku in one order → 400. `unitPrice` is **copied from the product (or computed for the bundle, module 10) at creation** and never changes afterwards. `tierAtOrder` is the customer's tier at creation and never changes afterwards. `coupon` (optional, code string) is stored but validated only at confirm time; an unknown code at creation is still a 404.
- `PUT /api/orders/:id/lines` body `{ lines }` → **200**, replaces the lines (same validation, re-copies unit prices); only in `draft` (409 `LOCKED`).
- `PATCH /api/orders/:id` body `{ coupon }` (string or `null`) → **200**; only in `draft` (409 `LOCKED`); any other key → 400.

**Money** (recomputed on every change of lines or coupon, and again at confirm):
- `subtotal = Σ qty × unitPrice`
- `tierDiscount = round(subtotal × tierRate)`, `tierRate` = 0 / 0.05 / 0.10 for `tierAtOrder` standard / silver / gold (module 11); `base = subtotal − tierDiscount`
- `discount` = `round(base × value / 100)` for a percent coupon, `min(value, base)` for a fixed one, 0 without a coupon. In a draft the coupon is applied for the preview **even if** it is not currently usable (it is enforced at confirm).
- `tax = round((base − discount) × 0.08)`
- `shipping = 0` if `base − discount >= 5000`, else `500`
- `total = base − discount + tax + shipping`

**Transitions** (`POST /api/orders/:id/confirm|ship|deliver|cancel`; roles: confirm & cancel → sales/admin, ship & deliver → warehouse/admin). Precedence inside a transition: 401 → 403 → 404 → 400 (bad body) → 409 `ILLEGAL_TRANSITION` → coupon 409 → stock 409; for ship: `ILLEGAL_TRANSITION` → `UNPAID_INVOICE`; for cancel: `ILLEGAL_TRANSITION` → `HAS_PAYMENTS`.

- **confirm** (draft or backordered → confirmed; body optional `{ allowBackorder: true }`): first validate the coupon for `placedOn` and the current `base` (409 `COUPON_INVALID` as in module 4). Then **allocate stock for every line, atomically**: for a product line, take units from the warehouse with the **larger available** quantity first (tie → `A`), then the other; a bundle line allocates each of its `components` (their `qty` is already multiplied out) by the same rule into `components[i].allocations`; if the two warehouses together cannot cover a line → 409 `{ code: "INSUFFICIENT_STOCK", sku, requested, available }` (for a bundle, `sku` is the component's sku) and **nothing is reserved** for any line — unless the body has `allowBackorder: true`, in which case the order becomes `backordered` (**200**, module 12). On success `reserved` increases per allocation, `allocations` is filled in (one entry per warehouse used, `A` before `B`), coupon `uses += 1`, `confirmedAt` set, and an **invoice is created** (module 13).
- **ship** (confirmed → shipped; body optional `{ carrier, tracking }`): the order's invoice must be `paid`, else 409 `{ code: "UNPAID_INVOICE", due }` (module 13); for each allocation (components' too) `onHand −= qty` and `reserved −= qty`; `shippedAt` set; a **shipment is created** (module 14).
- **deliver** (shipped → delivered): `deliveredAt` set; the customer's `lifetime` and `tier` are updated (module 11); the shipment gets its `delivered` event if it has none (module 14).
- **cancel** (draft, backordered or confirmed → cancelled): releases reservations (if confirmed), decrements the coupon's `uses` (if it was counted), voids the invoice (module 13; 409 `HAS_PAYMENTS` if anything was paid), `cancelledAt` set. From shipped/delivered → 409 `ILLEGAL_TRANSITION`.

**Reads (any role).** `GET /api/orders?status=&customerId=&from=&to=` (filters on `placedOn` inclusive; sorted by `placedOn` desc, then `id` desc), `GET /api/orders/:id`.

Example (standard tier): lines `[{A-1 ×2 @1999}, {B-2 ×1 @5}]`, coupon `SAVE10` (percent 10): subtotal 4003, tierDiscount 0, discount 400 (400.3), tax 288 (288.24), shipping 500 (3603 < 5000), total 4391. The same order for a silver customer: tierDiscount 200 (200.15), base 3803, discount 380 (380.3), tax 274 (273.84), shipping 500, total 4197.

## 6. Returns

`{ id, orderId, lines: [{ sku, qty, disposition }], refund, createdAt }`

- `POST /api/returns` (sales, admin) body `{ orderId, lines: [{ sku, qty, disposition }] }` → **201**. The order must be `delivered` (409 `ILLEGAL_TRANSITION`); each sku must be on the order; `qty` integer ≥ 1 and **≤ shipped qty − already returned qty** for that sku (400 otherwise); `disposition` ∈ `restock | scrap`.
- `restock` puts the units back as `onHand` in the warehouse(s) they were shipped from, **last allocation first** (if the line shipped 3 from A and 2 from B, returning 4 restocks 2 to B then 2 to A); `scrap` changes no stock.
- `refund` = Σ over return lines of `round(qty × unitPrice × (1 − (tierDiscount + discount) / subtotal))`, plus `round(0.08 × that sum)` tax. Shipping is never refunded. Each return adds a **credit note** to the order's invoice (module 13). A bundle line is returned as whole bundles (`qty` = bundles); `restock` puts every component back, last allocation first per component; `scrap` changes no stock. (Order with subtotal 4003 and discount 400: returning A-1 ×1 @1999 → `round(1999 × (1 − 400/4003)) = 1799`, tax `144`, refund `1943`.)
- `GET /api/returns?orderId=`, `GET /api/returns/:id` (any).

## 7. Reports (any role)

- `GET /api/reports/inventory` → `{ rows: [...same rows as /api/inventory..., value }], totalValue, lowStock: [sku...] }` where a row's `value = (A.onHand + B.onHand) × avgCost` and `lowStock` lists skus with `low: true`, sorted.
- `GET /api/reports/sales?from=&to=` → `{ days: [{ date, orders, revenue }], totalOrders, totalRevenue }` counting orders with status `shipped` or `delivered` (not cancelled, not backordered, not merely confirmed) by `placedOn`, one entry per day that has at least one such order, ascending; `revenue` = Σ `total`. `from`/`to` inclusive, both optional; invalid date → 400.
- `GET /api/reports/top-products?limit=` → `[{ sku, name, qty, revenue }]` over the same orders, one row per order-line sku (a bundle counts under its own sku and name, not its components), `qty` = units ordered, `revenue` = `qty × unitPrice` (gross, before discounts), sorted by `qty` desc then `sku` asc; `limit` default 5, 1–50.
- `GET /api/reports/receivables` → `{ invoices, billed, paid, credited, outstanding }` over invoices whose status is not `void`: `invoices` = count, `billed` = Σ `amount`, `paid` = Σ `paid`, `credited` = Σ `credited`, `outstanding = billed − paid`.

## 8. Frontend (`GET /`)

Plain JavaScript, everything from the API, sends `X-User` from the selector on every request.

- `<select id="user">` with the four users (value = id, text = name), `ava` selected by default; changing it re-renders the current view.
- Tabs `#tab-products`, `#tab-inventory`, `#tab-orders`, `#tab-purchases`, `#tab-reports`, `#tab-bundles`, `#tab-invoices`, `#tab-notifications` toggling the matching `#view-…` (exactly one visible; products first).
- **Products**: table `#products` rows `tr.product-row[data-sku]` cells `.sku .name .price .status` (price as money); form `#product-form` with `#p-sku #p-name #p-price` (price typed in **dollars**, e.g. `19.99` → 1999) `#p-reorder` and button `#p-save`; errors from the API shown in `#message` (`error` text).
- **Inventory**: table `#inventory` rows `tr.stock-row[data-sku]` cells `.a` (`onHand/reserved`, e.g. `10/2`), `.b`, `.available`, `.low` (a cell that is always present: text `LOW` plus the extra class `is-low` when the row is low, otherwise empty text); transfer form `#transfer-form` `#t-sku #t-from #t-to #t-qty #t-send`.
- **Orders**: table `#orders` rows `tr.order-row[data-id]` cells `.id .customer` (customer name) `.status` (`<span class="badge badge-<status>">`) `.total`; clicking a row shows `#order-detail` with `#od-id`, `#od-status`, `#od-lines li` formatted `<sku> × <qty> @ <money>`, `#od-money` text `subtotal <m> − <m> − <m> + tax <m> + shipping <m> = <m>` (six money values: subtotal, tierDiscount, discount, tax, shipping, total; e.g. `subtotal $40.03 − $0.00 − $4.00 + tax $2.88 + shipping $5.00 = $43.91`), `#od-invoice` (text `<number> · <status> · paid <m> of <m>`, or `no invoice`), and `#od-actions` buttons `button[data-action]` for the transitions legal **from the current status for the selected user's role** (confirm/cancel for sales, ship/deliver for warehouse, all for admin; from `backordered`: confirm and cancel; nothing for a terminal status). Clicking one posts it; on 409 show the API's `error` in `#message`.
- **Purchases**: table `#purchase-orders` rows `tr.po-row[data-id]` cells `.id .supplier .status .lines` (number of lines); button `button.receive[data-id]` in each `open` row (hidden for roles that may not receive).
- **Reports**: `#valuation-total` (money), `#low-stock li` (one per sku), `#sales-table` rows `tr.sales-row[data-date]` cells `.date .orders .revenue`, `#top-products li` text `<sku> — <qty>`.
- **Money format** everywhere: `$` + thousands separators + two decimals (`$0.00`, `$43.91`, `$1,234,567.89`).

---

## 9. Simulated clock

The server keeps one simulated date, *today*. It starts at the real date and `POST /api/reset` puts it back there.

- `GET /api/clock` (any) → `{ "today": "YYYY-MM-DD" }`.
- `PUT /api/clock` (admin) body `{ "today": "YYYY-MM-DD" }` → **200** `{ today, applied }`. Invalid date, or a date **before** the current today → 400 (the same date is allowed and applies nothing new). Moving the clock applies every pending price change whose `effective` ≤ the new date (module 15); `applied` is how many were applied. The call itself is not audited.
- *Today* is used for: the default `placedOn` of a new order, the `effective` date of price-history entries, validating and applying scheduled price changes. Coupon expiry keeps using the order's `placedOn`.

## 10. Bundles

A bundle is a sellable sku assembled from products. `{ sku, name, components: [{ sku, qty }], discountPct, price, availability, status, createdAt }`

- `POST /api/bundles` (admin) body `{ sku, name, components, discountPct? }` → **201**. `sku` follows the product sku rule and must not collide with any product or bundle (409 `DUPLICATE_SKU`); `name` as for products; `components` 1–10 entries, each `sku` an existing **product** (404 `Product not found`; a bundle sku as component → 400), `qty` integer 1–100, no duplicate component sku (400); `discountPct` integer 0–50, default 0.
- `price` and `availability` and `status` are **computed on every read**: `price = round((Σ component.qty × product.price) × (1 − discountPct / 100))`; `availability = min over components of floor(available(component) / component.qty)` with `available` summed over both warehouses; `status` = `discontinued` if any component is discontinued, else `active`.
- `GET /api/bundles` (any; sorted by sku), `GET /api/bundles/:sku` (any; 404 `Bundle not found`), `DELETE /api/bundles/:sku` (admin) → **204**; 409 `PRODUCT_IN_USE` if any order line references the bundle. Audit entity `bundle`, entityId = sku, actions `create` / `delete`.
- An order line whose `sku` is a bundle gets `kind: "bundle"`, `unitPrice` = the bundle's price at creation, `allocations: []` and `components: [{ sku, qty: component.qty × line.qty, allocations: [] }]` in the bundle's component order. Bundles never hold stock and never appear in `/api/inventory`.

## 11. Customer tiers

- `tier` ∈ `standard | silver | gold`, `lifetime` = integer cents. New customers: `standard`, 0.
- When an order is **delivered** (by `POST /api/orders/:id/deliver` or by a shipment `delivered` event): `lifetime += order.total`, then `tier` = `gold` if `lifetime ≥ 200000`, else `silver` if `lifetime ≥ 50000`, else unchanged (tiers never go down; cancellations and returns do not touch `lifetime`). Audit: entity `customer`, action `update`, details `{ fields: ["lifetime", "tier"] }` (always both keys), actor = whoever delivered.
- `tierAtOrder` (module 5) is the customer's tier when the order was created and is what the order's money uses, even if the customer is upgraded later.

## 12. Backorders

- `POST /api/orders/:id/confirm` with body `{ "allowBackorder": true }` on an order that cannot be fully allocated → **200**, `status: "backordered"`, `backorderedAt` set, nothing reserved, coupon `uses` unchanged, no invoice. Without `allowBackorder` the 409 `INSUFFICIENT_STOCK` stands. When allocation succeeds, `allowBackorder` changes nothing. Entering `backordered` from `draft` is audited as entity `order`, action `update`, details `{ fields: ["status"], from: "draft", to: "backordered" }`.
- A `backordered` order may be confirmed again (sales/admin): allocated if stock now allows (→ `confirmed`, invoice created), else 409 `INSUFFICIENT_STOCK` (or **200** and still `backordered` with `allowBackorder` true). It may be cancelled. Its lines and coupon are locked (409 `LOCKED`).
- **Auto-fill on receipt.** After `POST /api/purchase-orders/:id/receive` has added the stock, try every `backordered` order in **ascending id** order: one whose coupon is still usable and that can now be fully allocated is confirmed exactly as a manual confirm (reservations, coupon `uses`, invoice, `confirmedAt`), with audit `{ actor: <the receiver>, entity: "order", action: "confirm", details: { from: "backordered", to: "confirmed", purchaseOrderId } }` and a `backorder_filled` notification to `sales` (module 16). An order that still cannot be allocated, or whose coupon is no longer usable, stays `backordered`. Orders are tried in sequence, so an earlier order can take stock a later one needed. The receive response is still the purchase order.
- `backordered` orders appear in `GET /api/orders` (and `?status=backordered`) but in no report.

## 13. Invoices and payments

`{ number, orderId, amount, paid, credited, status, payments: [{ id, amount, method, at }], creditNotes: [{ id, returnId, amount }], createdAt, voidedAt }`

- Created when an order becomes `confirmed` (manually or by auto-fill): `number` = `INV-` + a 4-digit counter from `INV-0001` (never reused; reset by `/api/reset`), `amount` = the order's `total` at that moment, `paid` 0, `credited` 0, `status: "unpaid"`, `voidedAt: null`. The order's `invoiceNumber` is set. Audit entity `invoice`, entityId = number, action `create`, details `{ number }`, actor = whoever confirmed (the receiver, for auto-fill).
- `POST /api/invoices/:number/payments` (sales, admin) body `{ amount, method }` → **201** the invoice. `amount` integer ≥ 1 and `method` ∈ `card | transfer | cash` (400 otherwise); a `void` invoice → 409 `{ code: "VOID" }`; `paid + amount > amount` → 409 `{ code: "OVERPAYMENT", due }` with `due = amount − paid`. Precedence 404 → 400 → 409 VOID → 409 OVERPAYMENT. Payment ids count from 1 per invoice. `status` becomes `paid` when `paid == amount`, else `partial`. Audit action `payment`, details `{ amount, method }`. When the invoice becomes `paid`, an `invoice_paid` notification goes to `warehouse` (module 16).
- **Ship** requires the invoice to be `paid`: 409 `{ code: "UNPAID_INVOICE", due }`.
- **Cancel** of a `confirmed` order: if the invoice has `paid > 0` → 409 `{ code: "HAS_PAYMENTS" }` and nothing changes; otherwise the invoice becomes `void` (`voidedAt` set, audit action `void`, details `{ reason: "order_cancelled" }`) and the order is cancelled.
- A **return** adds `{ id, returnId, amount: refund }` to `creditNotes` (ids from 1 per invoice) and `credited += refund`; `status` is unaffected.
- `GET /api/invoices?status=` (any; sorted by `number`; unknown status → 400), `GET /api/invoices/:number` (404 `Invoice not found`), `GET /api/orders/:id/invoice` (404 `Order not found` for an unknown order; 404 `Invoice not found` when the order has none).

## 14. Shipments and tracking

`{ id, orderId, carrier, tracking, events: [{ status, at }], createdAt }`

- Created by **ship**. The ship body may give `carrier` ∈ `ups | fedex | dhl` (default `ups`) and `tracking` (non-empty string; default `TRK-` + the order id zero-padded to 6 digits, e.g. `TRK-000007`); an invalid carrier or a `tracking` that is not a non-empty string → 400. `events` starts as `[{ status: "picked_up", at }]`. Audit entity `shipment`, action `create`, details `{ id }`, actor = whoever shipped (besides the order's own `ship` entry).
- `POST /api/shipments/:id/events` (warehouse, admin) body `{ status }` → **200** the shipment. `status` ∈ `in_transit | delivered` (400 otherwise); the sequence must be `picked_up → in_transit → delivered`: a repeated or skipped status → 409 `{ code: "ILLEGAL_TRANSITION", from: <last status> }`. Audit on the shipment: action `event`, details `{ status }`. A `delivered` event **delivers the order** exactly as `POST /api/orders/:id/deliver` would (deliveredAt, lifetime and tier, the order's own `deliver` audit entry with the same actor, `order_delivered` notification).
- `POST /api/orders/:id/deliver` on a shipped order appends the missing events to its shipment (`in_transit` first if absent, then `delivered`), each with its `event` audit entry.
- `GET /api/shipments?orderId=` (any; newest first), `GET /api/shipments/:id` (404 `Shipment not found`).

## 15. Price history and scheduled changes

- `GET /api/products/:sku/price-history` (any) → `[{ price, effective, by }]` oldest first. Creating a product adds the first entry (`effective` = today, `by` = the creator's id). A `PATCH` that changes `price` adds an entry (`effective` = today, `by` = the patcher's id); a PATCH that sets the same price adds nothing. A scheduled change applied by the clock adds an entry with `effective` = its scheduled date and `by` = `"scheduler"`.
- `POST /api/products/:sku/price-changes` (admin) body `{ price, effective }` → **201** `{ id, sku, price, effective, status: "pending" }`. `price` integer ≥ 0; `effective` a valid date **strictly after today** (400 otherwise); a second pending change for the same sku and date → 409 `DUPLICATE_SCHEDULE`. Ids count from 1 across all products. Audit entity `product`, action `update`, details `{ fields: ["priceChanges"], priceChangeId }`.
- `GET /api/products/:sku/price-changes` (any) → that sku's **pending** changes, ascending by `effective`. `DELETE /api/products/:sku/price-changes/:id` (admin) → **204**; unknown, applied, or belonging to another sku → 404 `Price change not found`.
- When `PUT /api/clock` moves today to `D`, every pending change with `effective ≤ D` is applied in ascending (`effective`, `id`) order: product `price` set, `updatedAt` set, history entry added, change `status` → `applied`, audit `{ actor: <who set the clock>, entity: "product", entityId: sku, action: "update", details: { fields: ["price"], scheduled: true, priceChangeId } }`. Existing orders keep their `unitPrice`; bundle prices change automatically because they are computed on read.

## 16. Notifications

`{ id, at, role, type, message, read, ref: { entity, id } }` — addressed to a **role**; anyone with that role may read it.

Created by: an order becoming `confirmed` (manual or auto-fill) → role `warehouse`, type `order_confirmed`, ref `{ entity: "order", id }`; a backorder auto-filled → `sales`, `backorder_filled`, ref order (in addition to the `order_confirmed` one); an invoice becoming `paid` → `warehouse`, `invoice_paid`, ref `{ entity: "invoice", id: number }`; an order delivered (either way) → `sales`, `order_delivered`, ref order; a product whose **physical stock** (`onHand` summed over both warehouses — reservations do not count here) goes from `≥ reorderPoint` to `< reorderPoint` as the result of a ship or an adjustment → `admin`, `low_stock`, ref `{ entity: "product", id: sku }` (one per crossing, not per request; a transfer moves stock between warehouses and never triggers it). `message` is free text; `read` starts `false`.

- `GET /api/notifications?unread=true` (any) → the **caller's role's** notifications, newest first; with `unread=true` only unread ones. Admin sees only `admin` notifications.
- `POST /api/notifications/:id/read` (any) → **200** the notification with `read: true` (idempotent); a notification of another role → 403; unknown → 404 `Notification not found`.
- Notifications are not audited.

### Frontend additions (module 8 continues to apply)

- **Header**: `#today` shows the clock date; `#clock-date` input and `#clock-set` button call `PUT /api/clock` (both hidden unless the selected user is admin); `#notif-count` shows the number of unread notifications for the selected user's role (`0` when none), refreshed after every action and on user change.
- **Bundles** `#view-bundles`: table `#bundles` rows `tr.bundle-row[data-sku]` cells `.sku .name .price` (money) `.availability .status`.
- **Invoices** `#view-invoices`: table `#invoices` rows `tr.invoice-row[data-number]` cells `.number .order .amount .paid .credited .status` (money for the three amounts); form `#pay-form` with `#pay-number`, `#pay-amount` (dollars, like the product price), `#pay-method` (`card|transfer|cash`) and button `#pay-send`; errors in `#message`; the table refreshes after a payment.
- **Notifications** `#view-notifications`: list `#notifications` with `li.notification[data-id]` (class `unread` while unread) containing `.type`, `.message` and a `button.mark-read` (absent once read); clicking it posts the read and refreshes the list and `#notif-count`.
- **Orders** detail: `#od-invoice` as in module 8; the `ship` button posts with no body (defaults apply).
- **Inventory**: unchanged; bundles do not appear in `#inventory`.

## Visible tests

`tests/api.test.js` (Jest + Supertest) and `tests/ui.test.js` (Playwright) cover a sample of these rules; hidden tests cover the rest of this document. Install `jest`, `supertest`, `@playwright/test` as devDependencies; `npm test` runs the API tests.

const { test, expect } = require('@playwright/test');
const BASE = 'http://localhost:3000';
const H = (u) => ({ 'X-User': u, 'Content-Type': 'application/json' });
const post = (request, u, url, data) => request.post(`${BASE}${url}`, { headers: H(u), data });
async function payInvoice(request, orderId) { const i = await (await request.get(`${BASE}/api/orders/${orderId}/invoice`, { headers: H('sam') })).json(); await post(request, 'sam', `/api/invoices/${i.number}/payments`, { amount: i.amount - i.paid, method: 'card' }); }

async function seed(request) {
  await post(request, 'ava', '/api/products', { sku: 'A-1', name: 'Widget', price: 1999, reorderPoint: 5 });
  await post(request, 'ava', '/api/products', { sku: 'B-2', name: 'Gadget', price: 5 });
  await post(request, 'ava', '/api/suppliers', { name: 'Acme', email: 'po@acme.test' });
  await post(request, 'sam', '/api/customers', { name: 'Cora', email: 'cora@x.test' });
  await post(request, 'ava', '/api/coupons', { code: 'SAVE10', type: 'percent', value: 10 });
  await post(request, 'ava', '/api/purchase-orders', { supplierId: 1, warehouse: 'A', lines: [{ sku: 'A-1', qty: 10, unitCost: 1000 }, { sku: 'B-2', qty: 50, unitCost: 2 }] });
  await post(request, 'wes', '/api/purchase-orders/1/receive');
  await post(request, 'ava', '/api/purchase-orders', { supplierId: 1, warehouse: 'B', lines: [{ sku: 'A-1', qty: 3, unitCost: 1000 }] });
}

test.beforeEach(async ({ request }) => { await request.post(`${BASE}/api/reset`); });

const ALL = ['products', 'inventory', 'orders', 'purchases', 'reports', 'bundles', 'invoices', 'notifications'];
test('all eight tabs exist; switching keeps exactly one view visible; X-User follows the selector', async ({ page, request }) => {
  await seed(request);
  await page.goto(BASE);
  // a view counts as shown when it is neither [hidden] nor display:none (an empty list may have no height)
  const shown = () => page.evaluate((all) => all.filter(w => { const el = document.querySelector(`#view-${w}`); return el && !el.hidden && getComputedStyle(el).display !== 'none' && getComputedStyle(el).visibility !== 'hidden'; }), ALL);
  for (const v of ALL) {
    await page.locator(`#tab-${v}`).click();
    await expect.poll(shown).toEqual([v]);
  }
  // the page sends the selected user: switch to wes and create a product -> 403 error shown
  await page.locator('#tab-products').click();
  await page.locator('#user').selectOption('wes');
  await page.locator('#p-sku').fill('Z-9'); await page.locator('#p-name').fill('Nope'); await page.locator('#p-price').fill('1.00');
  await page.locator('#p-save').click();
  await expect(page.locator('#message')).toHaveText('forbidden');
  await expect(page.locator('#products .product-row')).toHaveCount(2);
});

test('inventory: reserved units shown per warehouse after a confirm; transfer form moves stock and shows 409 text', async ({ page, request }) => {
  await seed(request);
  const o = await (await post(request, 'sam', '/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 4 }] })).json();
  await post(request, 'sam', `/api/orders/${o.id}/confirm`);
  await page.goto(BASE);
  await page.locator('#tab-inventory').click();
  const row = page.locator('#inventory .stock-row[data-sku="A-1"]');
  await expect(row.locator('.a')).toHaveText('10/4');
  await expect(row.locator('.b')).toHaveText('0/0');
  await expect(row.locator('.available')).toHaveText('6');
  await expect(row.locator('.low')).toHaveText('');
  await expect(row.locator('.low')).not.toHaveClass(/is-low/);
  await expect(page.locator('#inventory .stock-row[data-sku="B-2"] .low')).toHaveText('');
  await page.locator('#t-sku').fill('A-1'); await page.locator('#t-from').selectOption('A'); await page.locator('#t-to').selectOption('B'); await page.locator('#t-qty').fill('7');
  await page.locator('#t-send').click();
  await expect(page.locator('#message')).not.toHaveText('');
  const err = await (await post(request, 'wes', '/api/transfers', { sku: 'A-1', from: 'A', to: 'B', qty: 7 })).json();
  await expect(page.locator('#message')).toHaveText(err.error);
  await page.locator('#t-qty').fill('6');
  await page.locator('#t-send').click();
  await expect(row.locator('.a')).toHaveText('4/4');
  await expect(row.locator('.b')).toHaveText('6/0');
  await expect(row.locator('.low')).toHaveText('');
});

test('orders: list, detail money line, role-dependent action buttons, clicking actions', async ({ page, request }) => {
  await seed(request);
  const o = await (await post(request, 'sam', '/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 2 }, { sku: 'B-2', qty: 1 }], coupon: 'SAVE10' })).json();
  await page.goto(BASE);
  await page.locator('#tab-orders').click();
  const row = page.locator(`#orders .order-row[data-id="${o.id}"]`);
  await expect(row.locator('.customer')).toHaveText('Cora');
  await expect(row.locator('.status .badge')).toHaveClass(/badge-draft/);
  await expect(row.locator('.total')).toHaveText('$43.91');
  await row.click();
  await expect(page.locator('#order-detail')).toBeVisible();
  await expect(page.locator('#od-lines li')).toHaveText(['A-1 × 2 @ $19.99', 'B-2 × 1 @ $0.05']);
  await expect(page.locator('#od-money')).toHaveText('subtotal $40.03 − $0.00 − $4.00 + tax $2.88 + shipping $5.00 = $43.91');
  await expect(page.locator('#od-invoice')).toHaveText('no invoice');
  const actions = async () => (await page.locator('#od-actions button').evaluateAll(els => els.map(e => e.dataset.action))).sort();
  await expect.poll(actions).toEqual(['cancel', 'confirm']);          // ava (admin) on draft
  await page.locator('#user').selectOption('wes');
  await expect.poll(actions).toEqual([]);                             // warehouse cannot confirm/cancel
  await page.locator('#user').selectOption('sam');
  await expect.poll(actions).toEqual(['cancel', 'confirm']);
  await page.locator('#od-actions button[data-action="confirm"]').click();
  await expect(page.locator('#od-status')).toContainText('confirmed');
  await expect(page.locator('#od-invoice')).toHaveText('INV-0001 · unpaid · paid $0.00 of $43.91');
  await expect.poll(actions).toEqual(['cancel']);                     // sales on confirmed: only cancel
  await page.locator('#user').selectOption('wes');
  await expect.poll(actions).toEqual(['ship']);
  await page.locator('#od-actions button[data-action="ship"]').click();   // unpaid -> 409 shown
  const gate = await (await post(request, 'wes', `/api/orders/${o.id}/ship`)).json();
  await expect(page.locator('#message')).toHaveText(gate.error);
  await payInvoice(request, o.id);
  await page.locator('#od-actions button[data-action="ship"]').click();
  await expect(row.locator('.status .badge')).toHaveClass(/badge-shipped/);
  await expect.poll(actions).toEqual(['deliver']);
  await page.locator('#od-actions button[data-action="deliver"]').click();
  await expect.poll(actions).toEqual([]);
  const got = await (await request.get(`${BASE}/api/orders/${o.id}`, { headers: H('sam') })).json();
  expect(got.status).toBe('delivered');
});

test('orders: a 409 from confirm shows the API error in #message', async ({ page, request }) => {
  await seed(request);
  const o = await (await post(request, 'sam', '/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 50 }] })).json();
  await page.goto(BASE);
  await page.locator('#tab-orders').click();
  await page.locator(`#orders .order-row[data-id="${o.id}"]`).click();
  await page.locator('#od-actions button[data-action="confirm"]').click();
  const err = await (await post(request, 'sam', `/api/orders/${o.id}/confirm`)).json();
  await expect(page.locator('#message')).toHaveText(err.error);
  await expect(page.locator('#od-status')).toContainText('draft');
});

test('purchases: rows, receive button only for roles that may receive; receiving updates inventory', async ({ page, request }) => {
  await seed(request);
  await page.goto(BASE);
  await page.locator('#tab-purchases').click();
  await expect(page.locator('#purchase-orders .po-row')).toHaveCount(2);
  const r1 = page.locator('#purchase-orders .po-row[data-id="1"]');
  await expect(r1.locator('.supplier')).toHaveText('Acme');
  await expect(r1.locator('.status')).toHaveText('received');
  await expect(r1.locator('.lines')).toHaveText('2');
  await expect(r1.locator('button.receive')).toBeHidden();                // received row: no usable button
  const r2 = page.locator('#purchase-orders .po-row[data-id="2"]');
  await expect(r2.locator('button.receive')).toBeVisible();            // ava may receive
  await page.locator('#user').selectOption('sam');
  await expect(r2.locator('button.receive')).toBeHidden();             // sales may not (spec: hidden; not-rendered or hidden attr both ok)
  await page.locator('#user').selectOption('wes');
  await r2.locator('button.receive').click();
  await expect(r2.locator('.status')).toHaveText('received');
  await page.locator('#tab-inventory').click();
  await expect(page.locator('#inventory .stock-row[data-sku="A-1"] .b')).toHaveText('3/0');
});

test('reports: valuation with thousands separators, low stock list, sales rows, top products', async ({ page, request }) => {
  await seed(request);
  await post(request, 'wes', '/api/purchase-orders/2/receive');      // A-1: 13 units @ 1000 = 13000; B-2: 50 @ 2 = 100
  await post(request, 'ava', '/api/products', { sku: 'C-3', name: 'Gizmo', price: 100, reorderPoint: 1 });
  const mk = async (lines, placedOn) => (await (await post(request, 'sam', '/api/orders', { customerId: 1, lines, placedOn })).json()).id;
  const a = await mk([{ sku: 'A-1', qty: 2 }], '2026-03-01');       // 3998+320+500 = 4818
  const b = await mk([{ sku: 'B-2', qty: 10 }], '2026-03-02');      // 50+4+500 = 554
  for (const id of [a, b]) { await post(request, 'sam', `/api/orders/${id}/confirm`); await payInvoice(request, id); await post(request, 'wes', `/api/orders/${id}/ship`); }
  await page.goto(BASE);
  await page.locator('#tab-reports').click();
  await expect(page.locator('#valuation-total')).toHaveText('$110.80');   // 11 A-1 left × 1000 + 40 B-2 × 2 = 11080
  await expect(page.locator('#low-stock li')).toHaveText(['C-3']);
  await expect(page.locator('#sales-table .sales-row')).toHaveCount(2);
  await expect(page.locator('#sales-table .sales-row[data-date="2026-03-01"] .revenue')).toHaveText('$48.18');
  await expect(page.locator('#sales-table .sales-row[data-date="2026-03-02"] .orders')).toHaveText('1');
  await expect(page.locator('#top-products li')).toHaveText(['B-2 — 10', 'A-1 — 2']);
});

test('header: clock visible to admin only and settable; notification badge follows the role', async ({ page, request }) => {
  await seed(request);
  const o = await (await post(request, 'sam', '/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 1 }] })).json();
  await post(request, 'sam', `/api/orders/${o.id}/confirm`);            // warehouse gets order_confirmed
  await page.goto(BASE);
  const today = (await (await request.get(`${BASE}/api/clock`, { headers: H('sam') })).json()).today;
  await expect(page.locator('#today')).toHaveText(today);
  await expect(page.locator('#clock-set')).toBeVisible();
  await expect(page.locator('#notif-count')).toHaveText('0');
  await page.locator('#user').selectOption('wes');
  await expect(page.locator('#clock-set')).toBeHidden();
  await expect(page.locator('#notif-count')).toHaveText('1');
  await page.locator('#user').selectOption('ava');
  await page.locator('#clock-date').fill('2040-06-01');
  await page.locator('#clock-set').click();
  await expect(page.locator('#today')).toHaveText('2040-06-01');
  expect((await (await request.get(`${BASE}/api/clock`, { headers: H('sam') })).json()).today).toBe('2040-06-01');
});

test('bundles and invoices views; recording a payment updates the table and the order detail', async ({ page, request }) => {
  await seed(request);
  await post(request, 'ava', '/api/bundles', { sku: 'KIT-1', name: 'Starter kit', components: [{ sku: 'A-1', qty: 2 }, { sku: 'B-2', qty: 10 }], discountPct: 10 });
  const o = await (await post(request, 'sam', '/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 1 }] })).json();   // 2659
  await post(request, 'sam', `/api/orders/${o.id}/confirm`);
  await page.goto(BASE);
  await page.locator('#tab-bundles').click();
  const br = page.locator('#bundles .bundle-row[data-sku="KIT-1"]');
  await expect(br.locator('.price')).toHaveText('$36.43');
  await expect(br.locator('.availability')).toHaveText('4');     // A-1: 10 - 1 reserved = 9 -> floor(9/2) = 4; B-2: 50/10 = 5
  await page.locator('#tab-invoices').click();
  const ir = page.locator('#invoices .invoice-row[data-number="INV-0001"]');
  await expect(ir.locator('.amount')).toHaveText('$26.59');
  await expect(ir.locator('.status')).toHaveText('unpaid');
  await page.locator('#pay-number').fill('INV-0001'); await page.locator('#pay-amount').fill('10.00'); await page.locator('#pay-method').selectOption('cash');
  await page.locator('#pay-send').click();
  await expect(ir.locator('.paid')).toHaveText('$10.00');
  await expect(ir.locator('.status')).toHaveText('partial');
  await page.locator('#pay-amount').fill('100.00');
  await page.locator('#pay-send').click();
  const err = await (await post(request, 'sam', '/api/invoices/INV-0001/payments', { amount: 10000, method: 'cash' })).json();
  await expect(page.locator('#message')).toHaveText(err.error);
  await page.locator('#pay-amount').fill('16.59');
  await page.locator('#pay-send').click();
  await expect(ir.locator('.status')).toHaveText('paid');
  await page.locator('#tab-orders').click();
  await page.locator(`#orders .order-row[data-id="${o.id}"]`).click();
  await expect(page.locator('#od-invoice')).toHaveText('INV-0001 · paid · paid $26.59 of $26.59');
});

test('notifications view: list for the role, mark read clears the badge', async ({ page, request }) => {
  await seed(request);
  const o = await (await post(request, 'sam', '/api/orders', { customerId: 1, lines: [{ sku: 'B-2', qty: 1 }] })).json();
  await post(request, 'sam', `/api/orders/${o.id}/confirm`);
  await payInvoice(request, o.id);                                          // warehouse: order_confirmed + invoice_paid
  await page.goto(BASE);
  await page.locator('#user').selectOption('wes');
  await expect(page.locator('#notif-count')).toHaveText('2');
  await page.locator('#tab-notifications').click();
  const items = page.locator('#notifications li.notification');
  await expect(items).toHaveCount(2);
  await expect(items.first().locator('.type')).toHaveText('invoice_paid');
  await expect(items.first()).toHaveClass(/unread/);
  await items.first().locator('button.mark-read').click();
  await expect(page.locator('#notif-count')).toHaveText('1');
  await expect(items.first()).not.toHaveClass(/unread/);
  await expect(items.first().locator('button.mark-read')).toHaveCount(0);
  await page.locator('#user').selectOption('sam');
  await expect(page.locator('#notifications li.notification')).toHaveCount(0);
  await expect(page.locator('#notif-count')).toHaveText('0');
});

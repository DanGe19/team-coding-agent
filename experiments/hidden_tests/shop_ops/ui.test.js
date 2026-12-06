const { test, expect } = require('@playwright/test');
const BASE = 'http://localhost:3000';
const H = (u) => ({ 'X-User': u, 'Content-Type': 'application/json' });
const post = (request, u, url, data) => request.post(`${BASE}${url}`, { headers: H(u), data });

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

test('all five tabs exist; switching keeps exactly one view visible; X-User follows the selector', async ({ page, request }) => {
  await seed(request);
  await page.goto(BASE);
  for (const v of ['products', 'inventory', 'orders', 'purchases', 'reports']) {
    await page.locator(`#tab-${v}`).click();
    for (const w of ['products', 'inventory', 'orders', 'purchases', 'reports']) {
      if (w === v) await expect(page.locator(`#view-${w}`)).toBeVisible(); else await expect(page.locator(`#view-${w}`)).toBeHidden();
    }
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
  await expect(page.locator('#od-money')).toHaveText('subtotal $40.03 − $4.00 + tax $2.88 + shipping $5.00 = $43.91');
  const actions = async () => (await page.locator('#od-actions button').evaluateAll(els => els.map(e => e.dataset.action))).sort();
  await expect.poll(actions).toEqual(['cancel', 'confirm']);          // ava (admin) on draft
  await page.locator('#user').selectOption('wes');
  await expect.poll(actions).toEqual([]);                             // warehouse cannot confirm/cancel
  await page.locator('#user').selectOption('sam');
  await expect.poll(actions).toEqual(['cancel', 'confirm']);
  await page.locator('#od-actions button[data-action="confirm"]').click();
  await expect(page.locator('#od-status .badge')).toHaveClass(/badge-confirmed/);
  await expect.poll(actions).toEqual(['cancel']);                     // sales on confirmed: only cancel
  await page.locator('#user').selectOption('wes');
  await expect.poll(actions).toEqual(['ship']);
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
  await expect(page.locator('#od-status .badge')).toHaveClass(/badge-draft/);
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
  await expect(r1.locator('button.receive')).toHaveCount(0);
  const r2 = page.locator('#purchase-orders .po-row[data-id="2"]');
  await expect(r2.locator('button.receive')).toHaveCount(1);           // ava may receive
  await page.locator('#user').selectOption('sam');
  await expect(r2.locator('button.receive')).toHaveCount(0);           // sales may not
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
  for (const id of [a, b]) { await post(request, 'sam', `/api/orders/${id}/confirm`); await post(request, 'wes', `/api/orders/${id}/ship`); }
  await page.goto(BASE);
  await page.locator('#tab-reports').click();
  await expect(page.locator('#valuation-total')).toHaveText('$110.80');   // 11 A-1 left × 1000 + 40 B-2 × 2 = 11080
  await expect(page.locator('#low-stock li')).toHaveText(['C-3']);
  await expect(page.locator('#sales-table .sales-row')).toHaveCount(2);
  await expect(page.locator('#sales-table .sales-row[data-date="2026-03-01"] .revenue')).toHaveText('$48.18');
  await expect(page.locator('#sales-table .sales-row[data-date="2026-03-02"] .orders')).toHaveText('1');
  await expect(page.locator('#top-products li')).toHaveText(['B-2 — 10', 'A-1 — 2']);
});

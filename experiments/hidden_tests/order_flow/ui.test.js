const { test, expect } = require('@playwright/test');
const BASE = 'http://localhost:3000';

const post = (request, url, data, headers = {}) => request.post(`${BASE}${url}`, { data, headers });
async function seedReady(request, owner = 'ana', items = [{ sku: 'A-1', qty: 2, unitPrice: 1999 }]) {
  const o = await (await post(request, '/api/orders', { owner, shippingAddress: '1 Main St' })).json();
  await request.put(`${BASE}/api/orders/${o.id}/items`, { data: { items } });
  return o.id;
}
const act = (request, id, action, actor, note) => post(request, `/api/orders/${id}/transitions`, { action, actor, note });

test.beforeEach(async ({ request }) => { await request.post(`${BASE}/api/reset`); });

test('new-owner lists customers only; table is in API order (updatedAt desc)', async ({ page, request }) => {
  await seedReady(request, 'ana');
  await seedReady(request, 'ben');
  await request.put(`${BASE}/api/orders/1/items`, { data: { items: [{ sku: 'Z', qty: 1, unitPrice: 100 }] } });  // touch #1 last
  await page.goto(BASE);
  await expect(page.locator('#new-owner option')).toHaveCount(2);
  await expect(page.locator('#new-owner option').nth(1)).toHaveText('Ben');
  const ids = await page.locator('#orders .order-row .id').allTextContents();
  expect(ids).toEqual(['1', '2']);
  await expect(page.locator('#orders .order-row[data-id="2"] .owner')).toHaveText('Ben');
  await expect(page.locator('#orders .order-row[data-id="2"] .total')).toHaveText('$48.18');  // 3998 + 320 tax + 500 shipping
});

test('money formatting with thousands separators; counts and revenue', async ({ page, request }) => {
  const id = await seedReady(request, 'ana', [{ sku: 'BIG', qty: 99, unitPrice: 1234567 }]);
  // subtotal 122222133, discount 12222213, after 109999920, tax 8799994 (8799993.6), total 118799914
  await act(request, id, 'submit', 'ana'); await act(request, id, 'approve', 'cara'); await act(request, id, 'pay', 'ana');
  await seedReady(request, 'ben');
  await page.goto(BASE);
  await expect(page.locator('#orders .order-row[data-id="1"] .total')).toHaveText('$1,187,999.14');
  await expect(page.locator('#revenue')).toHaveText('$1,187,999.14');
  await expect(page.locator('#counts span[data-state="paid"]')).toHaveText('1');
  await expect(page.locator('#counts span[data-state="draft"]')).toHaveText('1');
  await expect(page.locator('#counts span[data-state="refunded"]')).toHaveText('0');
  const order = await page.locator('#counts span[data-state]').evaluateAll(els => els.map(e => e.dataset.state));
  expect(order).toEqual(['draft', 'submitted', 'approved', 'paid', 'shipped', 'delivered', 'cancelled', 'rejected', 'refunded']);
});

test('detail panel: items line format, badge class, history newest first with names and arrow', async ({ page, request }) => {
  const id = await seedReady(request, 'ana', [{ sku: 'A-1', qty: 2, unitPrice: 1999 }, { sku: 'B', qty: 1, unitPrice: 5 }]);
  await act(request, id, 'submit', 'ana');
  await act(request, id, 'approve', 'cara');
  await page.goto(BASE);
  await expect(page.locator('#detail')).toBeHidden();
  await page.locator('#orders .order-row[data-id="1"]').click();
  await expect(page.locator('#detail')).toBeVisible();
  await expect(page.locator('#detail-state .badge')).toHaveClass(/badge-approved/);
  await expect(page.locator('#detail-state .badge')).toHaveText('approved');
  await expect(page.locator('#detail-items li')).toHaveText(['A-1 × 2 @ $19.99', 'B × 1 @ $0.05']);
  await expect(page.locator('#detail-total')).toHaveText('$48.23');
  await expect(page.locator('#history li')).toHaveText([
    '#2 approve: submitted → approved by Cara',
    '#1 submit: draft → submitted by Ana',
  ]);
});

test('buttons: owner vs other customer vs manager vs warehouse on each state', async ({ page, request }) => {
  const id = await seedReady(request, 'ana');
  await act(request, id, 'submit', 'ana');
  await page.goto(BASE);
  await page.locator('#orders .order-row[data-id="1"]').click();
  const actions = async () => (await page.locator('#actions button').evaluateAll(els => els.map(e => e.dataset.action))).sort();
  await expect.poll(actions).toEqual(['cancel']);                   // ana, owner, submitted
  await page.locator('#actor').selectOption('ben');
  await expect.poll(actions).toEqual([]);                           // other customer
  await page.locator('#actor').selectOption('cara');
  await expect.poll(actions).toEqual(['approve', 'cancel', 'reject']);
  await page.locator('#actor').selectOption('eve');
  await expect.poll(actions).toEqual([]);
  // move to paid via API, reload: eve can ship, cara can refund, ana nothing
  await act(request, id, 'approve', 'cara'); await act(request, id, 'pay', 'ana');
  await page.reload();
  await page.locator('#orders .order-row[data-id="1"]').click();
  await page.locator('#actor').selectOption('eve');
  await expect.poll(actions).toEqual(['ship']);
  await page.locator('#actor').selectOption('cara');
  await expect.poll(actions).toEqual(['refund']);
  await page.locator('#actor').selectOption('ana');
  await expect.poll(actions).toEqual([]);
});

test('clicking actions drives the workflow; reject prompts for a note; errors show in #message', async ({ page, request }) => {
  const id = await seedReady(request, 'ana');
  const empty = await (await post(request, '/api/orders', { owner: 'ben' })).json();
  await page.goto(BASE);
  // ben submits an empty order -> 422 message
  await page.locator('#actor').selectOption('ben');
  await page.locator(`#orders .order-row[data-id="${empty.id}"]`).click();
  await page.locator('#actions button[data-action="submit"]').click();
  await expect(page.locator('#message')).not.toHaveText('');
  const msg = await page.locator('#message').textContent();
  const api = await (await act(request, empty.id, 'submit', 'ben')).json();
  expect(msg.trim()).toBe(api.error);
  // ana submits order 1
  await page.locator('#actor').selectOption('ana');
  await page.locator(`#orders .order-row[data-id="${id}"]`).click();
  await page.locator('#actions button[data-action="submit"]').click();
  await expect(page.locator(`#orders .order-row[data-id="${id}"] .state .badge`)).toHaveClass(/badge-submitted/);
  await expect(page.locator('#counts span[data-state="submitted"]')).toHaveText('1');
  // cara rejects with a note from the prompt
  page.once('dialog', d => d.accept('price too high'));
  await page.locator('#actor').selectOption('cara');
  await page.locator('#actions button[data-action="reject"]').click();
  await expect(page.locator('#detail-state .badge')).toHaveClass(/badge-rejected/);
  await expect(page.locator('#history li').first()).toHaveText('#2 reject: submitted → rejected by Cara');
  const hist = await (await request.get(`${BASE}/api/orders/${id}/history`)).json();
  expect(hist[0].note).toBe('price too high');
  // only ana can reopen
  expect(await page.locator('#actions button').count()).toBe(0);
  await page.locator('#actor').selectOption('ana');
  await expect(page.locator('#actions button[data-action="reopen"]')).toHaveCount(1);
});

test('create form selects the new order and refreshes counts; address is stored', async ({ page, request }) => {
  await page.goto(BASE);
  await page.locator('#new-owner').selectOption('ana');
  await page.locator('#new-address').fill('9 Harbor Rd');
  await page.locator('#create').click();
  await expect(page.locator('#detail-id')).toHaveText('1');
  await expect(page.locator('#orders .order-row')).toHaveCount(1);
  await expect(page.locator('#counts span[data-state="draft"]')).toHaveText('1');
  const o = await (await request.get(`${BASE}/api/orders/1`)).json();
  expect(o.shippingAddress).toBe('9 Harbor Rd');
  await page.locator('#create').click();
  await expect(page.locator('#detail-id')).toHaveText('2');
  await expect(page.locator('#orders .order-row.selected, #orders .order-row[data-id="2"]').first()).toBeVisible();
  await expect(page.locator('#counts span[data-state="draft"]')).toHaveText('2');
});

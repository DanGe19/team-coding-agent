const request = require('supertest');
const app = require('../../index');

const as = (user) => ({
  get: (u) => request(app).get(u).set('X-User', user),
  post: (u, b) => request(app).post(u).set('X-User', user).send(b || {}),
  patch: (u, b) => request(app).patch(u).set('X-User', user).send(b),
  put: (u, b) => request(app).put(u).set('X-User', user).send(b),
  del: (u) => request(app).delete(u).set('X-User', user),
});
const ava = as('ava'), sam = as('sam'), sue = as('sue'), wes = as('wes');
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

async function seed() {
  await ava.post('/api/products', { sku: 'A-1', name: 'Widget', price: 1999, reorderPoint: 5 });
  await ava.post('/api/products', { sku: 'B-2', name: 'Gadget', price: 5 });
  await ava.post('/api/products', { sku: 'C-3', name: 'Gizmo', price: 25000, reorderPoint: 2 });
  await ava.post('/api/suppliers', { name: 'Acme', email: 'po@acme.test' });
  await sam.post('/api/customers', { name: 'Cora', email: 'cora@x.test' });
  await sam.post('/api/customers', { name: 'Dev', email: 'dev@x.test' });
}
// receive qty of sku into warehouse at unitCost (creates one PO)
async function stock(sku, wh, qty, unitCost = 100) {
  const po = await ava.post('/api/purchase-orders', { supplierId: 1, warehouse: wh, lines: [{ sku, qty, unitCost }] });
  if (po.status !== 201) throw new Error('stock() PO failed ' + JSON.stringify(po.body));
  const r = await wes.post(`/api/purchase-orders/${po.body.id}/receive`);
  if (r.status !== 200) throw new Error('stock() receive failed ' + JSON.stringify(r.body));
}
const inv = async (sku) => (await sam.get(`/api/inventory/${sku}`)).body;
async function order(lines, extra = {}) { const r = await sam.post('/api/orders', { customerId: 1, lines, ...extra }); if (r.status !== 201) throw new Error('order() ' + JSON.stringify(r.body)); return r.body; }
async function through(id, ...steps) { for (const s of steps) { const who = ['ship', 'deliver'].includes(s) ? wes : sam; const r = await who.post(`/api/orders/${id}/${s}`); if (r.status !== 200) throw new Error(`${s} failed: ${JSON.stringify(r.body)}`); } }

beforeEach(async () => { await request(app).post('/api/reset'); });

// ----------------------------------------------------------------- 0 conventions
describe('auth and conventions', () => {
  test('401 before 403 before 404 before 400', async () => {
    expect((await request(app).get('/api/orders/99')).status).toBe(401);
    expect((await request(app).post('/api/products').set('X-User', 'nobody').send({})).status).toBe(401);
    expect((await wes.patch('/api/products/NOPE', {})).status).toBe(403);       // forbidden before 404
    expect((await sam.post('/api/purchase-orders', {})).status).toBe(403);
    expect((await ava.patch('/api/products/NOPE', { bogus: 1 })).status).toBe(404); // 404 before 400
    expect((await ava.patch('/api/products/NOPE', { bogus: 1 })).body).toEqual({ error: 'Product not found' });
  });

  test('role matrix: sales may manage customers and orders, warehouse may receive/transfer/ship, admin everything', async () => {
    await seed();
    expect((await wes.post('/api/customers', { name: 'x', email: 'a@b' })).status).toBe(403);
    expect((await sue.post('/api/customers', { name: 'Eli', email: 'e@x.test' })).status).toBe(201);
    expect((await wes.post('/api/orders', { customerId: 1, lines: [{ sku: 'B-2', qty: 1 }] })).status).toBe(403);
    expect((await sam.post('/api/suppliers', { name: 'x', email: 'a@b' })).status).toBe(403);
    expect((await sam.post('/api/coupons', { code: 'ABCD', type: 'fixed', value: 1 })).status).toBe(403);
    expect((await sam.post('/api/transfers', { sku: 'A-1', from: 'A', to: 'B', qty: 1 })).status).toBe(403);
    expect((await wes.post('/api/inventory/A-1/adjust', { warehouse: 'A', delta: 1, reason: 'x' })).status).toBe(403);
    expect((await sam.post('/api/purchase-orders/1/receive')).status).toBe(403);
    expect((await wes.get('/api/reports/sales')).status).toBe(200);
    expect((await wes.get('/api/audit')).status).toBe(200);
    expect((await ava.post('/api/transfers', { sku: 'A-1', from: 'A', to: 'B', qty: 1 })).status).toBe(409); // admin allowed, just no stock
  });

  test('reset clears ids and audit', async () => {
    await seed();
    await request(app).post('/api/reset');
    expect((await sam.get('/api/audit')).body).toEqual({ total: 0, items: [] });
    expect((await sam.post('/api/customers', { name: 'New', email: 'n@x.test' })).body.id).toBe(1);
  });
});

// ----------------------------------------------------------------- 1 products
describe('products', () => {
  test('validation and defaults', async () => {
    const bad = [
      { sku: 'AB', name: 'x', price: 1 }, { sku: 'ABCDEFGHIJKLM', name: 'x', price: 1 }, { sku: 'A_1', name: 'x', price: 1 },
      { sku: 'A-1', name: '   ', price: 1 }, { sku: 'A-1', name: 'x'.repeat(61), price: 1 }, { sku: 'A-1', name: 'x', price: -1 },
      { sku: 'A-1', name: 'x', price: 1.5 }, { sku: 'A-1', name: 'x', price: 1, reorderPoint: -1 }, { sku: 'A-1', name: 'x', price: 1, status: 'gone' },
    ];
    for (const b of bad) expect((await ava.post('/api/products', b)).status).toBe(400);
    const ok = await ava.post('/api/products', { sku: 'A-1', name: '  Widget ', price: 0 });
    expect(ok.body).toMatchObject({ name: 'Widget', price: 0, reorderPoint: 0, status: 'active', avgCost: 0 });
  });

  test('list: sorted by sku, status filter, q search', async () => {
    await seed();
    await ava.patch('/api/products/B-2', { status: 'discontinued' });
    expect((await sam.get('/api/products')).body.map(p => p.sku)).toEqual(['A-1', 'B-2', 'C-3']);
    expect((await sam.get('/api/products?status=discontinued')).body.map(p => p.sku)).toEqual(['B-2']);
    expect((await sam.get('/api/products?status=old')).status).toBe(400);
    expect((await sam.get('/api/products?q=GI')).body.map(p => p.sku)).toEqual(['C-3']);
    expect((await sam.get('/api/products?q=-')).body).toHaveLength(3);
  });

  test('patch: allowed keys only; sku/avgCost immutable', async () => {
    await seed();
    expect((await ava.patch('/api/products/A-1', { price: 2999, reorderPoint: 1 })).body).toMatchObject({ price: 2999, reorderPoint: 1 });
    expect((await ava.patch('/api/products/A-1', { sku: 'Z-9' })).status).toBe(400);
    expect((await ava.patch('/api/products/A-1', { avgCost: 5 })).status).toBe(400);
    expect((await ava.patch('/api/products/A-1', {})).status).toBe(400);
    expect((await ava.patch('/api/products/A-1', { price: 'free' })).status).toBe(400);
  });

  test('delete: blocked when stock on hand or referenced by an order / PO', async () => {
    await seed();
    expect((await ava.del('/api/products/C-3')).status).toBe(204);
    expect((await sam.get('/api/products/C-3')).status).toBe(404);
    await stock('A-1', 'A', 1);
    expect((await ava.del('/api/products/A-1')).body.code).toBe('PRODUCT_IN_USE');
    await order([{ sku: 'B-2', qty: 1 }]);
    expect((await ava.del('/api/products/B-2')).body.code).toBe('PRODUCT_IN_USE');
    expect((await ava.del('/api/products/NOPE')).status).toBe(404);
    expect((await sam.get('/api/inventory')).body.map(r => r.sku)).toEqual(['A-1', 'B-2']);
  });

  test('discontinued: no new order/PO lines, but existing orders can still ship and return', async () => {
    await seed();
    await stock('B-2', 'A', 5);
    const o = await order([{ sku: 'B-2', qty: 2 }]);
    await ava.patch('/api/products/B-2', { status: 'discontinued' });
    expect((await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'B-2', qty: 1 }] })).body.code).toBe('PRODUCT_DISCONTINUED');
    expect((await ava.post('/api/purchase-orders', { supplierId: 1, warehouse: 'A', lines: [{ sku: 'B-2', qty: 1, unitCost: 1 }] })).body.code).toBe('PRODUCT_DISCONTINUED');
    await through(o.id, 'confirm', 'ship', 'deliver');
    expect((await sam.post('/api/returns', { orderId: o.id, lines: [{ sku: 'B-2', qty: 1, disposition: 'restock' }] })).status).toBe(201);
    expect((await inv('B-2')).A.onHand).toBe(4);
  });
});

// ----------------------------------------------------------------- 2 suppliers / purchase orders
describe('suppliers and purchase orders', () => {
  test('supplier validation and patch', async () => {
    expect((await ava.post('/api/suppliers', { name: 'x', email: 'nope' })).status).toBe(400);
    expect((await ava.post('/api/suppliers', { name: 'x', email: 'a@@b' })).status).toBe(400);
    expect((await ava.post('/api/suppliers', { name: 'x', email: '@b' })).status).toBe(400);
    expect((await ava.post('/api/suppliers', { name: '', email: 'a@b' })).status).toBe(400);
    const s = await ava.post('/api/suppliers', { name: 'Acme', email: 'a@b' });
    expect(s.body).toMatchObject({ id: 1, name: 'Acme', email: 'a@b' });
    expect((await ava.patch('/api/suppliers/1', { email: 'new@b' })).body.email).toBe('new@b');
    expect((await ava.patch('/api/suppliers/1', { id: 7 })).status).toBe(400);
    expect((await sam.get('/api/suppliers/2')).body).toEqual({ error: 'Supplier not found' });
  });

  test('PO validation', async () => {
    await seed();
    const base = { supplierId: 1, warehouse: 'A', lines: [{ sku: 'A-1', qty: 1, unitCost: 1 }] };
    expect((await ava.post('/api/purchase-orders', { ...base, supplierId: 9 })).body).toEqual({ error: 'Supplier not found' });
    expect((await ava.post('/api/purchase-orders', { ...base, warehouse: 'C' })).status).toBe(400);
    expect((await ava.post('/api/purchase-orders', { ...base, lines: [] })).status).toBe(400);
    expect((await ava.post('/api/purchase-orders', { ...base, lines: [{ sku: 'A-1', qty: 0, unitCost: 1 }] })).status).toBe(400);
    expect((await ava.post('/api/purchase-orders', { ...base, lines: [{ sku: 'A-1', qty: 10001, unitCost: 1 }] })).status).toBe(400);
    expect((await ava.post('/api/purchase-orders', { ...base, lines: [{ sku: 'A-1', qty: 1, unitCost: -1 }] })).status).toBe(400);
    expect((await ava.post('/api/purchase-orders', { ...base, lines: [{ sku: 'A-1', qty: 1, unitCost: 1 }, { sku: 'A-1', qty: 2, unitCost: 1 }] })).status).toBe(400);
    expect((await ava.post('/api/purchase-orders', { ...base, lines: [{ sku: 'ZZZ', qty: 1, unitCost: 1 }] })).body).toEqual({ error: 'Product not found' });
    const ok = await ava.post('/api/purchase-orders', base);
    expect(ok.body).toMatchObject({ id: 1, status: 'open', receivedAt: null, warehouse: 'A' });
    expect((await sam.get('/api/purchase-orders?status=open')).body).toHaveLength(1);
    expect((await sam.get('/api/purchase-orders?status=done')).status).toBe(400);
  });

  test('receive: moving average across both warehouses; receive twice / cancel rules', async () => {
    await seed();
    await stock('A-1', 'A', 10, 100);
    expect((await inv('A-1')).avgCost).toBe(100);
    await stock('A-1', 'B', 30, 140);
    expect(await inv('A-1')).toMatchObject({ A: { onHand: 10, reserved: 0 }, B: { onHand: 30, reserved: 0 }, avgCost: 130, available: 40 });
    await stock('A-1', 'A', 1, 0);           // (40*130 + 0)/41 = 126.83 -> 127
    expect((await inv('A-1')).avgCost).toBe(127);
    expect((await wes.post('/api/purchase-orders/1/receive')).body.code).toBe('ALREADY_RECEIVED');
    expect((await ava.post('/api/purchase-orders/1/cancel')).body.code).toBe('ILLEGAL_TRANSITION');
    const po = await ava.post('/api/purchase-orders', { supplierId: 1, warehouse: 'A', lines: [{ sku: 'B-2', qty: 1, unitCost: 1 }] });
    expect((await ava.post(`/api/purchase-orders/${po.body.id}/cancel`)).body.status).toBe('cancelled');
    expect((await wes.post(`/api/purchase-orders/${po.body.id}/receive`)).body.code).toBe('ILLEGAL_TRANSITION');
    expect((await wes.post('/api/purchase-orders/99/receive')).body).toEqual({ error: 'Purchase order not found' });
  });

  test('multi-line PO applies lines in order', async () => {
    await seed();
    const po = await ava.post('/api/purchase-orders', { supplierId: 1, warehouse: 'B', lines: [{ sku: 'A-1', qty: 4, unitCost: 250 }, { sku: 'B-2', qty: 100, unitCost: 3 }] });
    const r = await wes.post(`/api/purchase-orders/${po.body.id}/receive`);
    expect(r.body.receivedAt).toBeTruthy();
    expect((await inv('A-1')).B).toEqual({ onHand: 4, reserved: 0 });
    expect(await inv('B-2')).toMatchObject({ B: { onHand: 100, reserved: 0 }, avgCost: 3 });
  });
});

// ----------------------------------------------------------------- 3 inventory
describe('inventory, transfers, adjustments', () => {
  test('inventory rows, low flag, every product listed', async () => {
    await seed();
    await stock('A-1', 'A', 4);
    const rows = (await sam.get('/api/inventory')).body;
    expect(rows.map(r => r.sku)).toEqual(['A-1', 'B-2', 'C-3']);
    expect(rows[0]).toMatchObject({ sku: 'A-1', name: 'Widget', status: 'active', reorderPoint: 5, available: 4, low: true });
    expect(rows[1]).toMatchObject({ available: 0, low: false });   // reorderPoint 0: 0 < 0 is false
    expect(rows[2]).toMatchObject({ available: 0, low: true });
    expect((await sam.get('/api/inventory/NOPE')).status).toBe(404);
  });

  test('transfers move available units only', async () => {
    await seed();
    await stock('A-1', 'A', 10);
    const o = await order([{ sku: 'A-1', qty: 4 }]);
    await through(o.id, 'confirm');                           // 4 reserved in A
    const no = await wes.post('/api/transfers', { sku: 'A-1', from: 'A', to: 'B', qty: 7 });
    expect(no.status).toBe(409);
    expect(no.body).toMatchObject({ code: 'INSUFFICIENT_STOCK', sku: 'A-1', requested: 7, available: 6 });
    const ok = await wes.post('/api/transfers', { sku: 'A-1', from: 'A', to: 'B', qty: 6 });
    expect(ok.status).toBe(201);
    expect(ok.body).toMatchObject({ id: 1, sku: 'A-1', from: 'A', to: 'B', qty: 6 });
    expect(await inv('A-1')).toMatchObject({ A: { onHand: 4, reserved: 4 }, B: { onHand: 6, reserved: 0 }, available: 6 });
    expect((await wes.post('/api/transfers', { sku: 'A-1', from: 'A', to: 'A', qty: 1 })).status).toBe(400);
    expect((await wes.post('/api/transfers', { sku: 'A-1', from: 'A', to: 'B', qty: 0 })).status).toBe(400);
    expect((await wes.post('/api/transfers', { sku: 'NOPE', from: 'A', to: 'B', qty: 1 })).status).toBe(404);
    await wes.post('/api/transfers', { sku: 'A-1', from: 'B', to: 'A', qty: 1 });
    expect((await sam.get('/api/transfers')).body.map(t => t.id)).toEqual([2, 1]);
  });

  test('adjust: cannot go below reserved; audit details', async () => {
    await seed();
    await stock('A-1', 'A', 5);
    const o = await order([{ sku: 'A-1', qty: 3 }]);
    await through(o.id, 'confirm');
    const no = await ava.post('/api/inventory/A-1/adjust', { warehouse: 'A', delta: -3, reason: 'damaged' });
    expect(no.body).toMatchObject({ code: 'INSUFFICIENT_STOCK', sku: 'A-1', requested: 3, available: 2 });
    const ok = await ava.post('/api/inventory/A-1/adjust', { warehouse: 'A', delta: -2, reason: 'damaged' });
    expect(ok.status).toBe(200);
    expect(ok.body.A).toEqual({ onHand: 3, reserved: 3 });
    expect((await ava.post('/api/inventory/A-1/adjust', { warehouse: 'A', delta: 0, reason: 'x' })).status).toBe(400);
    expect((await ava.post('/api/inventory/A-1/adjust', { warehouse: 'A', delta: 1, reason: ' ' })).status).toBe(400);
    expect((await ava.post('/api/inventory/A-1/adjust', { warehouse: 'B', delta: 7, reason: 'found' })).body.B).toEqual({ onHand: 7, reserved: 0 });
    const a = (await sam.get('/api/audit?entity=product&entityId=A-1&action=update')).body;
    expect(a.total).toBe(2);
    expect(a.items[1].details).toEqual({ fields: ['onHand'], warehouse: 'A', delta: -2, reason: 'damaged' });
  });
});

// ----------------------------------------------------------------- 4 customers / coupons
describe('customers and coupons', () => {
  test('coupon validation', async () => {
    const bad = [
      { code: 'abc', type: 'percent', value: 10 }, { code: 'TOOLONGCODE1', type: 'percent', value: 10 }, { code: 'OK10', type: 'bogus', value: 10 },
      { code: 'OK10', type: 'percent', value: 0 }, { code: 'OK10', type: 'percent', value: 101 }, { code: 'OK10', type: 'fixed', value: 0 },
      { code: 'OK10', type: 'fixed', value: 100, minSubtotal: -1 }, { code: 'OK10', type: 'fixed', value: 100, expires: '2026-13-01' },
      { code: 'OK10', type: 'fixed', value: 100, maxUses: 0 },
    ];
    for (const b of bad) expect((await ava.post('/api/coupons', b)).status).toBe(400);
    const ok = await ava.post('/api/coupons', { code: 'OK10', type: 'percent', value: 100 });
    expect(ok.body).toMatchObject({ code: 'OK10', minSubtotal: 0, expires: null, maxUses: null, uses: 0 });
    expect((await ava.post('/api/coupons', { code: 'OK10', type: 'fixed', value: 1 })).body.code).toBe('DUPLICATE_CODE');
    expect((await sam.get('/api/coupons/NONE')).body).toEqual({ error: 'Coupon not found' });
  });

  test('coupon usability at confirm: expired, exhausted, min subtotal, in that order; uses bookkeeping', async () => {
    await seed();
    await stock('B-2', 'A', 1000, 1);
    await ava.post('/api/coupons', { code: 'OLD99', type: 'fixed', value: 100, expires: '2024-01-01', maxUses: 1, minSubtotal: 999999 });
    await ava.post('/api/coupons', { code: 'ONCE1', type: 'fixed', value: 100, maxUses: 1, minSubtotal: 50 });
    const o1 = await order([{ sku: 'B-2', qty: 10 }], { coupon: 'OLD99', placedOn: '2024-01-02' });
    expect(o1.discount).toBe(50);                       // preview applies min(value, subtotal) even though unusable
    expect((await sam.post(`/api/orders/${o1.id}/confirm`)).body).toMatchObject({ code: 'COUPON_INVALID', reason: 'EXPIRED' });
    const o0 = await order([{ sku: 'B-2', qty: 10 }], { coupon: 'OLD99', placedOn: '2024-01-01' });   // on the expiry day it is still valid
    expect((await sam.post(`/api/orders/${o0.id}/confirm`)).body).toMatchObject({ code: 'COUPON_INVALID', reason: 'MIN_SUBTOTAL' }); // not expired, not exhausted (0 < 1), so the subtotal rule reports
  });

  test('coupon: exhausted and min subtotal, uses increments on confirm and decrements on cancel', async () => {
    await seed();
    await stock('B-2', 'A', 1000, 1);
    await ava.post('/api/coupons', { code: 'ONCE1', type: 'fixed', value: 100, maxUses: 1, minSubtotal: 50 });
    const small = await order([{ sku: 'B-2', qty: 9 }], { coupon: 'ONCE1' });       // subtotal 45 < 50
    expect((await sam.post(`/api/orders/${small.id}/confirm`)).body).toMatchObject({ code: 'COUPON_INVALID', reason: 'MIN_SUBTOTAL' });
    const a = await order([{ sku: 'B-2', qty: 10 }], { coupon: 'ONCE1' });
    expect((await sam.post(`/api/orders/${a.id}/confirm`)).status).toBe(200);
    expect((await sam.get('/api/coupons/ONCE1')).body.uses).toBe(1);
    const b = await order([{ sku: 'B-2', qty: 10 }], { coupon: 'ONCE1' });
    expect((await sam.post(`/api/orders/${b.id}/confirm`)).body).toMatchObject({ code: 'COUPON_INVALID', reason: 'EXHAUSTED' });
    await sam.post(`/api/orders/${a.id}/cancel`);
    expect((await sam.get('/api/coupons/ONCE1')).body.uses).toBe(0);
    expect((await sam.post(`/api/orders/${b.id}/confirm`)).status).toBe(200);
    // cancelling a draft that has a coupon does not touch uses
    const c = await order([{ sku: 'B-2', qty: 10 }], { coupon: 'ONCE1' });
    await sam.post(`/api/orders/${c.id}/cancel`);
    expect((await sam.get('/api/coupons/ONCE1')).body.uses).toBe(1);
  });
});

// ----------------------------------------------------------------- 5 orders
describe('orders', () => {
  test('create: validation, unit price copied, money', async () => {
    await seed();
    expect((await sam.post('/api/orders', { customerId: 9, lines: [{ sku: 'A-1', qty: 1 }] })).body).toEqual({ error: 'Customer not found' });
    expect((await sam.post('/api/orders', { customerId: 1, lines: [] })).status).toBe(400);
    expect((await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 1001 }] })).status).toBe(400);
    expect((await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 1 }, { sku: 'A-1', qty: 1 }] })).status).toBe(400);
    expect((await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 1 }], placedOn: '2026/01/01' })).status).toBe(400);
    expect((await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'ZZZ', qty: 1 }] })).body).toEqual({ error: 'Product not found' });
    expect((await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 1 }], coupon: 'NONE' })).body).toEqual({ error: 'Coupon not found' });
    const o = await order([{ sku: 'C-3', qty: 1 }], { placedOn: '2026-03-01' });
    expect(o).toMatchObject({ status: 'draft', placedOn: '2026-03-01', subtotal: 25000, discount: 0, tax: 2000, shipping: 0, total: 27000, coupon: null, confirmedAt: null });
    expect(o.lines[0]).toEqual({ sku: 'C-3', qty: 1, unitPrice: 25000, allocations: [] });
    await ava.patch('/api/products/C-3', { price: 1 });
    expect((await sam.get(`/api/orders/${o.id}`)).body.lines[0].unitPrice).toBe(25000);   // not re-priced
    expect((await sam.put(`/api/orders/${o.id}/lines`, { lines: [{ sku: 'C-3', qty: 2 }] })).body.subtotal).toBe(2);  // re-copied on replace
  });

  test('money edge cases: fixed coupon capped, shipping threshold on discounted amount, rounding', async () => {
    await seed();
    await ava.post('/api/coupons', { code: 'BIG99', type: 'fixed', value: 999999 });
    await ava.post('/api/coupons', { code: 'PCT1', type: 'percent', value: 1 });
    const a = await order([{ sku: 'B-2', qty: 3 }], { coupon: 'BIG99' });               // 15 - 15 = 0 -> tax 0, shipping 500
    expect(a).toMatchObject({ subtotal: 15, discount: 15, tax: 0, shipping: 500, total: 500 });
    const b = await order([{ sku: 'A-1', qty: 3 }], { coupon: 'PCT1' });                // 5997, 60 (59.97), after 5937 -> tax 475 (474.96), ship 0
    expect(b).toMatchObject({ subtotal: 5997, discount: 60, tax: 475, shipping: 0, total: 6412 });
    const c = await order([{ sku: 'A-1', qty: 3 }], { coupon: 'BIG99' });               // after 0 -> ship 500
    expect(c).toMatchObject({ discount: 5997, total: 500 });
    const d = await sam.patch(`/api/orders/${c.id}`, { coupon: null });
    expect(d.body).toMatchObject({ coupon: null, discount: 0, tax: 480, shipping: 0, total: 6477 });
    expect((await sam.patch(`/api/orders/${c.id}`, { coupon: 'PCT1', status: 'paid' })).status).toBe(400);
    expect((await sam.patch(`/api/orders/${c.id}`, { coupon: 'NONE' })).status).toBe(404);
  });

  test('confirm allocates from the larger-available warehouse first, tie -> A, atomically', async () => {
    await seed();
    await stock('A-1', 'A', 3); await stock('A-1', 'B', 5);
    await stock('B-2', 'A', 2); await stock('B-2', 'B', 2);
    const o = await order([{ sku: 'A-1', qty: 6 }, { sku: 'B-2', qty: 3 }, { sku: 'C-3', qty: 1 }]);
    const no = await sam.post(`/api/orders/${o.id}/confirm`);
    expect(no.body).toMatchObject({ code: 'INSUFFICIENT_STOCK', sku: 'C-3', requested: 1, available: 0 });
    expect((await inv('A-1')).A.reserved + (await inv('A-1')).B.reserved).toBe(0);   // nothing reserved
    await sam.put(`/api/orders/${o.id}/lines`, { lines: [{ sku: 'A-1', qty: 6 }, { sku: 'B-2', qty: 3 }] });
    const ok = await sam.post(`/api/orders/${o.id}/confirm`);
    expect(ok.status).toBe(200);
    expect(ok.body.lines[0].allocations).toEqual([{ warehouse: 'A', qty: 1 }, { warehouse: 'B', qty: 5 }]);
    expect(ok.body.lines[1].allocations).toEqual([{ warehouse: 'A', qty: 2 }, { warehouse: 'B', qty: 1 }]);
    expect(ok.body.confirmedAt).toBeTruthy();
    expect(await inv('A-1')).toMatchObject({ A: { onHand: 3, reserved: 1 }, B: { onHand: 5, reserved: 5 }, available: 2 });
    // a second order sees only what is left
    const o2 = await order([{ sku: 'A-1', qty: 3 }]);
    expect((await sam.post(`/api/orders/${o2.id}/confirm`)).body).toMatchObject({ code: 'INSUFFICIENT_STOCK', available: 2 });
  });

  test('ship decrements on hand and reserved; deliver; cancel releases; illegal transitions', async () => {
    await seed();
    await stock('A-1', 'A', 4); await stock('A-1', 'B', 4);
    const o = await order([{ sku: 'A-1', qty: 5 }]);
    expect((await wes.post(`/api/orders/${o.id}/ship`)).body).toMatchObject({ code: 'ILLEGAL_TRANSITION', from: 'draft' });
    expect((await wes.post(`/api/orders/${o.id}/deliver`)).status).toBe(409);
    await through(o.id, 'confirm');
    expect((await sam.post(`/api/orders/${o.id}/confirm`)).body.code).toBe('ILLEGAL_TRANSITION');
    expect((await sam.put(`/api/orders/${o.id}/lines`, { lines: [{ sku: 'A-1', qty: 1 }] })).body.code).toBe('LOCKED');
    expect((await sam.patch(`/api/orders/${o.id}`, { coupon: null })).body.code).toBe('LOCKED');
    const shipped = await wes.post(`/api/orders/${o.id}/ship`);
    expect(shipped.body.status).toBe('shipped');
    expect(shipped.body.shippedAt).toBeTruthy();
    expect(await inv('A-1')).toMatchObject({ A: { onHand: 0, reserved: 0 }, B: { onHand: 3, reserved: 0 } });   // 4 from A (tie -> A), 1 from B
    expect((await sam.post(`/api/orders/${o.id}/cancel`)).body.code).toBe('ILLEGAL_TRANSITION');
    expect((await wes.post(`/api/orders/${o.id}/deliver`)).body.deliveredAt).toBeTruthy();
    expect((await sam.post(`/api/orders/${o.id}/cancel`)).status).toBe(409);
    // cancel a confirmed order releases reservations
    const o2 = await order([{ sku: 'A-1', qty: 2 }]);
    await through(o2.id, 'confirm');
    expect((await inv('A-1')).B.reserved).toBe(2);
    const c = await sam.post(`/api/orders/${o2.id}/cancel`);
    expect(c.body).toMatchObject({ status: 'cancelled' });
    expect(c.body.cancelledAt).toBeTruthy();
    expect((await inv('A-1')).B).toEqual({ onHand: 3, reserved: 0 });
    expect((await sam.post(`/api/orders/${o2.id}/confirm`)).status).toBe(409);
  });

  test('transition precedence: 403 before 404 before illegal transition before coupon before stock', async () => {
    await seed();
    await ava.post('/api/coupons', { code: 'OLD99', type: 'fixed', value: 1, expires: '2020-01-01' });
    expect((await wes.post('/api/orders/99/confirm')).status).toBe(403);
    expect((await sam.post('/api/orders/99/confirm')).status).toBe(404);
    const o = await order([{ sku: 'A-1', qty: 1 }], { coupon: 'OLD99' });   // coupon expired AND no stock
    expect((await sam.post(`/api/orders/${o.id}/confirm`)).body.code).toBe('COUPON_INVALID');
    await sam.post(`/api/orders/${o.id}/cancel`);
    expect((await sam.post(`/api/orders/${o.id}/confirm`)).body.code).toBe('ILLEGAL_TRANSITION');   // cancelled wins over coupon
  });

  test('list: filters and ordering by placedOn desc then id desc', async () => {
    await seed();
    const a = await order([{ sku: 'B-2', qty: 1 }], { placedOn: '2026-02-01' });
    const b = await order([{ sku: 'B-2', qty: 1 }], { placedOn: '2026-02-03' });
    const c = await order([{ sku: 'B-2', qty: 1 }], { placedOn: '2026-02-01' });
    const d = await sam.post('/api/orders', { customerId: 2, lines: [{ sku: 'B-2', qty: 1 }], placedOn: '2026-02-02' });
    const ids = (r) => r.body.map(o => o.id);
    expect(ids(await sam.get('/api/orders'))).toEqual([b.id, d.body.id, c.id, a.id]);
    expect(ids(await sam.get('/api/orders?from=2026-02-02'))).toEqual([b.id, d.body.id]);
    expect(ids(await sam.get('/api/orders?from=2026-02-01&to=2026-02-01'))).toEqual([c.id, a.id]);
    expect(ids(await sam.get('/api/orders?customerId=2'))).toEqual([d.body.id]);
    await sam.post(`/api/orders/${a.id}/cancel`);
    expect(ids(await sam.get('/api/orders?status=cancelled'))).toEqual([a.id]);
    expect((await sam.get('/api/orders?status=paid')).status).toBe(400);
    expect((await sam.get('/api/orders?from=yesterday')).status).toBe(400);
  });
});

// ----------------------------------------------------------------- 6 returns
describe('returns', () => {
  test('only delivered orders; qty bounded by shipped minus returned; refund math; restock last allocation first', async () => {
    await seed();
    await stock('A-1', 'A', 3); await stock('A-1', 'B', 2);
    await ava.post('/api/coupons', { code: 'SAVE10', type: 'percent', value: 10 });
    const o = await order([{ sku: 'A-1', qty: 5 }, { sku: 'B-2', qty: 1 }], { coupon: 'SAVE10' });
    // B-2 has no stock -> add some
    await stock('B-2', 'A', 1);
    expect((await sam.post('/api/returns', { orderId: o.id, lines: [{ sku: 'A-1', qty: 1, disposition: 'scrap' }] })).body.code).toBe('ILLEGAL_TRANSITION');
    await through(o.id, 'confirm', 'ship', 'deliver');
    const got = (await sam.get(`/api/orders/${o.id}`)).body;
    expect(got.lines[0].allocations).toEqual([{ warehouse: 'A', qty: 3 }, { warehouse: 'B', qty: 2 }]);
    expect(got).toMatchObject({ subtotal: 10000, discount: 1000 });
    expect((await inv('A-1')).A.onHand + (await inv('A-1')).B.onHand).toBe(0);
    expect((await sam.post('/api/returns', { orderId: o.id, lines: [{ sku: 'C-3', qty: 1, disposition: 'scrap' }] })).status).toBe(400);
    expect((await sam.post('/api/returns', { orderId: o.id, lines: [{ sku: 'A-1', qty: 6, disposition: 'scrap' }] })).status).toBe(400);
    expect((await sam.post('/api/returns', { orderId: o.id, lines: [{ sku: 'A-1', qty: 1, disposition: 'burn' }] })).status).toBe(400);
    expect((await sam.post('/api/returns', { orderId: 99, lines: [{ sku: 'A-1', qty: 1, disposition: 'scrap' }] })).body).toEqual({ error: 'Order not found' });
    expect((await wes.post('/api/returns', { orderId: o.id, lines: [{ sku: 'A-1', qty: 1, disposition: 'scrap' }] })).status).toBe(403);
    // return 4 of A-1 restock: 2 to B (last allocation) then 2 to A. refund: round(4*1999*0.9)=7196 (7196.4) + tax 576 (575.68) = 7772
    const r1 = await sam.post('/api/returns', { orderId: o.id, lines: [{ sku: 'A-1', qty: 4, disposition: 'restock' }] });
    expect(r1.status).toBe(201);
    expect(r1.body).toMatchObject({ id: 1, orderId: o.id, refund: 7772 });
    expect(await inv('A-1')).toMatchObject({ A: { onHand: 2, reserved: 0 }, B: { onHand: 2, reserved: 0 } });
    // only 1 left to return; 2 is too many
    expect((await sam.post('/api/returns', { orderId: o.id, lines: [{ sku: 'A-1', qty: 2, disposition: 'scrap' }] })).status).toBe(400);
    // remaining 1 restocks to A (B's allocation already fully restocked); B-2 ×1 scrap: round(5*0.9)=5 (4.5 rounds up) -> base 1799+5=1804, tax 144 (144.32) -> 1948
    const r2 = await sam.post('/api/returns', { orderId: o.id, lines: [{ sku: 'A-1', qty: 1, disposition: 'restock' }, { sku: 'B-2', qty: 1, disposition: 'scrap' }] });
    expect(r2.body.refund).toBe(1948);
    expect((await inv('A-1')).A.onHand).toBe(3);
    expect((await inv('B-2')).A.onHand).toBe(0);
    expect((await sam.get(`/api/returns?orderId=${o.id}`)).body.map(r => r.id)).toEqual([1, 2]);
    expect((await sam.get('/api/returns/9')).body).toEqual({ error: 'Return not found' });
    const a = (await sam.get('/api/audit?entity=return')).body;
    expect(a.items[0].details).toEqual({ orderId: o.id, refund: 1948 });
  });

  test('refund without discount, single line example from the spec', async () => {
    await seed();
    await stock('A-1', 'A', 2); await stock('B-2', 'A', 1);
    await ava.post('/api/coupons', { code: 'SAVE10', type: 'percent', value: 10 });
    const o = await order([{ sku: 'A-1', qty: 2 }, { sku: 'B-2', qty: 1 }], { coupon: 'SAVE10' });
    expect(o).toMatchObject({ subtotal: 4003, discount: 400 });
    await through(o.id, 'confirm', 'ship', 'deliver');
    const r = await sam.post('/api/returns', { orderId: o.id, lines: [{ sku: 'A-1', qty: 1, disposition: 'scrap' }] });
    expect(r.body.refund).toBe(1943);
  });
});

// ----------------------------------------------------------------- 7 reports
describe('reports', () => {
  test('inventory valuation and low stock', async () => {
    await seed();
    await stock('A-1', 'A', 10, 100); await stock('A-1', 'B', 30, 140);   // avg 130, 40 units -> 5200
    await stock('C-3', 'B', 1, 9000);                                      // 9000
    const r = (await sam.get('/api/reports/inventory')).body;
    expect(r.rows.map(x => [x.sku, x.value])).toEqual([['A-1', 5200], ['B-2', 0], ['C-3', 9000]]);
    expect(r.totalValue).toBe(14200);
    expect(r.lowStock).toEqual(['C-3']);
  });

  test('sales by day and top products count shipped/delivered orders only', async () => {
    await seed();
    await stock('A-1', 'A', 100); await stock('B-2', 'A', 100);
    const mk = async (lines, placedOn) => (await order(lines, { placedOn })).id;
    const a = await mk([{ sku: 'A-1', qty: 2 }], '2026-03-01');                     // 3998 + 320 + 500 = 4818
    const b = await mk([{ sku: 'A-1', qty: 1 }, { sku: 'B-2', qty: 10 }], '2026-03-01'); // 2049 + 164 + 500 = 2713
    const c = await mk([{ sku: 'B-2', qty: 5 }], '2026-03-02');                     // 25 + 2 + 500 = 527
    const d = await mk([{ sku: 'A-1', qty: 9 }], '2026-03-03');                     // confirmed only
    const e = await mk([{ sku: 'A-1', qty: 9 }], '2026-03-03');                     // cancelled
    await through(a, 'confirm', 'ship', 'deliver');
    await through(b, 'confirm', 'ship');
    await through(c, 'confirm', 'ship', 'deliver');
    await through(d, 'confirm');
    await sam.post(`/api/orders/${e}/cancel`);
    const s = (await sam.get('/api/reports/sales')).body;
    expect(s.days).toEqual([{ date: '2026-03-01', orders: 2, revenue: 7531 }, { date: '2026-03-02', orders: 1, revenue: 527 }]);
    expect(s).toMatchObject({ totalOrders: 3, totalRevenue: 8058 });
    expect((await sam.get('/api/reports/sales?from=2026-03-02')).body.totalOrders).toBe(1);
    expect((await sam.get('/api/reports/sales?to=2026-03-01')).body.days).toHaveLength(1);
    expect((await sam.get('/api/reports/sales?from=03/01/2026')).status).toBe(400);
    const top = (await sam.get('/api/reports/top-products')).body;
    expect(top).toEqual([{ sku: 'B-2', name: 'Gadget', qty: 15, revenue: 75 }, { sku: 'A-1', name: 'Widget', qty: 3, revenue: 5997 }]);
    expect((await sam.get('/api/reports/top-products?limit=1')).body.map(t => t.sku)).toEqual(['B-2']);
    expect((await sam.get('/api/reports/top-products?limit=0')).status).toBe(400);
    expect((await sam.get('/api/reports/top-products?limit=51')).status).toBe(400);
  });

  test('top products tie-break by sku', async () => {
    await seed();
    await stock('A-1', 'A', 5); await stock('B-2', 'A', 5); await stock('C-3', 'A', 5);
    const o = await order([{ sku: 'C-3', qty: 2 }, { sku: 'A-1', qty: 2 }, { sku: 'B-2', qty: 1 }]);
    await through(o.id, 'confirm', 'ship');
    expect((await sam.get('/api/reports/top-products?limit=2')).body.map(t => t.sku)).toEqual(['A-1', 'C-3']);
  });
});

// ----------------------------------------------------------------- 0 audit
describe('audit log', () => {
  test('entries, filters, pagination, validation', async () => {
    await seed();                                     // 6 entries: 3 products, 1 supplier, 2 customers
    await stock('A-1', 'A', 5);                       // + create PO, receive = 8
    const o = await order([{ sku: 'A-1', qty: 1 }]);  // 9
    await sam.patch(`/api/orders/${o.id}`, { coupon: null });   // 10 update
    await through(o.id, 'confirm', 'ship');           // 12
    await ava.patch('/api/products/B-2', { price: 6, name: 'Gadget 2' });  // 13
    const all = (await sam.get('/api/audit')).body;
    expect(all.total).toBe(13);
    expect(all.items.map(a => a.seq)).toEqual([13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1]);
    expect(all.items[0]).toMatchObject({ actor: 'ava', entity: 'product', entityId: 'B-2', action: 'update', details: { fields: ['price', 'name'] } });
    expect(all.items[1]).toMatchObject({ actor: 'wes', entity: 'order', entityId: o.id, action: 'ship', details: { from: 'confirmed', to: 'shipped' } });
    expect(all.items[2]).toMatchObject({ actor: 'sam', action: 'confirm', details: { from: 'draft', to: 'confirmed' } });
    expect(all.items[5]).toMatchObject({ entity: 'purchase_order', action: 'receive', details: { lines: 1 } });
    expect(all.items[6]).toMatchObject({ entity: 'purchase_order', action: 'create', details: { id: 1 } });
    expect(all.items[12]).toMatchObject({ seq: 1, entity: 'product', entityId: 'A-1', action: 'create', details: { sku: 'A-1' } });
    expect(typeof all.items[0].at).toBe('string');
    const page = (await sam.get('/api/audit?limit=5&offset=5')).body;
    expect(page.total).toBe(13);
    expect(page.items.map(a => a.seq)).toEqual([8, 7, 6, 5, 4]);
    expect((await sam.get(`/api/audit?entity=order&entityId=${o.id}`)).body.items.map(a => a.action)).toEqual(['ship', 'confirm', 'update', 'create']);
    expect((await sam.get('/api/audit?action=receive&entity=product')).body.total).toBe(0);
    for (const q of ['limit=0', 'limit=101', 'offset=-1', 'entity=thing', 'action=explode', 'limit=abc']) expect((await sam.get('/api/audit?' + q)).status).toBe(400);
    // failed requests are not audited
    await ava.post('/api/products', { sku: 'A-1', name: 'dup', price: 1 });
    expect((await sam.get('/api/audit')).body.total).toBe(13);
  });

  test('transfer and coupon and delete entries', async () => {
    await seed();
    await stock('A-1', 'B', 3);
    await wes.post('/api/transfers', { sku: 'A-1', from: 'B', to: 'A', qty: 2 });
    await ava.post('/api/coupons', { code: 'ABCD', type: 'fixed', value: 1 });
    await ava.del('/api/products/C-3');
    const items = (await sam.get('/api/audit?limit=3')).body.items;
    expect(items[0]).toMatchObject({ entity: 'product', entityId: 'C-3', action: 'delete' });
    expect(items[1]).toMatchObject({ entity: 'coupon', entityId: 'ABCD', action: 'create' });
    expect(items[2]).toMatchObject({ entity: 'transfer', entityId: 1, action: 'transfer', details: { sku: 'A-1', from: 'B', to: 'A', qty: 2 } });
  });
});

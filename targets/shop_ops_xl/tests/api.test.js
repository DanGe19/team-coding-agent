const request = require('supertest');
const app = require('../index');

const as = (user) => ({
  get: (u) => request(app).get(u).set('X-User', user),
  post: (u, b) => request(app).post(u).set('X-User', user).send(b),
  patch: (u, b) => request(app).patch(u).set('X-User', user).send(b),
  put: (u, b) => request(app).put(u).set('X-User', user).send(b),
  del: (u) => request(app).delete(u).set('X-User', user),
});
const ava = as('ava'), sam = as('sam'), wes = as('wes');

async function seed() {
  await ava.post('/api/products', { sku: 'A-1', name: 'Widget', price: 1999, reorderPoint: 5 });
  await ava.post('/api/products', { sku: 'B-2', name: 'Gadget', price: 5 });
  await ava.post('/api/suppliers', { name: 'Acme', email: 'po@acme.test' });
  await sam.post('/api/customers', { name: 'Cora', email: 'cora@x.test' });
}

beforeEach(async () => { await request(app).post('/api/reset'); });

describe('ShopOps XL API (visible)', () => {
  test('users and authentication', async () => {
    expect((await request(app).get('/api/users')).body.map(u => u.id)).toEqual(['ava', 'sam', 'sue', 'wes']);
    expect((await request(app).get('/api/products')).status).toBe(401);
    expect((await request(app).get('/api/products').set('X-User', 'zed')).status).toBe(401);
    expect((await sam.post('/api/products', { sku: 'A-1', name: 'x', price: 1 })).status).toBe(403);
  });

  test('create product; duplicate sku is 409', async () => {
    const r = await ava.post('/api/products', { sku: 'A-1', name: 'Widget', price: 1999 });
    expect(r.status).toBe(201);
    expect(r.body).toMatchObject({ sku: 'A-1', status: 'active', avgCost: 0, reorderPoint: 0 });
    expect((await ava.post('/api/products', { sku: 'A-1', name: 'Again', price: 1 })).body.code).toBe('DUPLICATE_SKU');
    expect((await ava.post('/api/products', { sku: 'a-1', name: 'lower', price: 1 })).status).toBe(400);
  });

  test('receiving a purchase order adds stock and sets the moving average cost', async () => {
    await seed();
    const po = await ava.post('/api/purchase-orders', { supplierId: 1, warehouse: 'A', lines: [{ sku: 'A-1', qty: 10, unitCost: 100 }] });
    expect(po.status).toBe(201);
    expect((await wes.post('/api/purchase-orders/1/receive')).body.status).toBe('received');
    const inv = (await sam.get('/api/inventory/A-1')).body;
    expect(inv).toMatchObject({ A: { onHand: 10, reserved: 0 }, B: { onHand: 0, reserved: 0 }, available: 10, avgCost: 100, low: false });
  });

  test('order money with a percent coupon', async () => {
    await seed();
    await ava.post('/api/coupons', { code: 'SAVE10', type: 'percent', value: 10 });
    const o = await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 2 }, { sku: 'B-2', qty: 1 }], coupon: 'SAVE10' });
    expect(o.status).toBe(201);
    expect(o.body).toMatchObject({ status: 'draft', subtotal: 4003, discount: 400, tax: 288, shipping: 500, total: 4391 });
  });

  test('confirm reserves stock; insufficient stock is 409 with details', async () => {
    await seed();
    await ava.post('/api/purchase-orders', { supplierId: 1, warehouse: 'A', lines: [{ sku: 'A-1', qty: 3, unitCost: 100 }] });
    await wes.post('/api/purchase-orders/1/receive');
    await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 5 }] });
    const no = await sam.post('/api/orders/1/confirm');
    expect(no.status).toBe(409);
    expect(no.body).toMatchObject({ code: 'INSUFFICIENT_STOCK', sku: 'A-1', requested: 5, available: 3 });
    await sam.put('/api/orders/1/lines', { lines: [{ sku: 'A-1', qty: 2 }] });
    const ok = await sam.post('/api/orders/1/confirm');
    expect(ok.status).toBe(200);
    expect(ok.body.lines[0].allocations).toEqual([{ warehouse: 'A', qty: 2 }]);
    expect((await sam.get('/api/inventory/A-1')).body.A).toEqual({ onHand: 3, reserved: 2 });
  });

  test('confirm creates an invoice; ship needs warehouse role and a paid invoice', async () => {
    await seed();
    await ava.post('/api/purchase-orders', { supplierId: 1, warehouse: 'B', lines: [{ sku: 'B-2', qty: 10, unitCost: 1 }] });
    await wes.post('/api/purchase-orders/1/receive');
    await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'B-2', qty: 1 }] });
    const c = await sam.post('/api/orders/1/confirm');
    expect(c.body.invoiceNumber).toBe('INV-0001');
    expect((await sam.get('/api/orders/1/invoice')).body).toMatchObject({ number: 'INV-0001', amount: 505, paid: 0, status: 'unpaid' });
    expect((await sam.post('/api/orders/1/ship')).status).toBe(403);
    expect((await wes.post('/api/orders/1/ship')).body).toMatchObject({ code: 'UNPAID_INVOICE', due: 505 });
    expect((await sam.post('/api/invoices/INV-0001/payments', { amount: 505, method: 'card' })).body.status).toBe('paid');
    const s = await wes.post('/api/orders/1/ship');
    expect(s.body.status).toBe('shipped');
    expect((await sam.get('/api/inventory/B-2')).body.B).toEqual({ onHand: 9, reserved: 0 });
    expect((await sam.get('/api/shipments?orderId=1')).body[0]).toMatchObject({ carrier: 'ups', tracking: 'TRK-000001' });
  });

  test('clock: admin moves it forward; a backordered order is filled by a receipt', async () => {
    await seed();
    expect((await ava.put('/api/clock', { today: '2035-01-01' })).body).toEqual({ today: '2035-01-01', applied: 0 });
    expect((await sam.get('/api/clock')).body.today).toBe('2035-01-01');
    await sam.post('/api/orders', { customerId: 1, lines: [{ sku: 'A-1', qty: 2 }] });
    const b = await sam.post('/api/orders/1/confirm', { allowBackorder: true });
    expect(b.body.status).toBe('backordered');
    await ava.post('/api/purchase-orders', { supplierId: 1, warehouse: 'A', lines: [{ sku: 'A-1', qty: 5, unitCost: 100 }] });
    await wes.post('/api/purchase-orders/1/receive');
    expect((await sam.get('/api/orders/1')).body).toMatchObject({ status: 'confirmed', invoiceNumber: 'INV-0001' });
  });

  test('audit log records mutations newest first', async () => {
    await seed();
    const a = await sam.get('/api/audit');
    expect(a.body.total).toBe(4);
    expect(a.body.items[0]).toMatchObject({ seq: 4, actor: 'sam', entity: 'customer', entityId: 1, action: 'create' });
    expect((await sam.get('/api/audit?entity=product')).body.total).toBe(2);
  });

  test('unknown things are 404 with the right message', async () => {
    expect((await sam.get('/api/orders/9')).body).toEqual({ error: 'Order not found' });
    expect((await sam.get('/api/products/NOPE')).body).toEqual({ error: 'Product not found' });
  });
});

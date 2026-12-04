const request = require('supertest');
const app = require('../../index');

const create = (owner = 'ana', shippingAddress = '1 Main St') => request(app).post('/api/orders').send({ owner, shippingAddress });
const items = (id, list) => request(app).put(`/api/orders/${id}/items`).send({ items: list });
const act = (id, action, actor, extra = {}, headers = {}) => {
  let r = request(app).post(`/api/orders/${id}/transitions`);
  for (const [k, v] of Object.entries(headers)) r = r.set(k, v);
  return r.send({ action, actor, ...extra });
};
const get = (id) => request(app).get(`/api/orders/${id}`);
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

// Bring order `id` (owned by ana, with items) to `state`.
async function bring(id, state) {
  const steps = { submitted: 1, approved: 2, paid: 3, shipped: 4, delivered: 5 }[state];
  const seq = [['submit', 'ana'], ['approve', 'cara'], ['pay', 'ana'], ['ship', 'eve'], ['deliver', 'eve']];
  for (let i = 0; i < steps; i++) {
    const r = await act(id, seq[i][0], seq[i][1]);
    if (r.status !== 200) throw new Error(`bring(${state}) failed at ${seq[i][0]}: ${r.status} ${JSON.stringify(r.body)}`);
  }
}
async function ready(id = 1) { await create(); await items(id, [{ sku: 'A-1', qty: 2, unitPrice: 3000 }]); }

beforeEach(async () => { await request(app).post('/api/reset'); });

describe('orders: create and validation', () => {
  test('owner must be an existing customer', async () => {
    expect((await request(app).post('/api/orders').send({})).status).toBe(400);
    expect((await create('zed')).status).toBe(400);
    expect((await create('cara')).status).toBe(400);
    expect((await create('eve')).status).toBe(400);
    expect((await request(app).post('/api/orders').send({ owner: 'ana', shippingAddress: 5 })).status).toBe(400);
    const ok = await request(app).post('/api/orders').send({ owner: 'ben' });
    expect(ok.status).toBe(201);
    expect(ok.body.shippingAddress).toBe('');
    expect(ok.body).toMatchObject({ subtotal: 0, discount: 0, tax: 0, shipping: 0, total: 0, history: [] });
    expect(typeof ok.body.createdAt).toBe('string');
  });

  test('items validation', async () => {
    await create();
    expect((await request(app).put('/api/orders/1/items').send({})).status).toBe(400);
    expect((await items(1, [{ sku: '', qty: 1, unitPrice: 1 }])).status).toBe(400);
    expect((await items(1, [{ sku: 'x'.repeat(21), qty: 1, unitPrice: 1 }])).status).toBe(400);
    expect((await items(1, [{ sku: 'A', qty: 0, unitPrice: 1 }])).status).toBe(400);
    expect((await items(1, [{ sku: 'A', qty: 100, unitPrice: 1 }])).status).toBe(400);
    expect((await items(1, [{ sku: 'A', qty: 1.5, unitPrice: 1 }])).status).toBe(400);
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: -1 }])).status).toBe(400);
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: 10.5 }])).status).toBe(400);
    const ok = await items(1, [{ sku: '  B-2 ', qty: 1, unitPrice: 0 }]);
    expect(ok.status).toBe(200);
    expect(ok.body.items).toEqual([{ sku: 'B-2', qty: 1, unitPrice: 0 }]);
  });
});

describe('money', () => {
  test('discount threshold and half-up rounding', async () => {
    await create();
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: 10001 }])).body).toMatchObject({ subtotal: 10001, discount: 1000, tax: 720, shipping: 0, total: 9721 });
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: 10000 }])).body).toMatchObject({ subtotal: 10000, discount: 1000, tax: 720, shipping: 0, total: 9720 });
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: 9999 }])).body).toMatchObject({ subtotal: 9999, discount: 0, tax: 800, shipping: 0, total: 10799 });
    expect((await items(1, [{ sku: 'A', qty: 3, unitPrice: 1999 }])).body).toMatchObject({ subtotal: 5997, discount: 0, tax: 480, shipping: 0, total: 6477 });
  });

  test('shipping depends on the discounted subtotal; empty order ships for 0', async () => {
    await create();
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: 4999 }])).body).toMatchObject({ shipping: 500, total: 5899 });
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: 5000 }])).body).toMatchObject({ shipping: 0, tax: 400, total: 5400 });
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: 5500 }])).body).toMatchObject({ discount: 0, shipping: 0, total: 5940 });
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: 1 }])).body).toMatchObject({ subtotal: 1, tax: 0, shipping: 500, total: 501 });
    expect((await items(1, [])).body).toMatchObject({ subtotal: 0, discount: 0, tax: 0, shipping: 0, total: 0 });
    expect((await items(1, [{ sku: 'A', qty: 2, unitPrice: 25 }, { sku: 'B', qty: 1, unitPrice: 13 }])).body).toMatchObject({ subtotal: 63, tax: 5, shipping: 500, total: 568 });
  });
});

describe('transitions: full paths', () => {
  test('draft -> delivered, history grows with seq, actor, note null', async () => {
    await ready();
    await bring(1, 'delivered');
    const o = (await get(1)).body;
    expect(o.state).toBe('delivered');
    expect(o.history.map(h => [h.seq, h.action, h.from, h.to, h.actor, h.note])).toEqual([
      [1, 'submit', 'draft', 'submitted', 'ana', null],
      [2, 'approve', 'submitted', 'approved', 'cara', null],
      [3, 'pay', 'approved', 'paid', 'ana', null],
      [4, 'ship', 'paid', 'shipped', 'eve', null],
      [5, 'deliver', 'shipped', 'delivered', 'eve', null],
    ]);
    expect(typeof o.history[0].at).toBe('string');
    const hist = await request(app).get('/api/orders/1/history');
    expect(hist.body.map(h => h.seq)).toEqual([5, 4, 3, 2, 1]);
  });

  test('reject needs a note of 5+ chars; reopen by owner goes back to draft and keeps history', async () => {
    await ready();
    await bring(1, 'submitted');
    expect((await act(1, 'reject', 'cara')).body).toMatchObject({ code: 'PRECONDITION_FAILED', reason: 'NOTE_REQUIRED' });
    expect((await act(1, 'reject', 'cara', { note: '  abcd ' })).status).toBe(422);
    expect((await act(1, 'reject', 'cara', { note: 5 })).status).toBe(400);
    const rej = await act(1, 'reject', 'dan', { note: '  too expensive  ' });
    expect(rej.status).toBe(200);
    expect(rej.body.history[1].note).toBe('too expensive');
    expect((await act(1, 'reopen', 'cara')).status).toBe(403);
    const re = await act(1, 'reopen', 'ana');
    expect(re.body.state).toBe('draft');
    expect(re.body.history).toHaveLength(3);
    // items can be edited again, then resubmitted; seq continues
    expect((await items(1, [{ sku: 'A', qty: 1, unitPrice: 100 }])).status).toBe(200);
    expect((await act(1, 'submit', 'ana')).body.history[3].seq).toBe(4);
  });

  test('cancel: owner or manager from draft/submitted/approved, nobody from paid', async () => {
    await ready(); await ready(2); await ready(3); await ready(4);
    expect((await act(1, 'cancel', 'eve')).status).toBe(403);
    expect((await act(1, 'cancel', 'ben')).status).toBe(403);
    expect((await act(1, 'cancel', 'ana')).body.state).toBe('cancelled');
    await bring(2, 'submitted');
    expect((await act(2, 'cancel', 'dan')).body.state).toBe('cancelled');
    await bring(3, 'approved');
    expect((await act(3, 'cancel', 'ana')).body.state).toBe('cancelled');
    await bring(4, 'paid');
    const r = await act(4, 'cancel', 'cara');
    expect(r.status).toBe(409);
    expect(r.body).toMatchObject({ code: 'ILLEGAL_TRANSITION', from: 'paid', allowed: ['refund', 'ship'] });
    // cancelled is terminal
    expect((await act(1, 'submit', 'ana')).body).toMatchObject({ code: 'ILLEGAL_TRANSITION', from: 'cancelled', allowed: [] });
  });

  test('refund: manager only, from paid/shipped/delivered, note required; refunded is terminal', async () => {
    await ready(); await ready(2); await ready(3);
    await bring(1, 'paid'); await bring(2, 'shipped'); await bring(3, 'delivered');
    expect((await act(1, 'refund', 'ana', { note: 'please refund' })).body.code).toBe('FORBIDDEN');
    expect((await act(1, 'refund', 'cara')).body.reason).toBe('NOTE_REQUIRED');
    expect((await act(1, 'refund', 'cara', { note: 'damaged box' })).body.state).toBe('refunded');
    expect((await act(2, 'refund', 'dan', { note: 'lost in transit' })).body.state).toBe('refunded');
    expect((await act(3, 'refund', 'dan', { note: 'returned item' })).body.state).toBe('refunded');
    expect((await act(1, 'refund', 'cara', { note: 'again please' })).body).toMatchObject({ code: 'ILLEGAL_TRANSITION', allowed: [] });
    expect((await act(3, 'deliver', 'eve')).status).toBe(409);
  });

  test('ship needs warehouse and a shipping address', async () => {
    await request(app).post('/api/orders').send({ owner: 'ana', shippingAddress: '   ' });
    await items(1, [{ sku: 'A', qty: 1, unitPrice: 100 }]);
    await bring(1, 'paid');
    expect((await act(1, 'ship', 'ana')).body.code).toBe('FORBIDDEN');
    expect((await act(1, 'ship', 'cara')).body.code).toBe('FORBIDDEN');
    expect((await act(1, 'ship', 'eve')).body).toMatchObject({ code: 'PRECONDITION_FAILED', reason: 'NO_ADDRESS' });
    // address can no longer be fixed after paid -> LOCKED
    expect((await request(app).patch('/api/orders/1').send({ shippingAddress: 'x' })).body.code).toBe('LOCKED');
  });

  test('pay is for the owner only; approve by a manager, any manager', async () => {
    await ready();
    await bring(1, 'approved');
    expect((await act(1, 'pay', 'ben')).status).toBe(403);
    expect((await act(1, 'pay', 'cara')).status).toBe(403);
    expect((await act(1, 'pay', 'ana')).status).toBe(200);
    await ready(2);
    await bring(2, 'submitted');
    expect((await act(2, 'approve', 'eve')).status).toBe(403);
    expect((await act(2, 'approve', 'dan')).status).toBe(200);
  });
});

describe('transitions: error precedence (T1)', () => {
  test('404 before 400; 400 before 409', async () => {
    expect((await act(42, 'fly', 'nobody')).status).toBe(404);
    await create();
    expect((await act(1, 'fly', 'ana')).status).toBe(400);
    expect((await act(1, 'pay')).status).toBe(400);
    expect((await act(1, 'pay', 'nobody')).status).toBe(400);
    expect((await request(app).post('/api/orders/1/transitions').send({ actor: 'ana' })).status).toBe(400);
    expect((await act(1, 'pay', 'eve')).status).toBe(409);  // illegal transition wins over forbidden actor
  });

  test('409 before 403 before 422', async () => {
    await create();  // draft, no items
    expect((await act(1, 'submit', 'eve')).status).toBe(403);     // legal from draft, wrong actor
    expect((await act(1, 'submit', 'ben')).status).toBe(403);     // not the owner
    expect((await act(1, 'submit', 'ana')).status).toBe(422);     // right actor, precondition
    await ready(2);
    await bring(2, 'submitted');
    expect((await act(2, 'reject', 'ana')).status).toBe(403);     // forbidden before note check
    expect((await act(2, 'reject', 'cara')).status).toBe(422);
  });

  test('allowed lists are complete and sorted', async () => {
    await ready(); await ready(2); await ready(3);
    expect((await act(1, 'deliver', 'eve')).body.allowed).toEqual(['cancel', 'submit']);
    await bring(1, 'submitted');
    expect((await act(1, 'pay', 'ana')).body.allowed).toEqual(['approve', 'cancel', 'reject']);
    await bring(2, 'approved');
    expect((await act(2, 'ship', 'eve')).body.allowed).toEqual(['cancel', 'pay']);
    await bring(3, 'shipped');
    expect((await act(3, 'pay', 'ana')).body.allowed).toEqual(['deliver', 'refund']);
    await act(3, 'deliver', 'eve');
    expect((await act(3, 'ship', 'eve')).body.allowed).toEqual(['refund']);
    await act(1, 'reject', 'cara', { note: 'nope nope' });
    expect((await act(1, 'submit', 'ana')).body).toMatchObject({ from: 'rejected', allowed: ['reopen'] });
  });
});

describe('idempotency (T3)', () => {
  test('same key + same action replays the first body without a new history entry', async () => {
    await ready();
    const first = await act(1, 'submit', 'ana', {}, { 'Idempotency-Key': 'k1' });
    expect(first.status).toBe(200);
    expect(first.headers['idempotent-replayed']).toBeUndefined();
    const again = await act(1, 'submit', 'ana', {}, { 'Idempotency-Key': 'k1' });
    expect(again.status).toBe(200);
    expect(again.headers['idempotent-replayed']).toBe('true');
    expect(again.body).toEqual(first.body);
    const o = (await get(1)).body;
    expect(o.state).toBe('submitted');
    expect(o.history).toHaveLength(1);
    // without a key the same request is a normal illegal transition now
    expect((await act(1, 'submit', 'ana')).status).toBe(409);
  });

  test('same key + different action is IDEMPOTENCY_MISMATCH; keys are per order; failures are not recorded', async () => {
    await ready(); await ready(2);
    await act(1, 'submit', 'ana', {}, { 'Idempotency-Key': 'k1' });
    const mis = await act(1, 'approve', 'cara', {}, { 'Idempotency-Key': 'k1' });
    expect(mis.status).toBe(409);
    expect(mis.body.code).toBe('IDEMPOTENCY_MISMATCH');
    expect((await get(1)).body.state).toBe('submitted');
    // same key on another order is unrelated
    expect((await act(2, 'submit', 'ana', {}, { 'Idempotency-Key': 'k1' })).status).toBe(200);
    // a failed attempt with a key is not stored: fixing the problem and retrying with the same key works
    await create(); // id 3, empty
    expect((await act(3, 'submit', 'ana', {}, { 'Idempotency-Key': 'k9' })).status).toBe(422);
    await items(3, [{ sku: 'A', qty: 1, unitPrice: 100 }]);
    const ok = await act(3, 'submit', 'ana', {}, { 'Idempotency-Key': 'k9' });
    expect(ok.status).toBe(200);
    expect(ok.headers['idempotent-replayed']).toBeUndefined();
  });

  test('replayed body is a snapshot: later changes do not leak into it', async () => {
    await ready();
    const first = await act(1, 'submit', 'ana', {}, { 'Idempotency-Key': 's' });
    await act(1, 'approve', 'cara');
    const again = await act(1, 'submit', 'ana', {}, { 'Idempotency-Key': 's' });
    expect(again.body.state).toBe('submitted');
    expect(again.body).toEqual(first.body);
    expect((await get(1)).body.state).toBe('approved');
  });
});

describe('items, address, delete: locking', () => {
  test('items only in draft; precedence 404, LOCKED, 400', async () => {
    expect((await items(9, [])).status).toBe(404);
    await ready();
    await bring(1, 'submitted');
    const r = await items(1, [{ sku: 'A', qty: 1, unitPrice: 1 }]);
    expect(r.status).toBe(409);
    expect(r.body.code).toBe('LOCKED');
    expect((await items(1, 'garbage')).status).toBe(409);  // LOCKED before validation
    expect((await get(1)).body.items).toEqual([{ sku: 'A-1', qty: 2, unitPrice: 3000 }]);
  });

  test('address editable until paid; other keys rejected', async () => {
    await ready();
    expect((await request(app).patch('/api/orders/1').send({ shippingAddress: 'A' })).body.shippingAddress).toBe('A');
    expect((await request(app).patch('/api/orders/1').send({ shippingAddress: 'A', owner: 'ben' })).status).toBe(400);
    expect((await request(app).patch('/api/orders/1').send({ state: 'paid' })).status).toBe(400);
    expect((await request(app).patch('/api/orders/1').send({ shippingAddress: 7 })).status).toBe(400);
    await bring(1, 'approved');
    expect((await request(app).patch('/api/orders/1').send({ shippingAddress: 'B' })).status).toBe(200);
    await act(1, 'pay', 'ana');
    const r = await request(app).patch('/api/orders/1').send({ shippingAddress: 'C' });
    expect(r.status).toBe(409);
    expect(r.body.code).toBe('LOCKED');
    expect((await request(app).patch('/api/orders/1').send({ owner: 'ben' })).status).toBe(409);  // LOCKED before 400
    expect((await request(app).patch('/api/orders/77').send({ shippingAddress: 'C' })).status).toBe(404);
    expect((await get(1)).body.shippingAddress).toBe('B');
  });

  test('delete only drafts', async () => {
    await ready(); await ready(2);
    await bring(2, 'submitted');
    expect((await request(app).delete('/api/orders/1')).status).toBe(204);
    expect((await get(1)).status).toBe(404);
    const r = await request(app).delete('/api/orders/2');
    expect(r.status).toBe(409);
    expect(r.body.code).toBe('LOCKED');
    expect((await request(app).delete('/api/orders/5')).status).toBe(404);
    // ids are not reused
    expect((await create()).body.id).toBe(3);
  });
});

describe('listing and stats', () => {
  test('sorted by updatedAt desc then id desc; filters; validation', async () => {
    await create(); await sleep(5); await create('ben'); await sleep(5); await create();
    expect((await request(app).get('/api/orders')).body.map(o => o.id)).toEqual([3, 2, 1]);
    await sleep(5);
    await items(1, [{ sku: 'A', qty: 1, unitPrice: 100 }]);   // touches order 1
    expect((await request(app).get('/api/orders')).body.map(o => o.id)).toEqual([1, 3, 2]);
    await act(1, 'submit', 'ana'); await act(1, 'approve', 'cara'); await act(1, 'pay', 'ana');
    expect((await request(app).get('/api/orders?state=paid')).body.map(o => o.id)).toEqual([1]);
    expect((await request(app).get('/api/orders?state=paid,draft')).body.map(o => o.id)).toEqual([1, 3, 2]);
    expect((await request(app).get('/api/orders?state=draft&owner=ben')).body.map(o => o.id)).toEqual([2]);
    expect((await request(app).get('/api/orders?owner=ana&state=shipped')).body).toEqual([]);
    expect((await request(app).get('/api/orders?state=paid,flying')).status).toBe(400);
    expect((await request(app).get('/api/orders?owner=zed')).status).toBe(400);
    expect((await request(app).get('/api/orders?owner=cara')).body).toEqual([]);  // valid user, owns nothing
  });

  test('stats count every state and sum revenue over paid/shipped/delivered', async () => {
    const zero = (await request(app).get('/api/stats')).body;
    expect(zero).toEqual({ counts: { draft: 0, submitted: 0, approved: 0, paid: 0, shipped: 0, delivered: 0, cancelled: 0, rejected: 0, refunded: 0 }, revenue: 0 });
    for (let i = 1; i <= 5; i++) await ready(i);           // total 6480 each (6000 + 480 tax)
    await bring(1, 'paid'); await bring(2, 'shipped'); await bring(3, 'delivered'); await bring(4, 'paid');
    await act(4, 'refund', 'cara', { note: 'refund it' });
    await act(5, 'cancel', 'ana');
    const s = (await request(app).get('/api/stats')).body;
    expect(s.counts).toMatchObject({ paid: 1, shipped: 1, delivered: 1, refunded: 1, cancelled: 1, draft: 0 });
    expect(s.revenue).toBe(6480 * 3);
  });
});

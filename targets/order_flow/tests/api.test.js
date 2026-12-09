const request = require('supertest');
const app = require('../index');

const create = (owner = 'ana', shippingAddress = '1 Main St') => request(app).post('/api/orders').send({ owner, shippingAddress });
const items = (id, list) => request(app).put(`/api/orders/${id}/items`).send({ items: list });
const act = (id, action, actor, extra = {}) => request(app).post(`/api/orders/${id}/transitions`).send({ action, actor, ...extra });

beforeEach(async () => { await request(app).post('/api/reset'); });

describe('Order workflow API (visible)', () => {
  test('users are fixed', async () => {
    const res = await request(app).get('/api/users');
    expect(res.status).toBe(200);
    expect(res.body.map(u => u.id)).toEqual(['ana', 'ben', 'cara', 'dan', 'eve']);
    expect(res.body[2].role).toBe('manager');
  });

  test('create a draft order; money starts at zero', async () => {
    const res = await create();
    expect(res.status).toBe(201);
    expect(res.body).toMatchObject({ id: 1, owner: 'ana', state: 'draft', items: [], total: 0, history: [] });
  });

  test('items set money fields (no discount, shipping charged below $50)', async () => {
    await create();
    const res = await items(1, [{ sku: 'A-1', qty: 1, unitPrice: 4999 }]);
    expect(res.status).toBe(200);
    expect(res.body).toMatchObject({ subtotal: 4999, discount: 0, tax: 400, shipping: 500, total: 5899 });
  });

  test('happy path draft -> submitted -> approved -> paid', async () => {
    await create();
    await items(1, [{ sku: 'A-1', qty: 2, unitPrice: 3000 }]);
    expect((await act(1, 'submit', 'ana')).body.state).toBe('submitted');
    expect((await act(1, 'approve', 'cara')).body.state).toBe('approved');
    const paid = await act(1, 'pay', 'ana');
    expect(paid.status).toBe(200);
    expect(paid.body.state).toBe('paid');
    expect(paid.body.history.map(h => h.action)).toEqual(['submit', 'approve', 'pay']);
  });

  test('illegal transition is 409 with the allowed list', async () => {
    await create();
    const res = await act(1, 'pay', 'ana');
    expect(res.status).toBe(409);
    expect(res.body).toMatchObject({ code: 'ILLEGAL_TRANSITION', from: 'draft', allowed: ['cancel', 'submit'] });
  });

  test('only a manager may approve', async () => {
    await create();
    await items(1, [{ sku: 'A-1', qty: 1, unitPrice: 100 }]);
    await act(1, 'submit', 'ana');
    const res = await act(1, 'approve', 'ana');
    expect(res.status).toBe(403);
    expect(res.body.code).toBe('FORBIDDEN');
  });

  test('submitting an empty draft is 422 NO_ITEMS', async () => {
    await create();
    const res = await act(1, 'submit', 'ana');
    expect(res.status).toBe(422);
    expect(res.body).toMatchObject({ code: 'PRECONDITION_FAILED', reason: 'NO_ITEMS' });
  });

  test('unknown order is 404', async () => {
    expect((await request(app).get('/api/orders/99')).status).toBe(404);
    expect((await act(99, 'submit', 'ana')).body).toEqual({ error: 'Order not found' });
  });
});

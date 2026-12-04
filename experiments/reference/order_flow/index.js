const express = require('express');
const path = require('path');

const app = express();
app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));

const USERS = [
  { id: 'ana', name: 'Ana', role: 'customer' },
  { id: 'ben', name: 'Ben', role: 'customer' },
  { id: 'cara', name: 'Cara', role: 'manager' },
  { id: 'dan', name: 'Dan', role: 'manager' },
  { id: 'eve', name: 'Eve', role: 'warehouse' },
];
const userById = (id) => USERS.find(u => u.id === id);

const STATES = ['draft', 'submitted', 'approved', 'paid', 'shipped', 'delivered', 'cancelled', 'rejected', 'refunded'];

// action -> { from: [...], to, who(actor, order), pre(order, note) -> reason|null }
const isOwner = (a, o) => a.id === o.owner;
const isManager = (a) => a.role === 'manager';
const isWarehouse = (a) => a.role === 'warehouse';
const noteOk = (note) => typeof note === 'string' && note.trim().length >= 5;
const TRANSITIONS = {
  submit:  { from: ['draft'], to: 'submitted', who: isOwner, pre: (o) => o.items.length ? null : 'NO_ITEMS' },
  approve: { from: ['submitted'], to: 'approved', who: (a) => isManager(a), pre: () => null },
  reject:  { from: ['submitted'], to: 'rejected', who: (a) => isManager(a), pre: (o, n) => noteOk(n) ? null : 'NOTE_REQUIRED' },
  reopen:  { from: ['rejected'], to: 'draft', who: isOwner, pre: () => null },
  pay:     { from: ['approved'], to: 'paid', who: isOwner, pre: () => null },
  ship:    { from: ['paid'], to: 'shipped', who: (a) => isWarehouse(a), pre: (o) => o.shippingAddress.trim() ? null : 'NO_ADDRESS' },
  deliver: { from: ['shipped'], to: 'delivered', who: (a) => isWarehouse(a), pre: () => null },
  cancel:  { from: ['draft', 'submitted', 'approved'], to: 'cancelled', who: (a, o) => isOwner(a, o) || isManager(a), pre: () => null },
  refund:  { from: ['paid', 'shipped', 'delivered'], to: 'refunded', who: (a) => isManager(a), pre: (o, n) => noteOk(n) ? null : 'NOTE_REQUIRED' },
};
const ACTIONS = Object.keys(TRANSITIONS);
const allowedFrom = (state) => ACTIONS.filter(a => TRANSITIONS[a].from.includes(state)).sort();

let orders = [];
let nextId = 1;
let idem = new Map(); // `${orderId}:${key}` -> { action, body }

const now = () => new Date().toISOString();
const bad = (res, msg) => res.status(400).json({ error: msg });
const notFound = (res) => res.status(404).json({ error: 'Order not found' });
const locked = (res) => res.status(409).json({ error: 'Order is locked in its current state', code: 'LOCKED' });

function computeMoney(o) {
  const subtotal = o.items.reduce((s, it) => s + it.qty * it.unitPrice, 0);
  const discount = subtotal >= 10000 ? Math.round(subtotal * 0.10) : 0;
  const after = subtotal - discount;
  const tax = Math.round(after * 0.08);
  const shipping = o.items.length === 0 ? 0 : (after < 5000 ? 500 : 0);
  Object.assign(o, { subtotal, discount, tax, shipping, total: after + tax + shipping });
}

function validateItems(items) {
  if (!Array.isArray(items)) return 'items must be an array';
  const out = [];
  for (const it of items) {
    if (!it || typeof it !== 'object') return 'invalid item';
    const sku = typeof it.sku === 'string' ? it.sku.trim() : '';
    if (!sku || sku.length > 20) return 'invalid sku';
    if (!Number.isInteger(it.qty) || it.qty < 1 || it.qty > 99) return 'invalid qty';
    if (!Number.isInteger(it.unitPrice) || it.unitPrice < 0) return 'invalid unitPrice';
    out.push({ sku, qty: it.qty, unitPrice: it.unitPrice });
  }
  return out;
}

const findOrder = (req) => orders.find(o => o.id === Number(req.params.id));
const clone = (o) => JSON.parse(JSON.stringify(o));

app.get('/api/users', (req, res) => res.json(USERS));

app.post('/api/reset', (req, res) => { orders = []; nextId = 1; idem = new Map(); res.status(204).end(); });

app.post('/api/orders', (req, res) => {
  const { owner, shippingAddress } = req.body || {};
  const u = userById(owner);
  if (!u || u.role !== 'customer') return bad(res, 'owner must be an existing customer');
  if (shippingAddress !== undefined && typeof shippingAddress !== 'string') return bad(res, 'shippingAddress must be a string');
  const t = now();
  const o = { id: nextId++, owner, state: 'draft', items: [], shippingAddress: shippingAddress || '',
    subtotal: 0, discount: 0, tax: 0, shipping: 0, total: 0, createdAt: t, updatedAt: t, history: [] };
  orders.push(o);
  res.status(201).json(o);
});

app.get('/api/orders', (req, res) => {
  let list = orders.slice();
  if (req.query.state !== undefined) {
    const states = String(req.query.state).split(',');
    if (states.some(s => !STATES.includes(s))) return bad(res, 'unknown state');
    list = list.filter(o => states.includes(o.state));
  }
  if (req.query.owner !== undefined) {
    if (!userById(req.query.owner)) return bad(res, 'unknown owner');
    list = list.filter(o => o.owner === req.query.owner);
  }
  list.sort((a, b) => (a.updatedAt < b.updatedAt ? 1 : a.updatedAt > b.updatedAt ? -1 : b.id - a.id));
  res.json(list);
});

app.get('/api/stats', (req, res) => {
  const counts = Object.fromEntries(STATES.map(s => [s, 0]));
  let revenue = 0;
  for (const o of orders) {
    counts[o.state]++;
    if (['paid', 'shipped', 'delivered'].includes(o.state)) revenue += o.total;
  }
  res.json({ counts, revenue });
});

app.get('/api/orders/:id', (req, res) => {
  const o = findOrder(req);
  if (!o) return notFound(res);
  res.json(o);
});

app.get('/api/orders/:id/history', (req, res) => {
  const o = findOrder(req);
  if (!o) return notFound(res);
  res.json(o.history.slice().reverse());
});

app.put('/api/orders/:id/items', (req, res) => {
  const o = findOrder(req);
  if (!o) return notFound(res);
  if (o.state !== 'draft') return locked(res);
  const items = validateItems((req.body || {}).items);
  if (typeof items === 'string') return bad(res, items);
  o.items = items;
  computeMoney(o);
  o.updatedAt = now();
  res.json(o);
});

app.patch('/api/orders/:id', (req, res) => {
  const o = findOrder(req);
  if (!o) return notFound(res);
  if (!['draft', 'submitted', 'approved'].includes(o.state)) return locked(res);
  const body = req.body || {};
  const keys = Object.keys(body);
  if (keys.some(k => k !== 'shippingAddress') || typeof body.shippingAddress !== 'string') return bad(res, 'only shippingAddress (string) may be changed');
  o.shippingAddress = body.shippingAddress;
  o.updatedAt = now();
  res.json(o);
});

app.delete('/api/orders/:id', (req, res) => {
  const o = findOrder(req);
  if (!o) return notFound(res);
  if (o.state !== 'draft') return locked(res);
  orders = orders.filter(x => x !== o);
  res.status(204).end();
});

app.post('/api/orders/:id/transitions', (req, res) => {
  const o = findOrder(req);
  if (!o) return notFound(res);
  const { action, actor, note } = req.body || {};
  if (!ACTIONS.includes(action)) return bad(res, 'unknown action');
  const a = userById(actor);
  if (!a) return bad(res, 'unknown actor');
  if (note !== undefined && typeof note !== 'string') return bad(res, 'note must be a string');

  const key = req.get('Idempotency-Key');
  const idemKey = key ? `${o.id}:${key}` : null;
  if (idemKey && idem.has(idemKey)) {
    const rec = idem.get(idemKey);
    if (rec.action !== action) return res.status(409).json({ error: 'Idempotency-Key was used with a different action', code: 'IDEMPOTENCY_MISMATCH' });
    res.set('Idempotent-Replayed', 'true');
    return res.status(200).json(rec.body);
  }

  const t = TRANSITIONS[action];
  if (!t.from.includes(o.state)) {
    return res.status(409).json({ error: `cannot ${action} from ${o.state}`, code: 'ILLEGAL_TRANSITION', from: o.state, allowed: allowedFrom(o.state) });
  }
  if (!t.who(a, o)) return res.status(403).json({ error: `${a.name} may not ${action} this order`, code: 'FORBIDDEN' });
  const reason = t.pre(o, note);
  if (reason) return res.status(422).json({ error: `precondition failed: ${reason}`, code: 'PRECONDITION_FAILED', reason });

  const from = o.state;
  o.state = t.to;
  o.updatedAt = now();
  o.history.push({ seq: o.history.length + 1, action, from, to: t.to, actor, note: typeof note === 'string' ? note.trim() : null, at: o.updatedAt });
  const body = clone(o);
  if (idemKey) idem.set(idemKey, { action, body });
  res.status(200).json(body);
});

module.exports = app;
if (require.main === module) app.listen(3000, () => console.log('order_flow on http://localhost:3000'));

const express = require('express');
const path = require('path');

const app = express();
app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));

// ------------------------------------------------------------------ state
const USERS = [
  { id: 'ava', name: 'Ava', role: 'admin' },
  { id: 'sam', name: 'Sam', role: 'sales' },
  { id: 'sue', name: 'Sue', role: 'sales' },
  { id: 'wes', name: 'Wes', role: 'warehouse' },
];
const WH = ['A', 'B'];
let S;
function reset() {
  S = { products: new Map(), stock: new Map(), suppliers: [], pos: [], customers: [], coupons: new Map(),
    orders: [], transfers: [], returns: [], audit: [], ids: { supplier: 1, po: 1, customer: 1, order: 1, transfer: 1, return: 1 } };
}
reset();
const now = () => new Date().toISOString();
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const isDate = (s) => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s) && !isNaN(Date.parse(s)) && new Date(s).toISOString().slice(0, 10) === s;
const isInt = (v) => Number.isInteger(v);
const nextId = (k) => S.ids[k]++;
const bad = (res, m) => res.status(400).json({ error: m });
const nf = (res, what) => res.status(404).json({ error: `${what} not found` });
const conflict = (res, code, extra = {}, msg) => res.status(409).json({ error: msg || code, code, ...extra });
const nameOk = (n) => typeof n === 'string' && n.trim().length > 0 && n.trim().length <= 60;
const emailOk = (e) => typeof e === 'string' && e.split('@').length === 2 && e.split('@').every(p => p.length > 0);

// ------------------------------------------------------------------ auth
const ROLE_CAN = (roles) => (req, res, next) => {
  if (!req.user) return res.status(401).json({ error: 'unauthenticated' });
  if (req.user.role !== 'admin' && !roles.includes(req.user.role)) return res.status(403).json({ error: 'forbidden' });
  next();
};
const ANY = ROLE_CAN(['admin', 'sales', 'warehouse']);
const ADMIN = ROLE_CAN([]);
const SALES = ROLE_CAN(['sales']);
const WAREHOUSE = ROLE_CAN(['warehouse']);

app.use('/api', (req, res, next) => {
  if (req.path === '/users' || req.path === '/reset') return next();
  const u = USERS.find(x => x.id === req.get('X-User'));
  req.user = u || null;
  if (!u) return res.status(401).json({ error: 'unauthenticated' });
  next();
});

function audit(req, entity, entityId, action, details) {
  S.audit.push({ seq: S.audit.length + 1, at: now(), actor: req.user.id, entity, entityId, action, details });
}

// ------------------------------------------------------------------ stock helpers
const stockOf = (sku) => { if (!S.stock.has(sku)) S.stock.set(sku, { A: { onHand: 0, reserved: 0 }, B: { onHand: 0, reserved: 0 } }); return S.stock.get(sku); };
const avail = (sku, w) => stockOf(sku)[w].onHand - stockOf(sku)[w].reserved;
function invRow(p) {
  const st = stockOf(p.sku);
  const available = avail(p.sku, 'A') + avail(p.sku, 'B');
  return { sku: p.sku, name: p.name, status: p.status, reorderPoint: p.reorderPoint, avgCost: p.avgCost,
    A: { ...st.A }, B: { ...st.B }, available, low: available < p.reorderPoint };
}
const sortedProducts = () => [...S.products.values()].sort((a, b) => a.sku < b.sku ? -1 : 1);

// ------------------------------------------------------------------ users / reset / audit
app.get('/api/users', (req, res) => res.json(USERS));
app.post('/api/reset', (req, res) => { reset(); res.status(204).end(); });

const ENTITIES = ['product', 'supplier', 'purchase_order', 'customer', 'order', 'coupon', 'transfer', 'return'];
const ACTIONS = ['create', 'update', 'delete', 'receive', 'confirm', 'ship', 'deliver', 'cancel', 'transfer', 'return'];
app.get('/api/audit', ANY, (req, res) => {
  const q = req.query;
  let limit = 20, offset = 0;
  if (q.limit !== undefined) { limit = Number(q.limit); if (!isInt(limit) || limit < 1 || limit > 100) return bad(res, 'invalid limit'); }
  if (q.offset !== undefined) { offset = Number(q.offset); if (!isInt(offset) || offset < 0) return bad(res, 'invalid offset'); }
  if (q.entity !== undefined && !ENTITIES.includes(q.entity)) return bad(res, 'invalid entity');
  if (q.action !== undefined && !ACTIONS.includes(q.action)) return bad(res, 'invalid action');
  let items = S.audit.slice().reverse();
  if (q.entity) items = items.filter(a => a.entity === q.entity);
  if (q.entityId !== undefined) items = items.filter(a => String(a.entityId) === String(q.entityId));
  if (q.action) items = items.filter(a => a.action === q.action);
  res.json({ total: items.length, items: items.slice(offset, offset + limit) });
});

// ------------------------------------------------------------------ products
app.get('/api/products', ANY, (req, res) => {
  let list = sortedProducts();
  if (req.query.status !== undefined) { if (!['active', 'discontinued'].includes(req.query.status)) return bad(res, 'invalid status'); list = list.filter(p => p.status === req.query.status); }
  if (req.query.q) { const q = String(req.query.q).toLowerCase(); list = list.filter(p => p.name.toLowerCase().includes(q) || p.sku.toLowerCase().includes(q)); }
  res.json(list);
});
app.get('/api/products/:sku', ANY, (req, res) => { const p = S.products.get(req.params.sku); if (!p) return nf(res, 'Product'); res.json(p); });
app.post('/api/products', ADMIN, (req, res) => {
  const b = req.body || {};
  if (typeof b.sku !== 'string' || !/^[A-Z0-9-]{3,12}$/.test(b.sku)) return bad(res, 'invalid sku');
  if (!nameOk(b.name)) return bad(res, 'invalid name');
  if (!isInt(b.price) || b.price < 0) return bad(res, 'invalid price');
  if (b.reorderPoint !== undefined && (!isInt(b.reorderPoint) || b.reorderPoint < 0)) return bad(res, 'invalid reorderPoint');
  if (b.status !== undefined && !['active', 'discontinued'].includes(b.status)) return bad(res, 'invalid status');
  if (S.products.has(b.sku)) return conflict(res, 'DUPLICATE_SKU');
  const t = now();
  const p = { sku: b.sku, name: b.name.trim(), price: b.price, reorderPoint: b.reorderPoint || 0, status: b.status || 'active', avgCost: 0, createdAt: t, updatedAt: t };
  S.products.set(p.sku, p); stockOf(p.sku);
  audit(req, 'product', p.sku, 'create', { sku: p.sku });
  res.status(201).json(p);
});
app.patch('/api/products/:sku', ADMIN, (req, res) => {
  const p = S.products.get(req.params.sku); if (!p) return nf(res, 'Product');
  const b = req.body || {}; const keys = Object.keys(b);
  if (!keys.length || keys.some(k => !['name', 'price', 'reorderPoint', 'status'].includes(k))) return bad(res, 'invalid fields');
  if (b.name !== undefined && !nameOk(b.name)) return bad(res, 'invalid name');
  if (b.price !== undefined && (!isInt(b.price) || b.price < 0)) return bad(res, 'invalid price');
  if (b.reorderPoint !== undefined && (!isInt(b.reorderPoint) || b.reorderPoint < 0)) return bad(res, 'invalid reorderPoint');
  if (b.status !== undefined && !['active', 'discontinued'].includes(b.status)) return bad(res, 'invalid status');
  for (const k of keys) p[k] = k === 'name' ? b[k].trim() : b[k];
  p.updatedAt = now();
  audit(req, 'product', p.sku, 'update', { fields: keys });
  res.json(p);
});
app.delete('/api/products/:sku', ADMIN, (req, res) => {
  const p = S.products.get(req.params.sku); if (!p) return nf(res, 'Product');
  const st = stockOf(p.sku);
  const used = st.A.onHand > 0 || st.B.onHand > 0 || S.orders.some(o => o.lines.some(l => l.sku === p.sku)) || S.pos.some(o => o.lines.some(l => l.sku === p.sku));
  if (used) return conflict(res, 'PRODUCT_IN_USE');
  S.products.delete(p.sku); S.stock.delete(p.sku);
  audit(req, 'product', p.sku, 'delete', { sku: p.sku });
  res.status(204).end();
});

// ------------------------------------------------------------------ suppliers / customers (shared)
function partyRoutes(kind, listKey, idKey, writeMw, what) {
  app.get(`/api/${kind}`, ANY, (req, res) => res.json(S[listKey]));
  app.get(`/api/${kind}/:id`, ANY, (req, res) => { const x = S[listKey].find(s => s.id === Number(req.params.id)); if (!x) return nf(res, what); res.json(x); });
  app.post(`/api/${kind}`, writeMw, (req, res) => {
    const b = req.body || {};
    if (!nameOk(b.name)) return bad(res, 'invalid name');
    if (!emailOk(b.email)) return bad(res, 'invalid email');
    const x = { id: nextId(idKey), name: b.name.trim(), email: b.email, createdAt: now() };
    S[listKey].push(x);
    audit(req, idKey, x.id, 'create', { id: x.id });
    res.status(201).json(x);
  });
  app.patch(`/api/${kind}/:id`, writeMw, (req, res) => {
    const x = S[listKey].find(s => s.id === Number(req.params.id)); if (!x) return nf(res, what);
    const b = req.body || {}; const keys = Object.keys(b);
    if (!keys.length || keys.some(k => !['name', 'email'].includes(k))) return bad(res, 'invalid fields');
    if (b.name !== undefined && !nameOk(b.name)) return bad(res, 'invalid name');
    if (b.email !== undefined && !emailOk(b.email)) return bad(res, 'invalid email');
    if (b.name !== undefined) x.name = b.name.trim();
    if (b.email !== undefined) x.email = b.email;
    audit(req, idKey, x.id, 'update', { fields: keys });
    res.json(x);
  });
}
partyRoutes('suppliers', 'suppliers', 'supplier', ADMIN, 'Supplier');
partyRoutes('customers', 'customers', 'customer', SALES, 'Customer');

// ------------------------------------------------------------------ purchase orders
function validateLines(res, lines, qtyMax, costKey) {
  if (!Array.isArray(lines) || !lines.length) return bad(res, 'lines required') || true;
  const seen = new Set();
  for (const l of lines) {
    if (!l || typeof l !== 'object') return bad(res, 'invalid line') || true;
    if (!isInt(l.qty) || l.qty < 1 || l.qty > qtyMax) return bad(res, 'invalid qty') || true;
    if (costKey && (!isInt(l[costKey]) || l[costKey] < 0)) return bad(res, `invalid ${costKey}`) || true;
    if (typeof l.sku !== 'string') return bad(res, 'invalid sku') || true;
    if (seen.has(l.sku)) return bad(res, 'duplicate sku') || true;
    seen.add(l.sku);
  }
  for (const l of lines) {
    const p = S.products.get(l.sku);
    if (!p) return nf(res, 'Product') || true;
    if (p.status === 'discontinued') return conflict(res, 'PRODUCT_DISCONTINUED', { sku: l.sku }) || true;
  }
  return false;
}
app.get('/api/purchase-orders', ANY, (req, res) => {
  let list = S.pos;
  if (req.query.status !== undefined) { if (!['open', 'received', 'cancelled'].includes(req.query.status)) return bad(res, 'invalid status'); list = list.filter(o => o.status === req.query.status); }
  res.json(list);
});
app.get('/api/purchase-orders/:id', ANY, (req, res) => { const o = S.pos.find(x => x.id === Number(req.params.id)); if (!o) return nf(res, 'Purchase order'); res.json(o); });
app.post('/api/purchase-orders', ADMIN, (req, res) => {
  const b = req.body || {};
  if (!S.suppliers.find(s => s.id === b.supplierId)) return nf(res, 'Supplier');
  if (!WH.includes(b.warehouse)) return bad(res, 'invalid warehouse');
  if (validateLines(res, b.lines, 10000, 'unitCost')) return;
  const po = { id: nextId('po'), supplierId: b.supplierId, status: 'open', lines: b.lines.map(l => ({ sku: l.sku, qty: l.qty, unitCost: l.unitCost })), warehouse: b.warehouse, createdAt: now(), receivedAt: null };
  S.pos.push(po);
  audit(req, 'purchase_order', po.id, 'create', { id: po.id });
  res.status(201).json(po);
});
app.post('/api/purchase-orders/:id/receive', WAREHOUSE, (req, res) => {
  const po = S.pos.find(x => x.id === Number(req.params.id)); if (!po) return nf(res, 'Purchase order');
  if (po.status === 'received') return conflict(res, 'ALREADY_RECEIVED');
  if (po.status !== 'open') return conflict(res, 'ILLEGAL_TRANSITION');
  for (const l of po.lines) {
    const p = S.products.get(l.sku); const st = stockOf(l.sku);
    const before = st.A.onHand + st.B.onHand;
    p.avgCost = Math.round((before * p.avgCost + l.qty * l.unitCost) / (before + l.qty));
    st[po.warehouse].onHand += l.qty;
    p.updatedAt = now();
  }
  po.status = 'received'; po.receivedAt = now();
  audit(req, 'purchase_order', po.id, 'receive', { lines: po.lines.length });
  res.json(po);
});
app.post('/api/purchase-orders/:id/cancel', ADMIN, (req, res) => {
  const po = S.pos.find(x => x.id === Number(req.params.id)); if (!po) return nf(res, 'Purchase order');
  if (po.status !== 'open') return conflict(res, 'ILLEGAL_TRANSITION');
  po.status = 'cancelled';
  audit(req, 'purchase_order', po.id, 'cancel', { from: 'open', to: 'cancelled' });
  res.json(po);
});

// ------------------------------------------------------------------ inventory
app.get('/api/inventory', ANY, (req, res) => res.json(sortedProducts().map(invRow)));
app.get('/api/inventory/:sku', ANY, (req, res) => { const p = S.products.get(req.params.sku); if (!p) return nf(res, 'Product'); res.json(invRow(p)); });
app.get('/api/transfers', ANY, (req, res) => res.json(S.transfers.slice().reverse()));
app.post('/api/transfers', WAREHOUSE, (req, res) => {
  const b = req.body || {};
  if (typeof b.sku !== 'string' || !S.products.has(b.sku)) return S.products.has(b.sku) ? bad(res, 'invalid sku') : nf(res, 'Product');
  if (!WH.includes(b.from) || !WH.includes(b.to) || b.from === b.to) return bad(res, 'invalid warehouses');
  if (!isInt(b.qty) || b.qty < 1) return bad(res, 'invalid qty');
  const a = avail(b.sku, b.from);
  if (b.qty > a) return conflict(res, 'INSUFFICIENT_STOCK', { sku: b.sku, requested: b.qty, available: a });
  const st = stockOf(b.sku); st[b.from].onHand -= b.qty; st[b.to].onHand += b.qty;
  const t = { id: nextId('transfer'), sku: b.sku, from: b.from, to: b.to, qty: b.qty, at: now() };
  S.transfers.push(t);
  audit(req, 'transfer', t.id, 'transfer', { sku: t.sku, from: t.from, to: t.to, qty: t.qty });
  res.status(201).json(t);
});
app.post('/api/inventory/:sku/adjust', ADMIN, (req, res) => {
  const p = S.products.get(req.params.sku); if (!p) return nf(res, 'Product');
  const b = req.body || {};
  if (!WH.includes(b.warehouse)) return bad(res, 'invalid warehouse');
  if (!isInt(b.delta) || b.delta === 0) return bad(res, 'invalid delta');
  if (typeof b.reason !== 'string' || !b.reason.trim()) return bad(res, 'reason required');
  const st = stockOf(p.sku)[b.warehouse];
  if (st.onHand + b.delta < st.reserved) return conflict(res, 'INSUFFICIENT_STOCK', { sku: p.sku, requested: -b.delta, available: st.onHand - st.reserved });
  st.onHand += b.delta; p.updatedAt = now();
  audit(req, 'product', p.sku, 'update', { fields: ['onHand'], warehouse: b.warehouse, delta: b.delta, reason: b.reason });
  res.json(invRow(p));
});

// ------------------------------------------------------------------ coupons
app.get('/api/coupons', ANY, (req, res) => res.json([...S.coupons.values()]));
app.get('/api/coupons/:code', ANY, (req, res) => { const c = S.coupons.get(req.params.code); if (!c) return nf(res, 'Coupon'); res.json(c); });
app.post('/api/coupons', ADMIN, (req, res) => {
  const b = req.body || {};
  if (typeof b.code !== 'string' || !/^[A-Z0-9]{4,10}$/.test(b.code)) return bad(res, 'invalid code');
  if (!['percent', 'fixed'].includes(b.type)) return bad(res, 'invalid type');
  if (!isInt(b.value) || b.value < 1 || (b.type === 'percent' && b.value > 100)) return bad(res, 'invalid value');
  if (b.minSubtotal !== undefined && (!isInt(b.minSubtotal) || b.minSubtotal < 0)) return bad(res, 'invalid minSubtotal');
  if (b.expires !== undefined && b.expires !== null && !isDate(b.expires)) return bad(res, 'invalid expires');
  if (b.maxUses !== undefined && b.maxUses !== null && (!isInt(b.maxUses) || b.maxUses < 1)) return bad(res, 'invalid maxUses');
  if (S.coupons.has(b.code)) return conflict(res, 'DUPLICATE_CODE');
  const c = { code: b.code, type: b.type, value: b.value, minSubtotal: b.minSubtotal || 0, expires: b.expires ?? null, maxUses: b.maxUses ?? null, uses: 0, createdAt: now() };
  S.coupons.set(c.code, c);
  audit(req, 'coupon', c.code, 'create', { id: c.code });
  res.status(201).json(c);
});
function couponProblem(c, date, subtotal) {
  if (c.expires && date > c.expires) return 'EXPIRED';
  if (c.maxUses !== null && c.uses >= c.maxUses) return 'EXHAUSTED';
  if (subtotal < c.minSubtotal) return 'MIN_SUBTOTAL';
  return null;
}

// ------------------------------------------------------------------ orders
function money(o) {
  o.subtotal = o.lines.reduce((s, l) => s + l.qty * l.unitPrice, 0);
  const c = o.coupon ? S.coupons.get(o.coupon) : null;
  o.discount = !c ? 0 : c.type === 'percent' ? Math.round(o.subtotal * c.value / 100) : Math.min(c.value, o.subtotal);
  const after = o.subtotal - o.discount;
  o.tax = Math.round(after * 0.08);
  o.shipping = after >= 5000 ? 0 : 500;
  o.total = after + o.tax + o.shipping;
}
const findOrder = (req) => S.orders.find(o => o.id === Number(req.params.id));
app.get('/api/orders', ANY, (req, res) => {
  const q = req.query; let list = S.orders.slice();
  if (q.status !== undefined) { if (!['draft', 'confirmed', 'shipped', 'delivered', 'cancelled'].includes(q.status)) return bad(res, 'invalid status'); list = list.filter(o => o.status === q.status); }
  if (q.customerId !== undefined) list = list.filter(o => o.customerId === Number(q.customerId));
  for (const k of ['from', 'to']) if (q[k] !== undefined && !isDate(q[k])) return bad(res, `invalid ${k}`);
  if (q.from) list = list.filter(o => o.placedOn >= q.from);
  if (q.to) list = list.filter(o => o.placedOn <= q.to);
  list.sort((a, b) => a.placedOn < b.placedOn ? 1 : a.placedOn > b.placedOn ? -1 : b.id - a.id);
  res.json(list);
});
app.get('/api/orders/:id', ANY, (req, res) => { const o = findOrder(req); if (!o) return nf(res, 'Order'); res.json(o); });
app.post('/api/orders', SALES, (req, res) => {
  const b = req.body || {};
  if (!S.customers.find(c => c.id === b.customerId)) return nf(res, 'Customer');
  if (b.placedOn !== undefined && !isDate(b.placedOn)) return bad(res, 'invalid placedOn');
  if (b.coupon !== undefined && b.coupon !== null && (typeof b.coupon !== 'string')) return bad(res, 'invalid coupon');
  if (validateLines(res, b.lines, 1000, null)) return;
  if (b.coupon && !S.coupons.has(b.coupon)) return nf(res, 'Coupon');
  const t = now();
  const o = { id: nextId('order'), customerId: b.customerId, status: 'draft', placedOn: b.placedOn || today(),
    lines: b.lines.map(l => ({ sku: l.sku, qty: l.qty, unitPrice: S.products.get(l.sku).price, allocations: [] })),
    coupon: b.coupon || null, subtotal: 0, discount: 0, tax: 0, shipping: 0, total: 0,
    createdAt: t, updatedAt: t, confirmedAt: null, shippedAt: null, deliveredAt: null, cancelledAt: null };
  money(o); S.orders.push(o);
  audit(req, 'order', o.id, 'create', { id: o.id });
  res.status(201).json(o);
});
app.put('/api/orders/:id/lines', SALES, (req, res) => {
  const o = findOrder(req); if (!o) return nf(res, 'Order');
  if (o.status !== 'draft') return conflict(res, 'LOCKED');
  if (validateLines(res, (req.body || {}).lines, 1000, null)) return;
  o.lines = req.body.lines.map(l => ({ sku: l.sku, qty: l.qty, unitPrice: S.products.get(l.sku).price, allocations: [] }));
  money(o); o.updatedAt = now();
  audit(req, 'order', o.id, 'update', { fields: ['lines'] });
  res.json(o);
});
app.patch('/api/orders/:id', SALES, (req, res) => {
  const o = findOrder(req); if (!o) return nf(res, 'Order');
  if (o.status !== 'draft') return conflict(res, 'LOCKED');
  const b = req.body || {}; const keys = Object.keys(b);
  if (keys.length !== 1 || keys[0] !== 'coupon' || (b.coupon !== null && typeof b.coupon !== 'string')) return bad(res, 'only coupon may be changed');
  if (b.coupon && !S.coupons.has(b.coupon)) return nf(res, 'Coupon');
  o.coupon = b.coupon || null; money(o); o.updatedAt = now();
  audit(req, 'order', o.id, 'update', { fields: ['coupon'] });
  res.json(o);
});
const TR = { confirm: ['draft', 'confirmed'], ship: ['confirmed', 'shipped'], deliver: ['shipped', 'delivered'], cancel: [['draft', 'confirmed'], 'cancelled'] };
function transition(action, mw) {
  app.post(`/api/orders/:id/${action}`, mw, (req, res) => {
    const o = findOrder(req); if (!o) return nf(res, 'Order');
    const [from, to] = TR[action];
    if (!(Array.isArray(from) ? from : [from]).includes(o.status)) return conflict(res, 'ILLEGAL_TRANSITION', { from: o.status });
    const prev = o.status;
    if (action === 'confirm') {
      money(o);
      const c = o.coupon ? S.coupons.get(o.coupon) : null;
      if (c) { const r = couponProblem(c, o.placedOn, o.subtotal); if (r) return conflict(res, 'COUPON_INVALID', { reason: r }); }
      const plan = [];
      for (const l of o.lines) {
        const a = { A: avail(l.sku, 'A'), B: avail(l.sku, 'B') };
        if (a.A + a.B < l.qty) return conflict(res, 'INSUFFICIENT_STOCK', { sku: l.sku, requested: l.qty, available: a.A + a.B });
        const order = a.B > a.A ? ['B', 'A'] : ['A', 'B'];
        let left = l.qty; const allocs = [];
        for (const w of order) { const take = Math.min(left, a[w]); if (take > 0) { allocs.push({ warehouse: w, qty: take }); left -= take; } }
        allocs.sort((x, y) => x.warehouse < y.warehouse ? -1 : 1);
        plan.push([l, allocs]);
      }
      for (const [l, allocs] of plan) { l.allocations = allocs; for (const al of allocs) stockOf(l.sku)[al.warehouse].reserved += al.qty; }
      if (c) c.uses += 1;
      o.confirmedAt = now();
    } else if (action === 'ship') {
      for (const l of o.lines) for (const al of l.allocations) { const st = stockOf(l.sku)[al.warehouse]; st.onHand -= al.qty; st.reserved -= al.qty; }
      o.shippedAt = now();
    } else if (action === 'deliver') {
      o.deliveredAt = now();
    } else if (action === 'cancel') {
      if (prev === 'confirmed') {
        for (const l of o.lines) for (const al of l.allocations) stockOf(l.sku)[al.warehouse].reserved -= al.qty;
        const c = o.coupon ? S.coupons.get(o.coupon) : null; if (c) c.uses -= 1;
      }
      o.cancelledAt = now();
    }
    o.status = to; o.updatedAt = now();
    audit(req, 'order', o.id, action, { from: prev, to });
    res.json(o);
  });
}
transition('confirm', SALES); transition('cancel', SALES); transition('ship', WAREHOUSE); transition('deliver', WAREHOUSE);

// ------------------------------------------------------------------ returns
app.get('/api/returns', ANY, (req, res) => { let l = S.returns; if (req.query.orderId !== undefined) l = l.filter(r => r.orderId === Number(req.query.orderId)); res.json(l); });
app.get('/api/returns/:id', ANY, (req, res) => { const r = S.returns.find(x => x.id === Number(req.params.id)); if (!r) return nf(res, 'Return'); res.json(r); });
app.post('/api/returns', SALES, (req, res) => {
  const b = req.body || {};
  const o = S.orders.find(x => x.id === b.orderId); if (!o) return nf(res, 'Order');
  if (!Array.isArray(b.lines) || !b.lines.length) return bad(res, 'lines required');
  if (o.status !== 'delivered') return conflict(res, 'ILLEGAL_TRANSITION', { from: o.status });
  const returned = (sku) => S.returns.filter(r => r.orderId === o.id).reduce((s, r) => s + r.lines.filter(l => l.sku === sku).reduce((a, l) => a + l.qty, 0), 0);
  const seen = new Set();
  for (const l of b.lines) {
    const ol = o.lines.find(x => x.sku === l.sku);
    if (!ol) return bad(res, 'sku not on order');
    if (!isInt(l.qty) || l.qty < 1 || l.qty > ol.qty - returned(l.sku)) return bad(res, 'invalid qty');
    if (!['restock', 'scrap'].includes(l.disposition)) return bad(res, 'invalid disposition');
    if (seen.has(l.sku)) return bad(res, 'duplicate sku'); seen.add(l.sku);
  }
  const ratio = o.subtotal ? 1 - o.discount / o.subtotal : 1;
  let base = 0;
  for (const l of b.lines) {
    const ol = o.lines.find(x => x.sku === l.sku);
    base += Math.round(l.qty * ol.unitPrice * ratio);
    if (l.disposition === 'restock') {
      // last allocation first, net of units already restocked for this sku
      const prior = S.returns.filter(r => r.orderId === o.id).reduce((s, r) => s + r.lines.filter(x => x.sku === l.sku && x.disposition === 'restock').reduce((a, x) => a + x.qty, 0), 0);
      let skip = prior, left = l.qty;
      for (const al of ol.allocations.slice().reverse()) {
        let cap = al.qty; const s = Math.min(skip, cap); cap -= s; skip -= s;
        const take = Math.min(left, cap); if (take > 0) { stockOf(l.sku)[al.warehouse].onHand += take; left -= take; }
      }
    }
  }
  const r = { id: nextId('return'), orderId: o.id, lines: b.lines.map(l => ({ sku: l.sku, qty: l.qty, disposition: l.disposition })), refund: base + Math.round(base * 0.08), createdAt: now() };
  S.returns.push(r);
  audit(req, 'return', r.id, 'return', { orderId: o.id, refund: r.refund });
  res.status(201).json(r);
});

// ------------------------------------------------------------------ reports
app.get('/api/reports/inventory', ANY, (req, res) => {
  const rows = sortedProducts().map(p => { const r = invRow(p); r.value = (r.A.onHand + r.B.onHand) * p.avgCost; return r; });
  res.json({ rows, totalValue: rows.reduce((s, r) => s + r.value, 0), lowStock: rows.filter(r => r.low).map(r => r.sku) });
});
const soldOrders = () => S.orders.filter(o => ['shipped', 'delivered'].includes(o.status));
app.get('/api/reports/sales', ANY, (req, res) => {
  const q = req.query;
  for (const k of ['from', 'to']) if (q[k] !== undefined && !isDate(q[k])) return bad(res, `invalid ${k}`);
  const byDay = new Map();
  for (const o of soldOrders()) {
    if ((q.from && o.placedOn < q.from) || (q.to && o.placedOn > q.to)) continue;
    const d = byDay.get(o.placedOn) || { date: o.placedOn, orders: 0, revenue: 0 };
    d.orders += 1; d.revenue += o.total; byDay.set(o.placedOn, d);
  }
  const days = [...byDay.values()].sort((a, b) => a.date < b.date ? -1 : 1);
  res.json({ days, totalOrders: days.reduce((s, d) => s + d.orders, 0), totalRevenue: days.reduce((s, d) => s + d.revenue, 0) });
});
app.get('/api/reports/top-products', ANY, (req, res) => {
  let limit = 5;
  if (req.query.limit !== undefined) { limit = Number(req.query.limit); if (!isInt(limit) || limit < 1 || limit > 50) return bad(res, 'invalid limit'); }
  const agg = new Map();
  for (const o of soldOrders()) for (const l of o.lines) {
    const a = agg.get(l.sku) || { sku: l.sku, name: (S.products.get(l.sku) || {}).name || l.sku, qty: 0, revenue: 0 };
    a.qty += l.qty; a.revenue += l.qty * l.unitPrice; agg.set(l.sku, a);
  }
  res.json([...agg.values()].sort((a, b) => b.qty - a.qty || (a.sku < b.sku ? -1 : 1)).slice(0, limit));
});

module.exports = app;
if (require.main === module) app.listen(3000, () => console.log('shop_ops on http://localhost:3000'));

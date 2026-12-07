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
const realToday = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
function reset() {
  S = { products: new Map(), stock: new Map(), suppliers: [], pos: [], customers: [], coupons: new Map(),
    orders: [], transfers: [], returns: [], audit: [], bundles: new Map(), invoices: [], shipments: [], notifications: [],
    priceChanges: [], priceHistory: new Map(), today: realToday(),
    ids: { supplier: 1, po: 1, customer: 1, order: 1, transfer: 1, return: 1, invoice: 1, shipment: 1, notification: 1, priceChange: 1 } };
}
reset();
const now = () => new Date().toISOString();
const today = () => S.today;
const TIER_RATE = { standard: 0, silver: 0.05, gold: 0.10 };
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

const ENTITIES = ['product', 'supplier', 'purchase_order', 'customer', 'order', 'coupon', 'transfer', 'return', 'bundle', 'invoice', 'shipment'];
const ACTIONS = ['create', 'update', 'delete', 'receive', 'confirm', 'ship', 'deliver', 'cancel', 'transfer', 'return', 'payment', 'void', 'event'];

// ------------------------------------------------------------------ notifications / low stock
function notify(role, type, message, ref) {
  S.notifications.push({ id: S.ids.notification++, at: now(), role, type, message, read: false, ref });
}
const totalAvail = (sku) => avail(sku, 'A') + avail(sku, 'B');
const totalOnHand = (sku) => stockOf(sku).A.onHand + stockOf(sku).B.onHand;
function withLowStock(skus, fn) {
  const before = {}; for (const k of skus) { const p = S.products.get(k); if (p) before[k] = totalOnHand(k) >= p.reorderPoint; }
  const out = fn();
  for (const k of skus) { const p = S.products.get(k); if (p && before[k] && totalOnHand(k) < p.reorderPoint) notify('admin', 'low_stock', `${k} is below its reorder point (${totalOnHand(k)} on hand < ${p.reorderPoint})`, { entity: 'product', id: k }); }
  return out;
}
function addHistory(sku, price, by, effective) { if (!S.priceHistory.has(sku)) S.priceHistory.set(sku, []); S.priceHistory.get(sku).push({ price, effective: effective || today(), by }); }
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
  if (S.bundles.has(p.sku)) return conflict(res, 'DUPLICATE_SKU');
  S.products.set(p.sku, p); stockOf(p.sku);
  addHistory(p.sku, p.price, req.user.id);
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
  const priceChanged = b.price !== undefined && b.price !== p.price;
  for (const k of keys) p[k] = k === 'name' ? b[k].trim() : b[k];
  p.updatedAt = now();
  if (priceChanged) addHistory(p.sku, p.price, req.user.id);
  audit(req, 'product', p.sku, 'update', { fields: keys });
  res.json(p);
});
app.delete('/api/products/:sku', ADMIN, (req, res) => {
  const p = S.products.get(req.params.sku); if (!p) return nf(res, 'Product');
  const st = stockOf(p.sku);
  const used = st.A.onHand > 0 || st.B.onHand > 0 || S.orders.some(o => o.lines.some(l => l.sku === p.sku || (l.components || []).some(c => c.sku === p.sku))) || S.pos.some(o => o.lines.some(l => l.sku === p.sku))
    || [...S.bundles.values()].some(bn => bn.components.some(c => c.sku === p.sku));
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
    if (idKey === 'customer') { x.tier = 'standard'; x.lifetime = 0; }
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
function validateLines(res, lines, qtyMax, costKey, allowBundles = false) {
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
    const bn = allowBundles ? S.bundles.get(l.sku) : null;
    if (!p && !bn) return nf(res, 'Product') || true;
    if (p && p.status === 'discontinued') return conflict(res, 'PRODUCT_DISCONTINUED', { sku: l.sku }) || true;
    if (bn && bundleView(bn).status === 'discontinued') return conflict(res, 'PRODUCT_DISCONTINUED', { sku: l.sku }) || true;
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
  for (const o of S.orders.filter(x => x.status === 'backordered').sort((a, b) => a.id - b.id)) {
    money(o);
    const c = o.coupon ? S.coupons.get(o.coupon) : null;
    if (c && couponProblem(c, o.placedOn, o.subtotal - o.tierDiscount)) continue;
    const planned = planAllocation(o);
    if (planned.error) continue;
    applyConfirm(req, o, planned.plan, { from: 'backordered', to: 'confirmed', purchaseOrderId: po.id });
    notify('sales', 'backorder_filled', `Order ${o.id} was filled by purchase order ${po.id}`, { entity: 'order', id: o.id });
  }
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
  withLowStock([p.sku], () => { st.onHand += b.delta; });
  p.updatedAt = now();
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
  o.tierDiscount = Math.round(o.subtotal * (TIER_RATE[o.tierAtOrder] || 0));
  const base = o.subtotal - o.tierDiscount;
  const c = o.coupon ? S.coupons.get(o.coupon) : null;
  o.discount = !c ? 0 : c.type === 'percent' ? Math.round(base * c.value / 100) : Math.min(c.value, base);
  const after = base - o.discount;
  o.tax = Math.round(after * 0.08);
  o.shipping = after >= 5000 ? 0 : 500;
  o.total = after + o.tax + o.shipping;
}
const findOrder = (req) => S.orders.find(o => o.id === Number(req.params.id));
app.get('/api/orders', ANY, (req, res) => {
  const q = req.query; let list = S.orders.slice();
  if (q.status !== undefined) { if (!['draft', 'confirmed', 'shipped', 'delivered', 'cancelled', 'backordered'].includes(q.status)) return bad(res, 'invalid status'); list = list.filter(o => o.status === q.status); }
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
  if (validateLines(res, b.lines, 1000, null, true)) return;
  if (b.coupon && !S.coupons.has(b.coupon)) return nf(res, 'Coupon');
  const t = now();
  const cust = S.customers.find(c => c.id === b.customerId);
  const o = { id: nextId('order'), customerId: b.customerId, status: 'draft', placedOn: b.placedOn || today(), tierAtOrder: cust.tier,
    lines: b.lines.map(makeLine),
    coupon: b.coupon || null, subtotal: 0, tierDiscount: 0, discount: 0, tax: 0, shipping: 0, total: 0, invoiceNumber: null,
    createdAt: t, updatedAt: t, confirmedAt: null, backorderedAt: null, shippedAt: null, deliveredAt: null, cancelledAt: null };
  money(o); S.orders.push(o);
  audit(req, 'order', o.id, 'create', { id: o.id });
  res.status(201).json(o);
});
app.put('/api/orders/:id/lines', SALES, (req, res) => {
  const o = findOrder(req); if (!o) return nf(res, 'Order');
  if (o.status !== 'draft') return conflict(res, 'LOCKED');
  if (validateLines(res, (req.body || {}).lines, 1000, null, true)) return;
  o.lines = req.body.lines.map(makeLine);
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
// ------------------------------------------------------------------ order lines, allocation, confirm/ship/deliver/cancel
function makeLine(l) {
  const p = S.products.get(l.sku);
  if (p) return { sku: l.sku, qty: l.qty, unitPrice: p.price, kind: 'product', allocations: [], components: [] };
  const bn = S.bundles.get(l.sku);
  return { sku: l.sku, qty: l.qty, unitPrice: bundleView(bn).price, kind: 'bundle', allocations: [],
    components: bn.components.map(c => ({ sku: c.sku, qty: c.qty * l.qty, allocations: [] })) };
}

// Plan allocations for every (component) line without touching stock. Returns {plan} or {error}.
function planAllocation(o) {
  const reserve = {};   // sku -> {A,B} planned so far (so two lines of the same sku see each other)
  const availLeft = (sku, w) => avail(sku, w) - ((reserve[sku] || {})[w] || 0);
  const plan = [];
  for (const l of o.lines) {
    const units = l.kind === 'bundle' ? l.components : [l];
    for (const u of units) {
      const a = { A: availLeft(u.sku, 'A'), B: availLeft(u.sku, 'B') };
      if (a.A + a.B < u.qty) return { error: { code: 'INSUFFICIENT_STOCK', sku: u.sku, requested: u.qty, available: a.A + a.B } };
      const order = a.B > a.A ? ['B', 'A'] : ['A', 'B'];
      let left = u.qty; const allocs = [];
      for (const w of order) { const take = Math.min(left, a[w]); if (take > 0) { allocs.push({ warehouse: w, qty: take }); left -= take; } }
      allocs.sort((x, y) => x.warehouse < y.warehouse ? -1 : 1);
      reserve[u.sku] = reserve[u.sku] || { A: 0, B: 0 };
      for (const al of allocs) reserve[u.sku][al.warehouse] += al.qty;
      plan.push([u, allocs]);
    }
  }
  return { plan };
}

function createInvoice(req, o) {
  const inv = { number: 'INV-' + String(nextId('invoice')).padStart(4, '0'), orderId: o.id, amount: o.total, paid: 0, credited: 0,
    status: 'unpaid', payments: [], creditNotes: [], createdAt: now(), voidedAt: null };
  S.invoices.push(inv); o.invoiceNumber = inv.number;
  audit(req, 'invoice', inv.number, 'create', { number: inv.number });
  return inv;
}

function applyConfirm(req, o, plan, auditDetails) {
  for (const [u, allocs] of plan) { u.allocations = allocs; for (const al of allocs) stockOf(u.sku)[al.warehouse].reserved += al.qty; }
  const c = o.coupon ? S.coupons.get(o.coupon) : null; if (c) c.uses += 1;
  const prev = o.status;
  o.status = 'confirmed'; o.confirmedAt = now(); o.updatedAt = now();
  audit(req, 'order', o.id, 'confirm', auditDetails || { from: prev, to: 'confirmed' });
  createInvoice(req, o);
  notify('warehouse', 'order_confirmed', `Order ${o.id} confirmed`, { entity: 'order', id: o.id });
}

function deliverOrder(req, o) {
  o.status = 'delivered'; o.deliveredAt = now(); o.updatedAt = now();
  audit(req, 'order', o.id, 'deliver', { from: 'shipped', to: 'delivered' });
  const cust = S.customers.find(c => c.id === o.customerId);
  if (cust) {
    cust.lifetime += o.total;
    if (cust.lifetime >= 200000) cust.tier = 'gold'; else if (cust.lifetime >= 50000 && cust.tier === 'standard') cust.tier = 'silver';
    audit(req, 'customer', cust.id, 'update', { fields: ['lifetime', 'tier'] });
  }
  notify('sales', 'order_delivered', `Order ${o.id} delivered`, { entity: 'order', id: o.id });
}

function addShipmentEvent(req, sh, status) {
  sh.events.push({ status, at: now() });
  audit(req, 'shipment', sh.id, 'event', { status });
}

const FROM = { confirm: ['draft', 'backordered'], ship: ['confirmed'], deliver: ['shipped'], cancel: ['draft', 'backordered', 'confirmed'] };
function transition(action, mw) {
  app.post(`/api/orders/:id/${action}`, mw, (req, res) => {
    const o = findOrder(req); if (!o) return nf(res, 'Order');
    const b = req.body || {};
    if (action === 'ship') {
      if (b.carrier !== undefined && !['ups', 'fedex', 'dhl'].includes(b.carrier)) return bad(res, 'invalid carrier');
      if (b.tracking !== undefined && (typeof b.tracking !== 'string' || !b.tracking.trim())) return bad(res, 'invalid tracking');
    }
    if (action === 'confirm' && b.allowBackorder !== undefined && typeof b.allowBackorder !== 'boolean') return bad(res, 'invalid allowBackorder');
    if (!FROM[action].includes(o.status)) return conflict(res, 'ILLEGAL_TRANSITION', { from: o.status });
    const prev = o.status;

    if (action === 'confirm') {
      money(o);
      const c = o.coupon ? S.coupons.get(o.coupon) : null;
      if (c) { const r = couponProblem(c, o.placedOn, o.subtotal - o.tierDiscount); if (r) return conflict(res, 'COUPON_INVALID', { reason: r }); }
      const planned = planAllocation(o);
      if (planned.error) {
        if (b.allowBackorder === true) {
          if (o.status !== 'backordered') { o.status = 'backordered'; o.backorderedAt = now(); o.updatedAt = now(); audit(req, 'order', o.id, 'update', { fields: ['status'], from: prev, to: 'backordered' }); }
          return res.json(o);
        }
        return res.status(409).json({ error: `insufficient stock for ${planned.error.sku}`, ...planned.error });
      }
      applyConfirm(req, o, planned.plan, { from: prev, to: 'confirmed' });
      return res.json(o);
    }
    if (action === 'ship') {
      const inv = S.invoices.find(i => i.number === o.invoiceNumber);
      if (!inv || inv.status !== 'paid') return conflict(res, 'UNPAID_INVOICE', { due: inv ? inv.amount - inv.paid : o.total });
      const skus = [];
      for (const l of o.lines) for (const u of (l.kind === 'bundle' ? l.components : [l])) skus.push(u.sku);
      withLowStock([...new Set(skus)], () => {
        for (const l of o.lines) for (const u of (l.kind === 'bundle' ? l.components : [l])) for (const al of u.allocations) { const st = stockOf(u.sku)[al.warehouse]; st.onHand -= al.qty; st.reserved -= al.qty; }
      });
      o.status = 'shipped'; o.shippedAt = now(); o.updatedAt = now();
      audit(req, 'order', o.id, 'ship', { from: prev, to: 'shipped' });
      const sh = { id: nextId('shipment'), orderId: o.id, carrier: b.carrier || 'ups', tracking: (b.tracking || `TRK-${String(o.id).padStart(6, '0')}`).trim(),
        events: [{ status: 'picked_up', at: now() }], createdAt: now() };
      S.shipments.push(sh);
      audit(req, 'shipment', sh.id, 'create', { id: sh.id });
      return res.json(o);
    }
    if (action === 'deliver') {
      const sh = S.shipments.find(x => x.orderId === o.id);
      if (sh) {
        const last = sh.events[sh.events.length - 1].status;
        if (last === 'picked_up') addShipmentEvent(req, sh, 'in_transit');
        if (sh.events[sh.events.length - 1].status !== 'delivered') addShipmentEvent(req, sh, 'delivered');
      }
      deliverOrder(req, o);
      return res.json(o);
    }
    if (action === 'cancel') {
      const inv = S.invoices.find(i => i.number === o.invoiceNumber && i.status !== 'void');
      if (inv && inv.paid > 0) return conflict(res, 'HAS_PAYMENTS');
      if (prev === 'confirmed') {
        for (const l of o.lines) for (const u of (l.kind === 'bundle' ? l.components : [l])) { for (const al of u.allocations) stockOf(u.sku)[al.warehouse].reserved -= al.qty; u.allocations = []; }
        const c = o.coupon ? S.coupons.get(o.coupon) : null; if (c) c.uses -= 1;
      }
      if (inv) { inv.status = 'void'; inv.voidedAt = now(); audit(req, 'invoice', inv.number, 'void', { reason: 'order_cancelled' }); }
      o.status = 'cancelled'; o.cancelledAt = now(); o.updatedAt = now();
      audit(req, 'order', o.id, 'cancel', { from: prev, to: 'cancelled' });
      return res.json(o);
    }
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
  const ratio = o.subtotal ? 1 - (o.tierDiscount + o.discount) / o.subtotal : 1;
  let base = 0;
  for (const l of b.lines) {
    const ol = o.lines.find(x => x.sku === l.sku);
    base += Math.round(l.qty * ol.unitPrice * ratio);
    if (l.disposition === 'restock') {
      const prior = S.returns.filter(r => r.orderId === o.id).reduce((s, r) => s + r.lines.filter(x => x.sku === l.sku && x.disposition === 'restock').reduce((a, x) => a + x.qty, 0), 0);
      const restock = (sku, allocations, units, skipUnits) => {
        let skip = skipUnits, left = units;
        for (const al of allocations.slice().reverse()) {
          let cap = al.qty; const s0 = Math.min(skip, cap); cap -= s0; skip -= s0;
          const take = Math.min(left, cap); if (take > 0) { stockOf(sku)[al.warehouse].onHand += take; left -= take; }
        }
      };
      if (ol.kind === 'bundle') { for (const c of ol.components) { const per = c.qty / ol.qty; restock(c.sku, c.allocations, l.qty * per, prior * per); } }
      else restock(l.sku, ol.allocations, l.qty, prior);
    }
  }
  const r = { id: nextId('return'), orderId: o.id, lines: b.lines.map(l => ({ sku: l.sku, qty: l.qty, disposition: l.disposition })), refund: base + Math.round(base * 0.08), createdAt: now() };
  S.returns.push(r);
  const inv = S.invoices.find(i => i.number === o.invoiceNumber);
  if (inv) { inv.creditNotes.push({ id: inv.creditNotes.length + 1, returnId: r.id, amount: r.refund }); inv.credited += r.refund; }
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
    const a = agg.get(l.sku) || { sku: l.sku, name: (S.products.get(l.sku) || S.bundles.get(l.sku) || {}).name || l.sku, qty: 0, revenue: 0 };
    a.qty += l.qty; a.revenue += l.qty * l.unitPrice; agg.set(l.sku, a);
  }
  res.json([...agg.values()].sort((a, b) => b.qty - a.qty || (a.sku < b.sku ? -1 : 1)).slice(0, limit));
});


// ================================================================== XL modules
// ------------------------------------------------------------------ 9 clock
app.get('/api/clock', ANY, (req, res) => res.json({ today: today() }));
app.put('/api/clock', ADMIN, (req, res) => {
  const d = (req.body || {}).today;
  if (!isDate(d) || d < today()) return bad(res, 'invalid date');
  S.today = d;
  let applied = 0;
  const due = S.priceChanges.filter(c => c.status === 'pending' && c.effective <= d).sort((a, b) => a.effective < b.effective ? -1 : a.effective > b.effective ? 1 : a.id - b.id);
  for (const c of due) {
    const p = S.products.get(c.sku); if (!p) { c.status = 'applied'; continue; }
    p.price = c.price; p.updatedAt = now(); c.status = 'applied';
    addHistory(p.sku, p.price, 'scheduler', c.effective);
    audit(req, 'product', p.sku, 'update', { fields: ['price'], scheduled: true, priceChangeId: c.id });
    applied++;
  }
  res.json({ today: S.today, applied });
});

// ------------------------------------------------------------------ 10 bundles
function bundleView(bn) {
  let sum = 0, avl = Infinity, disc = false;
  for (const c of bn.components) {
    const p = S.products.get(c.sku);
    if (!p) continue;
    sum += c.qty * p.price; avl = Math.min(avl, Math.floor(totalAvail(c.sku) / c.qty)); if (p.status === 'discontinued') disc = true;
  }
  return { ...bn, price: Math.round(sum * (1 - bn.discountPct / 100)), availability: avl === Infinity ? 0 : avl, status: disc ? 'discontinued' : 'active' };
}
app.get('/api/bundles', ANY, (req, res) => res.json([...S.bundles.values()].sort((a, b) => a.sku < b.sku ? -1 : 1).map(bundleView)));
app.get('/api/bundles/:sku', ANY, (req, res) => { const bn = S.bundles.get(req.params.sku); if (!bn) return nf(res, 'Bundle'); res.json(bundleView(bn)); });
app.post('/api/bundles', ADMIN, (req, res) => {
  const b = req.body || {};
  if (typeof b.sku !== 'string' || !/^[A-Z0-9-]{3,12}$/.test(b.sku)) return bad(res, 'invalid sku');
  if (!nameOk(b.name)) return bad(res, 'invalid name');
  if (!Array.isArray(b.components) || b.components.length < 1 || b.components.length > 10) return bad(res, 'components must have 1-10 entries');
  const seen = new Set();
  for (const c of b.components) {
    if (!c || typeof c.sku !== 'string' || !isInt(c.qty) || c.qty < 1 || c.qty > 100) return bad(res, 'invalid component');
    if (S.bundles.has(c.sku)) return bad(res, 'a bundle cannot contain a bundle');
    if (seen.has(c.sku)) return bad(res, 'duplicate component'); seen.add(c.sku);
  }
  if (b.discountPct !== undefined && (!isInt(b.discountPct) || b.discountPct < 0 || b.discountPct > 50)) return bad(res, 'invalid discountPct');
  for (const c of b.components) if (!S.products.has(c.sku)) return nf(res, 'Product');
  if (S.products.has(b.sku) || S.bundles.has(b.sku)) return conflict(res, 'DUPLICATE_SKU');
  const bn = { sku: b.sku, name: b.name.trim(), components: b.components.map(c => ({ sku: c.sku, qty: c.qty })), discountPct: b.discountPct || 0, createdAt: now() };
  S.bundles.set(bn.sku, bn);
  audit(req, 'bundle', bn.sku, 'create', { sku: bn.sku });
  res.status(201).json(bundleView(bn));
});
app.delete('/api/bundles/:sku', ADMIN, (req, res) => {
  const bn = S.bundles.get(req.params.sku); if (!bn) return nf(res, 'Bundle');
  if (S.orders.some(o => o.lines.some(l => l.sku === bn.sku))) return conflict(res, 'PRODUCT_IN_USE');
  S.bundles.delete(bn.sku);
  audit(req, 'bundle', bn.sku, 'delete', { sku: bn.sku });
  res.status(204).end();
});

// ------------------------------------------------------------------ 13 invoices
app.get('/api/invoices', ANY, (req, res) => {
  let list = S.invoices.slice().sort((a, b) => a.number < b.number ? -1 : 1);
  if (req.query.status !== undefined) { if (!['unpaid', 'partial', 'paid', 'void'].includes(req.query.status)) return bad(res, 'invalid status'); list = list.filter(i => i.status === req.query.status); }
  res.json(list);
});
app.get('/api/invoices/:number', ANY, (req, res) => { const i = S.invoices.find(x => x.number === req.params.number); if (!i) return nf(res, 'Invoice'); res.json(i); });
app.get('/api/orders/:id/invoice', ANY, (req, res) => {
  const o = findOrder(req); if (!o) return nf(res, 'Order');
  const i = S.invoices.find(x => x.number === o.invoiceNumber); if (!i) return nf(res, 'Invoice'); res.json(i);
});
app.post('/api/invoices/:number/payments', SALES, (req, res) => {
  const inv = S.invoices.find(x => x.number === req.params.number); if (!inv) return nf(res, 'Invoice');
  const b = req.body || {};
  if (!isInt(b.amount) || b.amount < 1) return bad(res, 'invalid amount');
  if (!['card', 'transfer', 'cash'].includes(b.method)) return bad(res, 'invalid method');
  if (inv.status === 'void') return conflict(res, 'VOID');
  const due = inv.amount - inv.paid;
  if (inv.paid + b.amount > inv.amount) return conflict(res, 'OVERPAYMENT', { due });
  inv.payments.push({ id: inv.payments.length + 1, amount: b.amount, method: b.method, at: now() });
  inv.paid += b.amount;
  inv.status = inv.paid === inv.amount ? 'paid' : 'partial';
  audit(req, 'invoice', inv.number, 'payment', { amount: b.amount, method: b.method });
  if (inv.status === 'paid') notify('warehouse', 'invoice_paid', `Invoice ${inv.number} is paid in full`, { entity: 'invoice', id: inv.number });
  res.status(201).json(inv);
});
app.get('/api/reports/receivables', ANY, (req, res) => {
  const live = S.invoices.filter(i => i.status !== 'void');
  const billed = live.reduce((s, i) => s + i.amount, 0), paid = live.reduce((s, i) => s + i.paid, 0), credited = live.reduce((s, i) => s + i.credited, 0);
  res.json({ invoices: live.length, billed, paid, credited, outstanding: billed - paid });
});

// ------------------------------------------------------------------ 14 shipments
app.get('/api/shipments', ANY, (req, res) => {
  let l = S.shipments.slice().reverse();
  if (req.query.orderId !== undefined) l = l.filter(s => s.orderId === Number(req.query.orderId));
  res.json(l);
});
app.get('/api/shipments/:id', ANY, (req, res) => { const sh = S.shipments.find(x => x.id === Number(req.params.id)); if (!sh) return nf(res, 'Shipment'); res.json(sh); });
app.post('/api/shipments/:id/events', WAREHOUSE, (req, res) => {
  const sh = S.shipments.find(x => x.id === Number(req.params.id)); if (!sh) return nf(res, 'Shipment');
  const st = (req.body || {}).status;
  if (!['in_transit', 'delivered'].includes(st)) return bad(res, 'invalid status');
  const last = sh.events[sh.events.length - 1].status;
  const next = { picked_up: 'in_transit', in_transit: 'delivered', delivered: null }[last];
  if (st !== next) return conflict(res, 'ILLEGAL_TRANSITION', { from: last });
  addShipmentEvent(req, sh, st);
  if (st === 'delivered') { const o = S.orders.find(x => x.id === sh.orderId); if (o && o.status === 'shipped') deliverOrder(req, o); }
  res.json(sh);
});

// ------------------------------------------------------------------ 15 price history / scheduled changes
app.get('/api/products/:sku/price-history', ANY, (req, res) => { if (!S.products.has(req.params.sku)) return nf(res, 'Product'); res.json(S.priceHistory.get(req.params.sku) || []); });
app.get('/api/products/:sku/price-changes', ANY, (req, res) => {
  if (!S.products.has(req.params.sku)) return nf(res, 'Product');
  res.json(S.priceChanges.filter(c => c.sku === req.params.sku && c.status === 'pending').sort((a, b) => a.effective < b.effective ? -1 : a.effective > b.effective ? 1 : a.id - b.id));
});
app.post('/api/products/:sku/price-changes', ADMIN, (req, res) => {
  const p = S.products.get(req.params.sku); if (!p) return nf(res, 'Product');
  const b = req.body || {};
  if (!isInt(b.price) || b.price < 0) return bad(res, 'invalid price');
  if (!isDate(b.effective) || b.effective <= today()) return bad(res, 'effective must be after today');
  if (S.priceChanges.some(c => c.sku === p.sku && c.status === 'pending' && c.effective === b.effective)) return conflict(res, 'DUPLICATE_SCHEDULE');
  const c = { id: nextId('priceChange'), sku: p.sku, price: b.price, effective: b.effective, status: 'pending' };
  S.priceChanges.push(c);
  audit(req, 'product', p.sku, 'update', { fields: ['priceChanges'], priceChangeId: c.id });
  res.status(201).json(c);
});
app.delete('/api/products/:sku/price-changes/:id', ADMIN, (req, res) => {
  if (!S.products.has(req.params.sku)) return nf(res, 'Product');
  const c = S.priceChanges.find(x => x.id === Number(req.params.id) && x.sku === req.params.sku && x.status === 'pending');
  if (!c) return nf(res, 'Price change');
  S.priceChanges = S.priceChanges.filter(x => x !== c);
  audit(req, 'product', req.params.sku, 'update', { fields: ['priceChanges'], priceChangeId: c.id, removed: true });
  res.status(204).end();
});

// ------------------------------------------------------------------ 16 notifications
app.get('/api/notifications', ANY, (req, res) => {
  let l = S.notifications.filter(n => n.role === req.user.role).slice().reverse();
  if (req.query.unread === 'true') l = l.filter(n => !n.read);
  res.json(l);
});
app.post('/api/notifications/:id/read', ANY, (req, res) => {
  const n = S.notifications.find(x => x.id === Number(req.params.id)); if (!n) return nf(res, 'Notification');
  if (n.role !== req.user.role) return res.status(403).json({ error: 'forbidden' });
  n.read = true; res.json(n);
});

module.exports = app;
if (require.main === module) app.listen(3000, () => console.log('shop_ops_xl on http://localhost:3000'));

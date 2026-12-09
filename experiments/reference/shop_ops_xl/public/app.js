const $ = (s) => document.querySelector(s);
const money = (c) => '$' + (c / 100).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
const VIEWS = ['products', 'inventory', 'orders', 'purchases', 'reports', 'bundles', 'invoices', 'notifications'];
let users = [], current = 'products', selectedOrder = null, customers = [], suppliers = [];
const me = () => users.find(u => u.id === $('#user').value);
const api = async (method, url, body) => {
  const r = await fetch(url, { method, headers: { 'Content-Type': 'application/json', 'X-User': $('#user').value }, body: body ? JSON.stringify(body) : undefined });
  return { ok: r.ok, status: r.status, data: r.status === 204 ? null : await r.json() };
};
const msg = (t) => { $('#message').textContent = t || ''; };

async function init() {
  users = (await (await fetch('/api/users')).json());
  $('#user').innerHTML = users.map(u => `<option value="${u.id}">${u.name}</option>`).join('');
  $('#user').value = 'ava';
  $('#user').addEventListener('change', render);
  for (const v of VIEWS) $(`#tab-${v}`).addEventListener('click', () => { current = v; selectedOrder = null; msg(''); render(); });
  $('#clock-set').addEventListener('click', async () => { const r = await api('PUT', '/api/clock', { today: $('#clock-date').value }); msg(r.ok ? '' : r.data.error); render(); });
  render();
}

async function header() {
  const clock = (await api('GET', '/api/clock')).data;
  if (clock) { $('#today').textContent = clock.today; }
  const admin = me().role === 'admin';
  $('#clock-date').hidden = !admin; $('#clock-set').hidden = !admin;
  const unread = (await api('GET', '/api/notifications?unread=true')).data || [];
  $('#notif-count').textContent = String(unread.length);
}

async function render() {
  for (const v of VIEWS) { $(`#view-${v}`).hidden = v !== current; $(`#tab-${v}`).classList.toggle('active', v === current); }
  customers = (await api('GET', '/api/customers')).data || [];
  suppliers = (await api('GET', '/api/suppliers')).data || [];
  await header();
  await ({ products, inventory, orders, purchases, reports, bundles, invoices, notifications })[current]();
}

async function products() {
  const list = (await api('GET', '/api/products')).data || [];
  $('#products tbody').innerHTML = list.map(p => `<tr class="product-row" data-sku="${p.sku}"><td class="sku">${p.sku}</td><td class="name">${p.name}</td><td class="price">${money(p.price)}</td><td class="status">${p.status}</td></tr>`).join('');
}
$('#product-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const price = Math.round(parseFloat($('#p-price').value) * 100);
  const r = await api('POST', '/api/products', { sku: $('#p-sku').value, name: $('#p-name').value, price, reorderPoint: parseInt($('#p-reorder').value || '0', 10) });
  msg(r.ok ? '' : r.data.error);
  if (r.ok) { $('#p-sku').value = ''; $('#p-name').value = ''; $('#p-price').value = ''; }
  products();
});

async function inventory() {
  const rows = (await api('GET', '/api/inventory')).data || [];
  $('#inventory tbody').innerHTML = rows.map(r => `<tr class="stock-row" data-sku="${r.sku}"><td class="sku">${r.sku}</td><td class="a">${r.A.onHand}/${r.A.reserved}</td><td class="b">${r.B.onHand}/${r.B.reserved}</td><td class="available">${r.available}</td><td class="low${r.low ? ' is-low' : ''}">${r.low ? 'LOW' : ''}</td></tr>`).join('');
}
$('#transfer-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const r = await api('POST', '/api/transfers', { sku: $('#t-sku').value, from: $('#t-from').value, to: $('#t-to').value, qty: parseInt($('#t-qty').value, 10) });
  msg(r.ok ? '' : r.data.error);
  inventory();
});

const LEGAL = { draft: ['confirm', 'cancel'], backordered: ['confirm', 'cancel'], confirmed: ['ship', 'cancel'], shipped: ['deliver'], delivered: [], cancelled: [] };
const ROLE_ACTS = { admin: ['confirm', 'cancel', 'ship', 'deliver'], sales: ['confirm', 'cancel'], warehouse: ['ship', 'deliver'] };
async function orders() {
  const list = (await api('GET', '/api/orders')).data || [];
  const cname = (id) => (customers.find(c => c.id === id) || { name: id }).name;
  $('#orders tbody').innerHTML = list.map(o => `<tr class="order-row" data-id="${o.id}"><td class="id">${o.id}</td><td class="customer">${cname(o.customerId)}</td><td class="status"><span class="badge badge-${o.status}">${o.status}</span></td><td class="total">${money(o.total)}</td></tr>`).join('');
  const o = list.find(x => x.id === selectedOrder);
  $('#order-detail').hidden = !o;
  if (!o) return;
  $('#od-id').textContent = o.id;
  $('#od-status').innerHTML = `<span class="badge badge-${o.status}">${o.status}</span>`;
  $('#od-lines').innerHTML = o.lines.map(l => `<li>${l.sku} × ${l.qty} @ ${money(l.unitPrice)}</li>`).join('');
  $('#od-money').textContent = `subtotal ${money(o.subtotal)} − ${money(o.tierDiscount)} − ${money(o.discount)} + tax ${money(o.tax)} + shipping ${money(o.shipping)} = ${money(o.total)}`;
  if (o.invoiceNumber) {
    const inv = (await api('GET', `/api/invoices/${o.invoiceNumber}`)).data;
    $('#od-invoice').textContent = inv ? `${inv.number} · ${inv.status} · paid ${money(inv.paid)} of ${money(inv.amount)}` : 'no invoice';
  } else $('#od-invoice').textContent = 'no invoice';
  const acts = LEGAL[o.status].filter(a => ROLE_ACTS[me().role].includes(a));
  $('#od-actions').innerHTML = acts.map(a => `<button data-action="${a}">${a}</button>`).join('');
}
$('#orders').addEventListener('click', (e) => { const row = e.target.closest('.order-row'); if (!row) return; selectedOrder = Number(row.dataset.id); msg(''); orders(); });
$('#od-actions').addEventListener('click', async (e) => {
  const b = e.target.closest('button[data-action]'); if (!b) return;
  const r = await api('POST', `/api/orders/${selectedOrder}/${b.dataset.action}`);
  msg(r.ok ? '' : r.data.error);
  await header();
  orders();
});

async function purchases() {
  const list = (await api('GET', '/api/purchase-orders')).data || [];
  const sname = (id) => (suppliers.find(s => s.id === id) || { name: id }).name;
  const canReceive = ['admin', 'warehouse'].includes(me().role);
  $('#purchase-orders tbody').innerHTML = list.map(po => `<tr class="po-row" data-id="${po.id}"><td class="id">${po.id}</td><td class="supplier">${sname(po.supplierId)}</td><td class="status">${po.status}</td><td class="lines">${po.lines.length}</td><td>${po.status === 'open' && canReceive ? `<button class="receive" data-id="${po.id}">Receive</button>` : ''}</td></tr>`).join('');
}
$('#purchase-orders').addEventListener('click', async (e) => {
  const b = e.target.closest('button.receive'); if (!b) return;
  const r = await api('POST', `/api/purchase-orders/${b.dataset.id}/receive`);
  msg(r.ok ? '' : r.data.error);
  purchases();
});

async function reports() {
  const inv = (await api('GET', '/api/reports/inventory')).data;
  const sales = (await api('GET', '/api/reports/sales')).data;
  const top = (await api('GET', '/api/reports/top-products')).data;
  if (!inv || !sales || !top) return;
  $('#valuation-total').textContent = money(inv.totalValue);
  $('#low-stock').innerHTML = inv.lowStock.map(s => `<li>${s}</li>`).join('');
  $('#sales-table tbody').innerHTML = sales.days.map(d => `<tr class="sales-row" data-date="${d.date}"><td class="date">${d.date}</td><td class="orders">${d.orders}</td><td class="revenue">${money(d.revenue)}</td></tr>`).join('');
  $('#top-products').innerHTML = top.map(t => `<li>${t.sku} — ${t.qty}</li>`).join('');
}

async function bundles() {
  const list = (await api('GET', '/api/bundles')).data || [];
  $('#bundles tbody').innerHTML = list.map(b => `<tr class="bundle-row" data-sku="${b.sku}"><td class="sku">${b.sku}</td><td class="name">${b.name}</td><td class="price">${money(b.price)}</td><td class="availability">${b.availability}</td><td class="status">${b.status}</td></tr>`).join('');
}

async function invoices() {
  const list = (await api('GET', '/api/invoices')).data || [];
  $('#invoices tbody').innerHTML = list.map(i => `<tr class="invoice-row" data-number="${i.number}"><td class="number">${i.number}</td><td class="order">${i.orderId}</td><td class="amount">${money(i.amount)}</td><td class="paid">${money(i.paid)}</td><td class="credited">${money(i.credited)}</td><td class="status">${i.status}</td></tr>`).join('');
}
$('#pay-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const amount = Math.round(parseFloat($('#pay-amount').value) * 100);
  const r = await api('POST', `/api/invoices/${$('#pay-number').value.trim()}/payments`, { amount, method: $('#pay-method').value });
  msg(r.ok ? '' : r.data.error);
  await header();
  invoices();
});

async function notifications() {
  const list = (await api('GET', '/api/notifications')).data || [];
  $('#notifications').innerHTML = list.map(n => `<li class="notification${n.read ? '' : ' unread'}" data-id="${n.id}"><span class="type">${n.type}</span> <span class="message">${n.message}</span> ${n.read ? '' : '<button class="mark-read" type="button">Mark read</button>'}</li>`).join('');
}
$('#notifications').addEventListener('click', async (e) => {
  const b = e.target.closest('button.mark-read'); if (!b) return;
  const li = b.closest('li.notification');
  await api('POST', `/api/notifications/${li.dataset.id}/read`);
  await header();
  notifications();
});

init();

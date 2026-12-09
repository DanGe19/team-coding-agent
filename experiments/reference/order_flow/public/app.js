const $ = (s) => document.querySelector(s);
const STATES = ['draft', 'submitted', 'approved', 'paid', 'shipped', 'delivered', 'cancelled', 'rejected', 'refunded'];
const RULES = {
  submit: { from: ['draft'], who: 'owner' }, approve: { from: ['submitted'], who: 'manager' },
  reject: { from: ['submitted'], who: 'manager' }, reopen: { from: ['rejected'], who: 'owner' },
  pay: { from: ['approved'], who: 'owner' }, ship: { from: ['paid'], who: 'warehouse' },
  deliver: { from: ['shipped'], who: 'warehouse' }, cancel: { from: ['draft', 'submitted', 'approved'], who: 'owner-or-manager' },
  refund: { from: ['paid', 'shipped', 'delivered'], who: 'manager' },
};
let users = [], orders = [], selected = null;

const money = (c) => '$' + (c / 100).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
const nameOf = (id) => (users.find(u => u.id === id) || { name: id }).name;
const api = async (method, url, body, headers = {}) => {
  const r = await fetch(url, { method, headers: { 'Content-Type': 'application/json', ...headers }, body: body ? JSON.stringify(body) : undefined });
  const data = r.status === 204 ? null : await r.json();
  return { ok: r.ok, status: r.status, data };
};
const badge = (s) => `<span class="badge badge-${s}">${s}</span>`;

function canDo(action, order, actor) {
  const r = RULES[action];
  if (!r.from.includes(order.state)) return false;
  if (r.who === 'owner') return actor.id === order.owner;
  if (r.who === 'manager') return actor.role === 'manager';
  if (r.who === 'warehouse') return actor.role === 'warehouse';
  return actor.id === order.owner || actor.role === 'manager';
}

async function loadUsers() {
  users = (await api('GET', '/api/users')).data;
  $('#actor').innerHTML = users.map(u => `<option value="${u.id}">${u.name}</option>`).join('');
  $('#actor').value = 'ana';
  $('#new-owner').innerHTML = users.filter(u => u.role === 'customer').map(u => `<option value="${u.id}">${u.name}</option>`).join('');
}

async function refresh() {
  const stats = (await api('GET', '/api/stats')).data;
  $('#counts').innerHTML = STATES.map(s => `<span data-state="${s}">${stats.counts[s]}</span>`).join('');
  $('#revenue').textContent = money(stats.revenue);
  orders = (await api('GET', '/api/orders')).data;
  $('#orders tbody').innerHTML = orders.map(o => `<tr class="order-row${o.id === selected ? ' selected' : ''}" data-id="${o.id}">
    <td class="id">${o.id}</td><td class="owner">${nameOf(o.owner)}</td><td class="state">${badge(o.state)}</td><td class="total">${money(o.total)}</td></tr>`).join('');
  renderDetail();
}

function renderDetail() {
  const o = orders.find(x => x.id === selected);
  if (!o) { $('#detail').hidden = true; selected = null; return; }
  $('#detail').hidden = false;
  $('#detail-id').textContent = o.id;
  $('#detail-state').innerHTML = badge(o.state);
  $('#detail-total').textContent = money(o.total);
  $('#detail-items').innerHTML = o.items.map(it => `<li>${it.sku} × ${it.qty} @ ${money(it.unitPrice)}</li>`).join('');
  const actor = users.find(u => u.id === $('#actor').value);
  $('#actions').innerHTML = Object.keys(RULES).filter(a => canDo(a, o, actor)).map(a => `<button data-action="${a}">${a}</button>`).join('');
  $('#history').innerHTML = o.history.slice().reverse().map(h => `<li>#${h.seq} ${h.action}: ${h.from} → ${h.to} by ${nameOf(h.actor)}</li>`).join('');
}

$('#orders').addEventListener('click', (e) => {
  const row = e.target.closest('.order-row');
  if (!row) return;
  selected = Number(row.dataset.id);
  $('#message').textContent = '';
  refresh();
});
$('#actor').addEventListener('change', refresh);
$('#new-order').addEventListener('submit', async (e) => {
  e.preventDefault();
  const r = await api('POST', '/api/orders', { owner: $('#new-owner').value, shippingAddress: $('#new-address').value });
  if (!r.ok) { $('#message').textContent = r.data.error; return; }
  selected = r.data.id;
  $('#new-address').value = '';
  refresh();
});
$('#actions').addEventListener('click', async (e) => {
  const btn = e.target.closest('button[data-action]');
  if (!btn) return;
  const action = btn.dataset.action;
  const body = { action, actor: $('#actor').value };
  if (action === 'reject' || action === 'refund') body.note = window.prompt('Note:') || '';
  const r = await api('POST', `/api/orders/${selected}/transitions`, body);
  $('#message').textContent = r.ok ? '' : r.data.error;
  refresh();
});

(async () => { await loadUsers(); await refresh(); })();

const $ = s => document.querySelector(s);
const pad = n => String(n).padStart(2, '0');
const toMin = t => Number(t.slice(0, 2)) * 60 + Number(t.slice(3));
const toHHMM = m => `${pad(Math.floor(m / 60))}:${pad(m % 60)}`;
const todayISO = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
const api = (m, u, b) => fetch(u, { method: m, headers: { 'Content-Type': 'application/json' }, body: b ? JSON.stringify(b) : undefined })
  .then(async r => ({ ok: r.ok, status: r.status, body: r.status === 204 ? null : await r.json() }));

let rooms = [];
const SLOT_PX = 12, TIMES = [];
for (let m = 8 * 60; m < 20 * 60; m += 15) TIMES.push(toHHMM(m));

function shownDate() { return $('#date').value; }

async function render() {
  const date = shownDate();
  const [bookings, ...blackouts] = await Promise.all([
    api('GET', `/api/bookings?date=${date}&status=confirmed`).then(r => r.body),
    ...rooms.map(r => api('GET', `/api/rooms/${r.id}/blackouts?date=${date}`).then(x => x.body)),
  ]);
  const grid = $('#grid'); grid.innerHTML = '';
  const tcol = document.createElement('div'); tcol.className = 'time-col';
  tcol.innerHTML = '<div class="room-head"></div>' + TIMES.filter(t => t.endsWith(':00')).map(t => `<div class="time-label">${t}</div>`).join('');
  grid.appendChild(tcol);
  rooms.forEach((r, ri) => {
    const col = document.createElement('div'); col.className = 'room-col'; col.dataset.room = r.id;
    col.innerHTML = `<div class="room-head"><div class="room-name">${r.name}</div><div class="room-cap">cap ${r.capacity}</div></div><div class="slots"></div>`;
    const slots = col.querySelector('.slots');
    TIMES.forEach(t => {
      const s = document.createElement('div'); s.className = 'slot'; s.dataset.time = t;
      s.onclick = () => { $('#f-room').value = r.id; $('#f-date').value = date; $('#f-start').value = t;
        $('#f-end').value = toHHMM(Math.min(toMin(t) + 60, 20 * 60)); loadAvailability(); };
      slots.appendChild(s);
    });
    const place = (el, start, end) => { el.style.top = (toMin(start) - 8 * 60) / 15 * SLOT_PX + 'px'; el.style.height = (toMin(end) - toMin(start)) / 15 * SLOT_PX - 2 + 'px'; };
    bookings.filter(b => b.roomId === r.id).forEach(b => {
      const el = document.createElement('div'); el.className = 'booking'; el.dataset.id = b.id;
      el.innerHTML = '<div class="booking-title"></div><div class="booking-user"></div>';
      el.querySelector('.booking-title').textContent = b.title; el.querySelector('.booking-user').textContent = b.user;
      el.title = `${b.start}–${b.end}`; place(el, b.start, b.end); slots.appendChild(el);
    });
    (blackouts[ri] || []).forEach(bl => {
      const el = document.createElement('div'); el.className = 'blackout'; el.dataset.id = bl.id; el.textContent = bl.reason;
      place(el, bl.start, bl.end); slots.appendChild(el);
    });
    grid.appendChild(col);
  });
  loadMyBookings(); loadAvailability();
}

async function loadAvailability() {
  const r = await api('GET', `/api/rooms/${$('#f-room').value}/availability?date=${shownDate()}`);
  $('#availability').innerHTML = r.ok ? r.body.free.map(f => `<span class="free-slot">${f.start}–${f.end}</span>`).join('') || '<em>none</em>' : '';
}

async function loadMyBookings() {
  const user = $('#filter-user').value.trim(); const box = $('#my-bookings'); box.innerHTML = '';
  if (!user) return;
  const list = (await api('GET', `/api/bookings?date=${shownDate()}&user=${encodeURIComponent(user)}`)).body;
  list.forEach(b => {
    const row = document.createElement('div'); row.className = 'booking-row' + (b.status === 'cancelled' ? ' cancelled' : ''); row.dataset.id = b.id;
    row.innerHTML = `<span class="row-room">${b.roomId}</span><span class="row-time">${b.start}–${b.end}</span><span class="row-title"></span><span class="row-status">${b.status}</span>`;
    row.querySelector('.row-title').textContent = b.title;
    if (b.status === 'confirmed') { const btn = document.createElement('button'); btn.className = 'btn-cancel'; btn.textContent = 'Cancel';
      btn.onclick = async () => { await api('DELETE', `/api/bookings/${b.id}`); render(); }; row.appendChild(btn); }
    box.appendChild(row);
  });
}

$('#booking-form').onsubmit = async e => {
  e.preventDefault(); $('#form-message').textContent = ''; $('#form-error').textContent = '';
  const body = { roomId: $('#f-room').value, user: $('#f-user').value, title: $('#f-title').value, date: $('#f-date').value,
    start: $('#f-start').value, end: $('#f-end').value, attendees: Number($('#f-attendees').value) };
  const weeks = Number($('#f-repeat').value); if (weeks > 0) body.repeat = { weeks };
  const r = await api('POST', '/api/bookings', body);
  if (!r.ok) {
    let msg = r.body.error;
    const c = r.body.conflicts;
    if (Array.isArray(c) && c.length) msg += '\nConflicts: ' + c.map(x => typeof x === 'object' ? `${x.date} (${x.conflicts.join(', ')})` : x).join(', ');
    $('#form-error').textContent = msg; return;
  }
  $('#form-message').textContent = r.body.seriesId !== undefined && r.body.bookings ? `Booked series #${r.body.seriesId} (${r.body.bookings.length})` : `Booked #${r.body.id}`;
  if ($('#f-date').value !== shownDate()) { $('#date').value = $('#f-date').value; }
  render();
};
$('#date').onchange = render;
$('#btn-prev-day').onclick = () => shift(-1); $('#btn-next-day').onclick = () => shift(1);
function shift(n) { const d = new Date(shownDate() + 'T00:00:00'); d.setDate(d.getDate() + n); $('#date').value = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; render(); }
$('#filter-user').oninput = loadMyBookings; $('#f-room').onchange = loadAvailability;

(async () => {
  rooms = (await api('GET', '/api/rooms')).body;
  $('#f-room').innerHTML = rooms.map(r => `<option value="${r.id}">${r.name} (${r.capacity})</option>`).join('');
  const opts = [...TIMES, '20:00'].map(t => `<option>${t}</option>`).join('');
  $('#f-start').innerHTML = opts; $('#f-end').innerHTML = opts; $('#f-start').value = '09:00'; $('#f-end').value = '10:00';
  $('#date').value = todayISO(); $('#f-date').value = todayISO();
  render();
})();

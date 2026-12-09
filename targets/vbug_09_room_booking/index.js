// Reference implementation of the Meeting Room Booking spec. Never shown to the agent.
const express = require('express');
const path = require('path');

const ROOMS = [
  { id: 'alpha', name: 'Alpha', capacity: 4 },
  { id: 'beta', name: 'Beta', capacity: 8 },
  { id: 'gamma', name: 'Gamma', capacity: 12 },
  { id: 'delta', name: 'Delta', capacity: 20 },
];
const OPEN = 8 * 60, CLOSE = 20 * 60, MAX_MIN = 4 * 60;

const db = { bookings: [], blackouts: [], nextBooking: 1, nextBlackout: 1, nextSeries: 1 };

// ---------------------------------------------------------------- helpers
const TIME_RE = /^([01]\d|2[0-3]):([0-5]\d)$/;
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const toMin = t => { const m = TIME_RE.exec(t); return m ? Number(m[1]) * 60 + Number(m[2]) : NaN; };
const toHHMM = m => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
const validDate = d => typeof d === 'string' && DATE_RE.test(d) && !isNaN(Date.parse(d + 'T00:00:00Z'));
const overlaps = (aS, aE, bS, bE) => aS < bE && bS < aE;
const room = id => ROOMS.find(r => r.id === id);
const addDays = (date, n) => {
  const d = new Date(date + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};
const confirmed = () => db.bookings.filter(b => b.status === 'confirmed');

// Returns {status, body} or null. `self` = booking id to exclude; `extra` = other
// not-yet-created instances of the same series (for R5).
function validateWindow(date, start, end, maxDuration = MAX_MIN) {
  if (!validDate(date)) return 'date must be YYYY-MM-DD';
  const s = toMin(start), e = toMin(end);
  if (isNaN(s) || isNaN(e)) return 'start and end must be HH:MM';
  if (s % 15 || e % 15) return 'times must be on a 15-minute grid';
  if (s < OPEN || e > CLOSE || s >= e) return 'times must satisfy 08:00 <= start < end <= 20:00';
  if (e - s < 15) return 'minimum duration is 15 minutes';
  if (maxDuration && e - s > maxDuration) return 'maximum duration is 4 hours';
  return null;
}

function checkBooking(b, self = null, extra = []) {
  // 400s
  const r = room(b.roomId);
  if (!r) return { status: 404, body: { error: 'Room not found' } };
  if (typeof b.user !== 'string' || !b.user.trim() || b.user.trim().length > 40) return { status: 400, body: { error: 'user must be 1-40 characters' } };
  if (typeof b.title !== 'string' || !b.title.trim() || b.title.trim().length > 80) return { status: 400, body: { error: 'title must be 1-80 characters' } };
  const w = validateWindow(b.date, b.start, b.end); if (w) return { status: 400, body: { error: w } };
  if (!Number.isInteger(b.attendees) || b.attendees < 1) return { status: 400, body: { error: 'attendees must be a positive integer' } };
  if (b.attendees > r.capacity) return { status: 400, body: { error: `room ${r.id} holds at most ${r.capacity} attendees` } };
  const s = toMin(b.start), e = toMin(b.end), user = b.user.trim();
  // R6 blackouts
  const bl = db.blackouts.filter(x => x.roomId === b.roomId && x.date === b.date && overlaps(s, e, toMin(x.start), toMin(x.end)));
  if (bl.length) return { status: 409, body: { error: 'room is blacked out during that time', conflicts: bl.map(x => `blackout:${x.id}`) } };
  const others = confirmed().filter(x => x.id !== self && x.date === b.date);
  // R2 room conflict
  const rc = others.filter(x => x.roomId === b.roomId && overlaps(s, e, toMin(x.start), toMin(x.end)));
  if (rc.length) return { status: 409, body: { error: 'room already booked during that time', conflicts: rc.map(x => x.id) } };
  // R4 user overlap (any room)
  const uc = others.filter(x => x.user === user && overlaps(s, e, toMin(x.start), toMin(x.end)));
  if (uc.length) return { status: 409, body: { error: 'user already has a booking during that time', conflicts: uc.map(x => x.id) } };
  // R5 quota
  const count = others.filter(x => x.user === user).length + extra.filter(x => x.date === b.date && x.user === user).length;
  if (count >= 3) return { status: 409, body: { error: 'user already holds 3 bookings on that date', conflicts: [] } };
  return null;
}

const makeBooking = (b, seriesId = null) => ({
  id: db.nextBooking++, roomId: b.roomId, user: b.user.trim(), title: b.title.trim(), date: b.date,
  start: b.start, end: b.end, attendees: b.attendees, status: 'confirmed', seriesId, createdAt: new Date().toISOString(),
});

// ----------------------------------------------------------------- routes
const app = express();
app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));
const bad = (res, m) => res.status(400).json({ error: m });

app.get('/api/rooms', (req, res) => res.json(ROOMS));

app.get('/api/rooms/:id/availability', (req, res) => {
  const r = room(req.params.id); if (!r) return res.status(404).json({ error: 'Room not found' });
  const { date } = req.query; if (!validDate(date)) return bad(res, 'date query parameter must be YYYY-MM-DD');
  const busy = [
    ...confirmed().filter(b => b.roomId === r.id && b.date === date).map(b => [toMin(b.start), toMin(b.end)]),
    ...db.blackouts.filter(b => b.roomId === r.id && b.date === date).map(b => [toMin(b.start), toMin(b.end)]),
  ].sort((a, b) => a[0] - b[0]);
  const free = []; let cur = OPEN;
  for (const [s, e] of busy) { if (s > cur) free.push({ start: toHHMM(cur), end: toHHMM(s) }); cur = Math.max(cur, e); }
  if (cur < CLOSE) free.push({ start: toHHMM(cur), end: toHHMM(CLOSE) });
  res.json({ roomId: r.id, date, free });
});

app.get('/api/bookings', (req, res) => {
  let list = db.bookings;
  const { date, room: rm, user, status } = req.query;
  if (date) list = list.filter(b => b.date === date);
  if (rm) list = list.filter(b => b.roomId === rm);
  if (user) list = list.filter(b => b.user === user);
  if (status) list = list.filter(b => b.status === status);
  res.json([...list].sort((a, b) => a.date.localeCompare(b.date) || toMin(a.start) - toMin(b.start) || a.id - b.id));
});
app.get('/api/bookings/:id', (req, res) => {
  const b = db.bookings.find(x => x.id === Number(req.params.id));
  b ? res.json(b) : res.status(404).json({ error: 'Booking not found' });
});

app.post('/api/bookings', (req, res) => {
  const body = req.body || {};
  const { repeat } = body;
  if (repeat === undefined) {
    const err = checkBooking(body); if (err) return res.status(err.status).json(err.body);
    const b = makeBooking(body); db.bookings.push(b); return res.status(201).json(b);
  }
  if (typeof repeat !== 'object' || repeat === null || !Number.isInteger(repeat.weeks) || repeat.weeks < 2 || repeat.weeks > 12)
    return bad(res, 'repeat.weeks must be an integer 2-12');
  if (!validDate(body.date)) return bad(res, 'date must be YYYY-MM-DD');
  const instances = [];
  for (let i = 0; i < repeat.weeks; i++) instances.push({ ...body, date: addDays(body.date, 7 * i) });
  const failures = []; let firstStatus = null;
  for (const inst of instances) {
    const err = checkBooking(inst, null, instances.filter(x => x !== inst).map(x => ({ ...x, user: String(x.user || '').trim() })));
    if (err) {
      if (err.status === 400 || err.status === 404) return res.status(err.status).json(err.body);
      failures.push({ date: inst.date, conflicts: err.body.conflicts }); firstStatus = firstStatus || err.status;
    }
  }
  // R5 across instances on the same date cannot happen (different dates), but the same user may already hold 3 on one of them.
  if (failures.length) return res.status(409).json({ error: 'one or more instances conflict', conflicts: failures });
  const seriesId = db.nextSeries++;
  const created = instances.map(inst => { const b = makeBooking(inst, seriesId); db.bookings.push(b); return b; });
  res.status(201).json({ seriesId, bookings: created });
});

app.patch('/api/bookings/:id', (req, res) => {
  const b = db.bookings.find(x => x.id === Number(req.params.id));
  if (!b) return res.status(404).json({ error: 'Booking not found' });
  const body = req.body || {};
  if ('user' in body || 'status' in body) return bad(res, 'user and status cannot be changed');
  if (b.status === 'cancelled') return res.status(409).json({ error: 'cancelled bookings cannot be updated', conflicts: [] });
  const allowed = ['roomId', 'title', 'date', 'start', 'end', 'attendees'];
  const next = { ...b };
  for (const k of allowed) if (body[k] !== undefined) next[k] = body[k];
  const err = checkBooking(next, b.id); if (err) return res.status(err.status).json(err.body);
  Object.assign(b, { roomId: next.roomId, title: next.title.trim(), date: next.date, start: next.start, end: next.end, attendees: next.attendees });
  res.json(b);
});

app.delete('/api/bookings/:id', (req, res) => {
  const b = db.bookings.find(x => x.id === Number(req.params.id));
  if (!b) return res.status(404).json({ error: 'Booking not found' });
  if (b.status === 'cancelled') return res.status(409).json({ error: 'booking is already cancelled', conflicts: [] });
  b.status = 'cancelled';
  res.json(b);
});

app.delete('/api/series/:id', (req, res) => {
  const sid = Number(req.params.id);
  const members = db.bookings.filter(b => b.seriesId === sid);
  if (!members.length) return res.status(404).json({ error: 'Series not found' });
  let n = 0; members.forEach(b => { if (b.status === 'confirmed') { b.status = 'cancelled'; n++; } });
  res.json({ seriesId: sid, cancelled: n });
});

app.get('/api/rooms/:id/blackouts', (req, res) => {
  const r = room(req.params.id); if (!r) return res.status(404).json({ error: 'Room not found' });
  let list = db.blackouts.filter(b => b.roomId === r.id);
  if (req.query.date) list = list.filter(b => b.date === req.query.date);
  res.json([...list].sort((a, b) => a.date.localeCompare(b.date) || toMin(a.start) - toMin(b.start)));
});
app.post('/api/rooms/:id/blackouts', (req, res) => {
  const r = room(req.params.id); if (!r) return res.status(404).json({ error: 'Room not found' });
  const { date, start, end, reason } = req.body || {};
  const w = validateWindow(date, start, end, 0); if (w) return bad(res, w);
  if (typeof reason !== 'string' || !reason.trim() || reason.trim().length > 80) return bad(res, 'reason must be 1-80 characters');
  const s = toMin(start), e = toMin(end);
  const hit = confirmed().filter(b => b.roomId === r.id && b.date === date && overlaps(s, e, toMin(b.start), toMin(b.end)));
  if (hit.length) return res.status(409).json({ error: 'blackout overlaps existing bookings', conflicts: hit.map(b => b.id) });
  const bl = { id: db.nextBlackout++, roomId: r.id, date, start, end, reason: reason.trim() };
  db.blackouts.push(bl);
  res.status(201).json(bl);
});
app.delete('/api/blackouts/:id', (req, res) => {
  const i = db.blackouts.findIndex(b => b.id === Number(req.params.id));
  if (i < 0) return res.status(404).json({ error: 'Blackout not found' });
  db.blackouts.splice(i, 1); res.status(204).end();
});

app.post('/api/reset', (req, res) => {
  db.bookings = []; db.blackouts = []; db.nextBooking = 1; db.nextBlackout = 1; db.nextSeries = 1;
  res.status(204).end();
});

if (require.main === module) app.listen(3000, () => console.log('rooms on :3000'));
module.exports = app;

const request = require('supertest');
const app = require('../../index');

const D = '2026-12-07', D7 = '2026-12-14', D14 = '2026-12-21';
const book = (o) => request(app).post('/api/bookings').send({ roomId: 'alpha', user: 'ann', title: 'meeting', date: D, start: '10:00', end: '11:00', attendees: 2, ...o });
const blackout = (room, o) => request(app).post(`/api/rooms/${room}/blackouts`).send({ date: D, start: '12:00', end: '13:00', reason: 'cleaning', ...o });
const avail = (room, date = D) => request(app).get(`/api/rooms/${room}/availability?date=${date}`).then(r => r.body.free);

beforeEach(async () => { await request(app).post('/api/reset'); });

describe('R1 time grid', () => {
  test.each([
    ['08:00', '08:15', 201], ['07:45', '08:30', 400], ['19:00', '20:15', 400], ['10:00', '10:00', 400], ['11:00', '10:00', 400],
    ['10:05', '11:00', 400], ['10:00', '11:20', 400], ['09:00', '13:00', 201], ['09:00', '13:15', 400], ['19:45', '20:00', 201],
    ['24:00', '08:15', 400], ['8:00', '09:00', 400],
  ])('%s-%s -> %i', async (s, e, code) => { expect((await book({ start: s, end: e })).status).toBe(code); });

  test('field validation', async () => {
    expect((await book({ user: '  ' })).status).toBe(400);
    expect((await book({ title: 'x'.repeat(81) })).status).toBe(400);
    expect((await book({ attendees: 0 })).status).toBe(400);
    expect((await book({ attendees: 1.5 })).status).toBe(400);
    expect((await book({ date: '2026-13-01' })).status).toBe(400);
    expect((await book({ date: '12/07/2026' })).status).toBe(400);
    expect((await book({ roomId: 'omega' })).status).toBe(404);
    const ok = await book({ user: '  ann  ', title: ' trimmed ' });
    expect(ok.body).toMatchObject({ user: 'ann', title: 'trimmed' });
  });
});

describe('R2 room conflicts (half-open intervals)', () => {
  test('adjacent is fine, one-minute overlap is not, containment is not', async () => {
    await book({ start: '10:00', end: '11:00' });
    expect((await book({ user: 'b', start: '11:00', end: '12:00' })).status).toBe(201);
    expect((await book({ user: 'c', start: '09:00', end: '10:00' })).status).toBe(201);
    expect((await book({ user: 'd', start: '10:45', end: '11:15' })).status).toBe(409);
    expect((await book({ user: 'e', start: '09:30', end: '12:30' })).status).toBe(409);
    const r = await book({ user: 'f', start: '10:15', end: '10:30' });
    expect(r.status).toBe(409); expect(r.body.conflicts).toEqual([1]);
  });
  test('conflicts list every blocking booking; other rooms and other dates do not block', async () => {
    await book({ start: '10:00', end: '11:00' }); await book({ user: 'b', start: '11:00', end: '12:00' });
    const r = await book({ user: 'c', start: '10:30', end: '11:30' });
    expect(r.status).toBe(409); expect(r.body.conflicts.sort()).toEqual([1, 2]);
    expect((await book({ user: 'c', roomId: 'beta' })).status).toBe(201);
    expect((await book({ user: 'c', date: D7 })).status).toBe(201);
  });
  test('cancelled bookings do not block', async () => {
    const b = (await book({})).body;
    await request(app).delete(`/api/bookings/${b.id}`);
    expect((await book({ user: 'b' })).status).toBe(201);
  });
});

describe('R3 capacity', () => {
  test.each([['alpha', 4, 201], ['alpha', 5, 400], ['beta', 8, 201], ['beta', 9, 400], ['gamma', 12, 201], ['delta', 20, 201], ['delta', 21, 400]])
  ('%s x %i -> %i', async (room, n, code) => { expect((await book({ roomId: room, attendees: n })).status).toBe(code); });
});

describe('R4 user double-booking across rooms', () => {
  test('same user overlapping in another room -> 409 with the other booking id', async () => {
    await book({ roomId: 'alpha', start: '10:00', end: '11:00' });
    const r = await book({ roomId: 'beta', start: '10:30', end: '11:30' });
    expect(r.status).toBe(409); expect(r.body.conflicts).toEqual([1]);
    expect((await book({ roomId: 'beta', start: '11:00', end: '12:00' })).status).toBe(201);
    expect((await book({ roomId: 'gamma', user: 'bob', start: '10:30', end: '11:30' })).status).toBe(201);
  });
});

describe('R5 daily quota', () => {
  test('fourth confirmed booking on one date is rejected; cancelled ones free the quota; other dates separate', async () => {
    await book({ start: '08:00', end: '08:30' }); await book({ start: '09:00', end: '09:30' }); const third = (await book({ start: '10:00', end: '10:30' })).body;
    const r = await book({ start: '11:00', end: '11:30' });
    expect(r.status).toBe(409); expect(r.body.conflicts).toEqual([]);
    expect((await book({ start: '11:00', end: '11:30', date: D7 })).status).toBe(201);
    await request(app).delete(`/api/bookings/${third.id}`);
    expect((await book({ start: '11:00', end: '11:30' })).status).toBe(201);
  });
});

describe('R6 blackouts', () => {
  test('blackout blocks bookings and is reported with a prefixed id', async () => {
    const bl = await blackout('alpha', {});
    expect(bl.status).toBe(201); expect(bl.body).toMatchObject({ id: 1, roomId: 'alpha', start: '12:00', end: '13:00', reason: 'cleaning' });
    const r = await book({ start: '12:30', end: '13:30' });
    expect(r.status).toBe(409); expect(r.body.conflicts).toEqual(['blackout:1']);
    expect((await book({ start: '13:00', end: '14:00' })).status).toBe(201);
    expect((await book({ roomId: 'beta', user: 'bob', start: '12:30', end: '13:30' })).status).toBe(201);
    const av = await avail('alpha');
    expect(av).toEqual([{ start: '08:00', end: '12:00' }, { start: '14:00', end: '20:00' }]);
  });
  test('blackout over an existing booking is rejected; blackouts have no max duration; validation', async () => {
    await book({ start: '10:00', end: '11:00' });
    const r = await blackout('alpha', { start: '09:00', end: '12:00' });
    expect(r.status).toBe(409); expect(r.body.conflicts).toEqual([1]);
    expect((await blackout('beta', { start: '08:00', end: '20:00' })).status).toBe(201);
    expect((await blackout('beta', { start: '08:10', end: '09:00', date: D7 })).status).toBe(400);
    expect((await blackout('beta', { reason: '', date: D7 })).status).toBe(400);
    expect((await blackout('omega', {})).status).toBe(404);
    const list = (await request(app).get('/api/rooms/beta/blackouts')).body;
    expect(list).toHaveLength(1);
    expect((await request(app).delete(`/api/blackouts/${list[0].id}`)).status).toBe(204);
    expect((await request(app).delete(`/api/blackouts/${list[0].id}`)).status).toBe(404);
    expect(await avail('beta')).toEqual([{ start: '08:00', end: '20:00' }]);
  });
});

describe('R7 updates', () => {
  test('moving a booking excludes itself from conflict checks; all rules re-checked', async () => {
    const b = (await book({ start: '10:00', end: '11:00' })).body;
    await book({ user: 'bob', start: '12:00', end: '13:00' });
    expect((await request(app).patch(`/api/bookings/${b.id}`).send({ start: '10:30', end: '11:30' })).status).toBe(200);
    expect((await request(app).patch(`/api/bookings/${b.id}`).send({ start: '12:30', end: '13:30' })).status).toBe(409);
    expect((await request(app).patch(`/api/bookings/${b.id}`).send({ attendees: 5 })).status).toBe(400);
    expect((await request(app).patch(`/api/bookings/${b.id}`).send({ roomId: 'delta', attendees: 20 })).status).toBe(200);
    expect((await request(app).patch(`/api/bookings/${b.id}`).send({ start: '10:10' })).status).toBe(400);
    expect((await request(app).patch(`/api/bookings/${b.id}`).send({ user: 'zed' })).status).toBe(400);
    expect((await request(app).patch(`/api/bookings/${b.id}`).send({ status: 'cancelled' })).status).toBe(400);
    await blackout('delta', { start: '10:00', end: '12:00', date: D7 });
    const r = await request(app).patch(`/api/bookings/${b.id}`).send({ date: D7 });
    expect(r.status).toBe(409); expect(r.body.conflicts).toEqual(['blackout:1']);
    const final = (await request(app).get(`/api/bookings/${b.id}`)).body;
    expect(final).toMatchObject({ roomId: 'delta', attendees: 20, start: '10:30', end: '11:30', date: D, user: 'ann' });
    expect((await request(app).patch('/api/bookings/999').send({ title: 'x' })).status).toBe(404);
  });
  test('update that would exceed the user quota is rejected; cancelled booking cannot be updated', async () => {
    await book({ start: '08:00', end: '08:30' }); await book({ start: '09:00', end: '09:30' }); await book({ start: '10:00', end: '10:30' });
    const other = (await book({ date: D7 })).body;
    expect((await request(app).patch(`/api/bookings/${other.id}`).send({ date: D, start: '11:00', end: '11:30' })).status).toBe(409);
    await request(app).delete(`/api/bookings/${other.id}`);
    expect((await request(app).patch(`/api/bookings/${other.id}`).send({ title: 'new' })).status).toBe(409);
  });
});

describe('R8 cancel', () => {
  test('cancel keeps the record, is not repeatable, and frees availability', async () => {
    const b = (await book({})).body;
    const r = await request(app).delete(`/api/bookings/${b.id}`);
    expect(r.status).toBe(200); expect(r.body.status).toBe('cancelled');
    expect((await request(app).delete(`/api/bookings/${b.id}`)).status).toBe(409);
    expect((await request(app).get(`/api/bookings/${b.id}`)).body.status).toBe('cancelled');
    expect(await avail('alpha')).toEqual([{ start: '08:00', end: '20:00' }]);
    expect((await request(app).get(`/api/bookings?date=${D}`)).body).toHaveLength(1);
    expect((await request(app).get(`/api/bookings?date=${D}&status=confirmed`)).body).toHaveLength(0);
    expect((await request(app).delete('/api/bookings/999')).status).toBe(404);
  });
});

describe('R9 recurring series', () => {
  test('weekly instances share a seriesId; all-or-nothing on conflict with per-date report', async () => {
    const s = await book({ repeat: { weeks: 3 } });
    expect(s.status).toBe(201); expect(s.body.seriesId).toBe(1);
    expect(s.body.bookings.map(b => b.date)).toEqual([D, D7, D14]);
    expect(s.body.bookings.every(b => b.seriesId === 1 && b.status === 'confirmed')).toBe(true);
    await book({ user: 'bob', roomId: 'beta', date: '2026-12-28', start: '10:30', end: '11:30' });   // week 4 blocked in beta
    const fail = await book({ user: 'cat', roomId: 'beta', repeat: { weeks: 5 } });
    expect(fail.status).toBe(409);
    expect(fail.body.conflicts).toEqual([{ date: '2026-12-28', conflicts: [expect.any(Number)] }]);
    expect((await request(app).get('/api/bookings?user=cat')).body).toHaveLength(0);     // nothing created
    expect((await book({ user: 'cat', roomId: 'gamma', repeat: { weeks: 2 } })).body.seriesId).toBe(2);
  });
  test('series validation and quota; cancelling a series', async () => {
    expect((await book({ repeat: { weeks: 1 } })).status).toBe(400);
    expect((await book({ repeat: { weeks: 13 } })).status).toBe(400);
    expect((await book({ repeat: { weeks: 2 }, attendees: 9 })).status).toBe(400);
    const s = (await book({ repeat: { weeks: 4 } })).body;
    await request(app).delete(`/api/bookings/${s.bookings[1].id}`);                 // cancel one instance by hand
    const r = await request(app).delete(`/api/series/${s.seriesId}`);
    expect(r.status).toBe(200); expect(r.body).toEqual({ seriesId: s.seriesId, cancelled: 3 });
    expect((await request(app).get(`/api/bookings?status=confirmed`)).body).toHaveLength(0);
    expect((await request(app).delete(`/api/series/${s.seriesId}`)).body.cancelled).toBe(0);
    expect((await request(app).delete('/api/series/99')).status).toBe(404);
  });
  test('a series instance counts toward the daily quota and respects blackouts', async () => {
    await book({ start: '08:00', end: '08:30', date: D7 }); await book({ start: '09:00', end: '09:30', date: D7 }); await book({ start: '12:00', end: '12:30', date: D7 });
    const r = await book({ repeat: { weeks: 2 } });
    expect(r.status).toBe(409); expect(r.body.conflicts).toEqual([{ date: D7, conflicts: [] }]);
    await blackout('alpha', { date: D14, start: '10:00', end: '11:00' });
    const r2 = await book({ user: 'zoe', repeat: { weeks: 3 } });
    expect(r2.status).toBe(409); expect(r2.body.conflicts).toEqual([{ date: D14, conflicts: ['blackout:1'] }]);
  });
});

describe('R10 error precedence and availability merging', () => {
  test('validation beats blackout beats room beats user beats quota', async () => {
    await blackout('alpha', { start: '10:00', end: '11:00' });
    await book({ user: 'bob', roomId: 'alpha', start: '11:00', end: '12:00' });
    await book({ user: 'ann', roomId: 'beta', start: '11:00', end: '12:00' });
    expect((await book({ start: '10:00', end: '11:00', attendees: 99 })).status).toBe(400);               // validation first
    expect((await book({ start: '10:30', end: '11:30' })).body.conflicts).toEqual(['blackout:1']);         // blackout before room/user
    expect((await book({ start: '11:00', end: '12:00' })).body.conflicts).toEqual([1]);                    // room before user (ann busy in beta too)
    expect((await book({ roomId: 'gamma', start: '11:30', end: '12:30' })).body.conflicts).toEqual([2]);   // user conflict
  });
  test('availability merges adjacent and overlapping busy periods and sorts', async () => {
    await book({ start: '09:00', end: '10:00' }); await book({ user: 'b', start: '10:00', end: '11:00' });
    await blackout('alpha', { start: '10:30', end: '12:00' }).then(r => expect(r.status).toBe(409));
    await blackout('alpha', { start: '11:00', end: '12:00' });
    await book({ user: 'c', start: '18:00', end: '20:00' });
    expect(await avail('alpha')).toEqual([{ start: '08:00', end: '09:00' }, { start: '12:00', end: '18:00' }]);
    expect(await avail('alpha', D7)).toEqual([{ start: '08:00', end: '20:00' }]);
    expect((await request(app).get('/api/rooms/alpha/availability')).status).toBe(400);
    expect((await request(app).get('/api/rooms/omega/availability?date=' + D)).status).toBe(404);
  });
  test('listing filters and sort order', async () => {
    await book({ date: D7, start: '09:00', end: '09:30' }); await book({ start: '15:00', end: '16:00' }); await book({ user: 'b', roomId: 'beta', start: '08:00', end: '09:00' });
    const all = (await request(app).get('/api/bookings')).body;
    expect(all.map(b => b.id)).toEqual([3, 2, 1]);
    expect((await request(app).get(`/api/bookings?date=${D}&room=beta`)).body.map(b => b.id)).toEqual([3]);
    expect((await request(app).get('/api/bookings?user=ann')).body.map(b => b.id)).toEqual([2, 1]);
  });
});

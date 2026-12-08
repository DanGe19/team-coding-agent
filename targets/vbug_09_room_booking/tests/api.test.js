const request = require('supertest');
const app = require('../index');

const D = '2026-12-07';
const book = (o) => request(app).post('/api/bookings').send({ roomId: 'alpha', user: 'ann', title: 'meeting', date: D, start: '10:00', end: '11:00', attendees: 2, ...o });

beforeEach(async () => { await request(app).post('/api/reset'); });

describe('Room booking API (visible)', () => {
  test('rooms are fixed', async () => {
    const res = await request(app).get('/api/rooms');
    expect(res.status).toBe(200);
    expect(res.body.map(r => [r.id, r.capacity])).toEqual([['alpha', 4], ['beta', 8], ['gamma', 12], ['delta', 20]]);
  });

  test('create a booking and read it back', async () => {
    const res = await book({});
    expect(res.status).toBe(201);
    expect(res.body).toMatchObject({ id: 1, roomId: 'alpha', user: 'ann', date: D, start: '10:00', end: '11:00', status: 'confirmed', seriesId: null });
    expect((await request(app).get('/api/bookings/1')).body.title).toBe('meeting');
  });

  test('overlapping booking in the same room is rejected with 409 and conflicts', async () => {
    await book({});
    const res = await book({ user: 'bob', start: '10:30', end: '11:30' });
    expect(res.status).toBe(409);
    expect(res.body.conflicts).toEqual([1]);
  });

  test('basic validation: off-grid time and too many attendees', async () => {
    expect((await book({ start: '10:10', end: '11:00' })).status).toBe(400);
    expect((await book({ attendees: 5 })).status).toBe(400);
  });

  test('cancel frees the slot; availability reflects bookings', async () => {
    await book({});
    expect((await request(app).delete('/api/bookings/1')).status).toBe(200);
    expect((await book({ user: 'bob' })).status).toBe(201);
    const av = (await request(app).get('/api/rooms/alpha/availability?date=' + D)).body;
    expect(av.free).toEqual([{ start: '08:00', end: '10:00' }, { start: '11:00', end: '20:00' }]);
  });
});

// Hidden visual oracle for vbug_room_booking_drift. The agent never sees this file.
//
// Defect: booking and blackout blocks are drawn with a different height per 15 minutes than the
// grid rows, so they drift away from the time rows they belong to, more the later the booking is.
// A 16:00-17:00 booking ends up drawn at about 14:50-15:45.
//
// The check is the one a person makes: does each block start on the row of its start time and end
// on the row of its end time? Rows are found through the `.slot[data-time]` elements of the same
// room column, so any row height passes as long as blocks and rows agree.
const { test, expect } = require('@playwright/test');
const BASE = process.env.VBUG_BASE_URL || 'http://localhost:3000';
const D = '2026-12-07';

const BOOKINGS = [
  { roomId: 'alpha', user: 'ana', title: 'Standup', start: '09:00', end: '09:30', attendees: 3 },
  { roomId: 'beta', user: 'ben', title: 'Design review', start: '10:00', end: '11:30', attendees: 6 },
  { roomId: 'gamma', user: 'cat', title: 'Planning', start: '13:00', end: '17:00', attendees: 10 },
  { roomId: 'delta', user: 'dan', title: 'All hands', start: '16:00', end: '17:00', attendees: 18 },
  { roomId: 'alpha', user: 'eve', title: 'Wrap-up', start: '18:00', end: '20:00', attendees: 2 },
];
const BLACKOUT = { roomId: 'beta', start: '14:00', end: '16:00', reason: 'Maintenance' };

// Top and bottom edge (page y) of a block, and of the rows of its start and end times.
const edges = (page, blockSelector, roomId, start, end) => page.evaluate(([blockSelector, roomId, start, end]) => {
  const col = document.querySelector(`.room-col[data-room="${roomId}"]`);
  const block = col && col.querySelector(blockSelector);
  if (!block) return null;
  const slot = t => col.querySelector(`.slot[data-time="${t}"]`);
  const b = block.getBoundingClientRect();
  const last = slot('19:45').getBoundingClientRect();
  return { top: b.top, bottom: b.bottom, startRow: slot(start).getBoundingClientRect().top,
    endRow: end === '20:00' ? last.bottom : slot(end).getBoundingClientRect().top, row: last.height };
}, [blockSelector, roomId, start, end]);

async function seed(request) {
  await request.post(`${BASE}/api/reset`);
  const ids = [];
  for (const b of BOOKINGS) {
    const r = await request.post(`${BASE}/api/bookings`, { data: { ...b, date: D } });
    expect(r.status(), `could not create the booking ${b.title}`).toBe(201);
    ids.push((await r.json()).id);
  }
  const r = await request.post(`${BASE}/api/rooms/${BLACKOUT.roomId}/blackouts`, { data: { date: D, start: BLACKOUT.start, end: BLACKOUT.end, reason: BLACKOUT.reason } });
  expect(r.status()).toBe(201);
  return { ids, blackoutId: (await r.json()).id };
}

async function openDay(page, width) {
  await page.setViewportSize({ width, height: 900 });
  await page.goto(BASE);
  await page.locator('#date').fill(D);
  await page.locator('#date').dispatchEvent('change');
  await expect(page.locator('.booking')).toHaveCount(BOOKINGS.length);
}

for (const width of [1280, 1000]) {
  test(`at ${width} px every booking block starts and ends on the rows of its times`, async ({ page, request }) => {
    const { ids } = await seed(request);
    await openDay(page, width);
    for (const [i, b] of BOOKINGS.entries()) {
      const e = await edges(page, `.booking[data-id="${ids[i]}"]`, b.roomId, b.start, b.end);
      expect(e, `${b.title} is not drawn in the ${b.roomId} column`).not.toBeNull();
      const tol = Math.max(4, e.row * 0.3);           // well under one 15-minute row
      expect(Math.abs(e.top - e.startRow), `${b.title} (${b.start}-${b.end}) starts ${Math.round(e.top - e.startRow)} px away from its ${b.start} row`).toBeLessThanOrEqual(tol);
      expect(Math.abs(e.bottom - e.endRow), `${b.title} (${b.start}-${b.end}) ends ${Math.round(e.bottom - e.endRow)} px away from its ${b.end} line`).toBeLessThanOrEqual(tol);
    }
  });
}

test('a blackout block starts and ends on the rows of its times', async ({ page, request }) => {
  const { blackoutId } = await seed(request);
  await openDay(page, 1280);
  const e = await edges(page, `.blackout[data-id="${blackoutId}"]`, BLACKOUT.roomId, BLACKOUT.start, BLACKOUT.end);
  expect(e, 'the blackout is not drawn in its room column').not.toBeNull();
  const tol = Math.max(4, e.row * 0.3);
  expect(Math.abs(e.top - e.startRow), `the blackout starts ${Math.round(e.top - e.startRow)} px away from its ${BLACKOUT.start} row`).toBeLessThanOrEqual(tol);
  expect(Math.abs(e.bottom - e.endRow), `the blackout ends ${Math.round(e.bottom - e.endRow)} px away from its ${BLACKOUT.end} line`).toBeLessThanOrEqual(tol);
});

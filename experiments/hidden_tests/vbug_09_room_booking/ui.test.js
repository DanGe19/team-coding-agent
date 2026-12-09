const { test, expect } = require('@playwright/test');
const BASE = 'http://localhost:3000';
const D = '2026-12-07';
const add = (request, o) => request.post(`${BASE}/api/bookings`, { data: { roomId: 'alpha', user: 'ann', title: 'm', date: D, start: '10:00', end: '11:00', attendees: 2, ...o } });

test.beforeEach(async ({ request }) => { await request.post(`${BASE}/api/reset`); });

async function gotoDate(page, d) { await page.goto(BASE); await page.locator('#date').fill(d); await page.locator('#date').dispatchEvent('change'); }

test('existing bookings and blackouts render in the right column with correct height', async ({ page, request }) => {
  await add(request, {}); await add(request, { roomId: 'gamma', user: 'bob', title: 'long', start: '13:00', end: '17:00', attendees: 10 });
  await request.post(`${BASE}/api/rooms/beta/blackouts`, { data: { date: D, start: '12:00', end: '13:00', reason: 'cleaning' } });
  await gotoDate(page, D);
  await expect(page.locator('.room-col[data-room="alpha"] .booking[data-id="1"]')).toBeVisible();
  await expect(page.locator('.room-col[data-room="beta"] .blackout')).toHaveText('cleaning');
  const h1 = await page.locator('.booking[data-id="1"]').evaluate(e => e.getBoundingClientRect().height);
  const h2 = await page.locator('.booking[data-id="2"]').evaluate(e => e.getBoundingClientRect().height);
  expect(h2 / h1).toBeGreaterThan(3.5); expect(h2 / h1).toBeLessThan(4.5);     // 4 h vs 1 h
  const slotTop = await page.locator('.room-col[data-room="alpha"] .slot[data-time="10:00"]').evaluate(e => e.getBoundingClientRect().top);
  const blockTop = await page.locator('.booking[data-id="1"]').evaluate(e => e.getBoundingClientRect().top);
  expect(Math.abs(slotTop - blockTop)).toBeLessThan(4);
});

test('cancelled bookings disappear from the grid; next/prev day navigation', async ({ page, request }) => {
  const b = (await (await add(request, {})).json());
  await add(request, { date: '2026-12-08', user: 'bob', title: 'tomorrow' });
  await gotoDate(page, D);
  await expect(page.locator('.booking')).toHaveCount(1);
  await request.delete(`${BASE}/api/bookings/${b.id}`);
  await page.locator('#btn-next-day').click();
  await expect(page.locator('#date')).toHaveValue('2026-12-08');
  await expect(page.locator('.booking .booking-title')).toHaveText(['tomorrow']);
  await page.locator('#btn-prev-day').click();
  await expect(page.locator('.booking')).toHaveCount(0);
});

test('clicking a free slot pre-fills the form; booking a series shows the series message', async ({ page }) => {
  await gotoDate(page, D);
  await page.locator('.room-col[data-room="gamma"] .slot[data-time="15:30"]').click();
  await expect(page.locator('#f-room')).toHaveValue('gamma');
  await expect(page.locator('#f-date')).toHaveValue(D);
  await expect(page.locator('#f-start')).toHaveValue('15:30');
  await expect(page.locator('#f-end')).toHaveValue('16:30');
  await page.locator('#f-user').fill('cat'); await page.locator('#f-title').fill('weekly'); await page.locator('#f-repeat').fill('3');
  await page.locator('#btn-book').click();
  await expect(page.locator('#form-message')).toHaveText('Booked series #1 (3)');
  await expect(page.locator('.room-col[data-room="gamma"] .booking')).toHaveCount(1);
  await page.locator('#btn-next-day').click(); for (let i = 0; i < 6; i++) await page.locator('#btn-next-day').click();
  await expect(page.locator('#date')).toHaveValue('2026-12-14');
  await expect(page.locator('.room-col[data-room="gamma"] .booking .booking-user')).toHaveText(['cat']);
});

test('form errors: quota message with empty conflicts, blackout conflict text', async ({ page, request }) => {
  await add(request, { start: '08:00', end: '08:30' }); await add(request, { start: '09:00', end: '09:30' }); await add(request, { start: '12:00', end: '12:30' });
  await request.post(`${BASE}/api/rooms/beta/blackouts`, { data: { date: D, start: '14:00', end: '15:00', reason: 'x' } });
  await gotoDate(page, D);
  await page.locator('#f-user').fill('ann'); await page.locator('#f-title').fill('4th'); await page.locator('#f-date').fill(D);
  await page.locator('#f-start').selectOption('16:00'); await page.locator('#f-end').selectOption('17:00');
  await page.locator('#btn-book').click();
  await expect(page.locator('#form-error')).not.toHaveText('');
  await expect(page.locator('#form-error')).not.toContainText('Conflicts:');
  await page.locator('#f-user').fill('bob'); await page.locator('#f-room').selectOption('beta');
  await page.locator('#f-start').selectOption('14:30'); await page.locator('#f-end').selectOption('15:30');
  await page.locator('#btn-book').click();
  await expect(page.locator('#form-error')).toContainText('Conflicts: blackout:1');
  await expect(page.locator('.booking')).toHaveCount(3);
});

test('my bookings: filter by user, cancel from the list, cancelled row style', async ({ page, request }) => {
  await add(request, { title: 'a' }); await add(request, { user: 'bob', roomId: 'beta', title: 'b' }); await add(request, { title: 'c', start: '14:00', end: '15:00' });
  await gotoDate(page, D);
  await page.locator('#filter-user').fill('ann');
  const rows = page.locator('#my-bookings .booking-row');
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(0).locator('.row-time')).toHaveText('10:00–11:00');
  await expect(rows.nth(1).locator('.row-title')).toHaveText('c');
  await rows.nth(0).locator('.btn-cancel').click();
  await expect(page.locator('#my-bookings .booking-row[data-id="1"]')).toHaveClass(/cancelled/);
  await expect(page.locator('#my-bookings .booking-row[data-id="1"] .row-status')).toHaveText('cancelled');
  await expect(page.locator('#my-bookings .booking-row[data-id="1"] .btn-cancel')).toHaveCount(0);
  await expect(page.locator('.room-col[data-room="alpha"] .booking')).toHaveCount(1);
});

test('availability panel follows the selected room and updates after booking', async ({ page, request }) => {
  await add(request, { roomId: 'delta', user: 'bob', start: '09:00', end: '12:00', attendees: 15 });
  await gotoDate(page, D);
  await page.locator('#f-room').selectOption('delta');
  await expect(page.locator('#availability .free-slot')).toHaveText(['08:00–09:00', '12:00–20:00']);
  await page.locator('#f-user').fill('ann'); await page.locator('#f-title').fill('late'); await page.locator('#f-date').fill(D);
  await page.locator('#f-start').selectOption('18:00'); await page.locator('#f-end').selectOption('20:00');
  await page.locator('#btn-book').click();
  await expect(page.locator('#availability .free-slot')).toHaveText(['08:00–09:00', '12:00–18:00']);
  await page.locator('#f-room').selectOption('alpha');
  await expect(page.locator('#availability .free-slot')).toHaveText(['08:00–20:00']);
});

test('room headers show capacity; a booking shows user and title', async ({ page, request }) => {
  await add(request, { roomId: 'beta', user: 'Dana', title: 'Retro', attendees: 8 });
  await gotoDate(page, D);
  await expect(page.locator('.room-col[data-room="beta"] .room-name')).toHaveText('Beta');
  await expect(page.locator('.room-col[data-room="beta"] .room-cap')).toHaveText('cap 8');
  await expect(page.locator('.booking[data-id="1"] .booking-user')).toHaveText('Dana');
  await expect(page.locator('.booking[data-id="1"] .booking-title')).toHaveText('Retro');
});

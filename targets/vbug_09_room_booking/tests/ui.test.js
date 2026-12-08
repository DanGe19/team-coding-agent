const { test, expect } = require('@playwright/test');
const BASE = 'http://localhost:3000';
const D = '2026-12-07';

test.beforeEach(async ({ request }) => { await request.post(`${BASE}/api/reset`); });

test('grid shows four room columns with 48 slots each', async ({ page }) => {
  await page.goto(BASE);
  await expect(page.locator('.room-col')).toHaveCount(4);
  await expect(page.locator('.room-col[data-room="alpha"] .slot')).toHaveCount(48);
  await expect(page.locator('.room-col[data-room="alpha"] .slot').first()).toHaveAttribute('data-time', '08:00');
  await expect(page.locator('.room-col[data-room="delta"] .room-cap')).toContainText('20');
});

test('booking through the form shows a block in the grid', async ({ page }) => {
  await page.goto(BASE);
  await page.locator('#f-room').selectOption('beta');
  await page.locator('#f-user').fill('ann'); await page.locator('#f-title').fill('Design review');
  await page.locator('#f-date').fill(D); await page.locator('#f-start').selectOption('13:00'); await page.locator('#f-end').selectOption('14:30');
  await page.locator('#f-attendees').fill('5');
  await page.locator('#btn-book').click();
  await expect(page.locator('#form-message')).toHaveText('Booked #1');
  await expect(page.locator('#date')).toHaveValue(D);
  const block = page.locator('.room-col[data-room="beta"] .booking[data-id="1"]');
  await expect(block.locator('.booking-title')).toHaveText('Design review');
  await expect(block.locator('.booking-user')).toHaveText('ann');
});

test('server error is shown in the form', async ({ page, request }) => {
  await request.post(`${BASE}/api/bookings`, { data: { roomId: 'alpha', user: 'bob', title: 'x', date: D, start: '10:00', end: '11:00', attendees: 1 } });
  await page.goto(BASE);
  await page.locator('#f-user').fill('ann'); await page.locator('#f-title').fill('y'); await page.locator('#f-date').fill(D);
  await page.locator('#f-start').selectOption('10:30'); await page.locator('#f-end').selectOption('11:00');
  await page.locator('#btn-book').click();
  await expect(page.locator('#form-error')).toContainText('Conflicts: 1');
});

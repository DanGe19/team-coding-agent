const { test, expect } = require('@playwright/test');
const BASE = 'http://localhost:3000';

test.beforeEach(async ({ request }) => { await request.post(`${BASE}/api/reset`); });

test('page lists users in the actor selector and shows zero counts', async ({ page }) => {
  await page.goto(BASE);
  await expect(page.locator('#actor option')).toHaveCount(5);
  await expect(page.locator('#actor')).toHaveValue('ana');
  await expect(page.locator('#counts span[data-state]')).toHaveCount(9);
  await expect(page.locator('#counts span[data-state="draft"]')).toHaveText('0');
  await expect(page.locator('#revenue')).toHaveText('$0.00');
});

test('creating an order adds a row with a draft badge and selects it', async ({ page }) => {
  await page.goto(BASE);
  await page.locator('#new-owner').selectOption('ben');
  await page.locator('#new-address').fill('2 Side St');
  await page.locator('#create').click();
  const row = page.locator('#orders .order-row[data-id="1"]');
  await expect(row.locator('.owner')).toHaveText('Ben');
  await expect(row.locator('.state .badge')).toHaveClass(/badge-draft/);
  await expect(row.locator('.total')).toHaveText('$0.00');
  await expect(page.locator('#detail')).toBeVisible();
  await expect(page.locator('#detail-id')).toHaveText('1');
  await expect(page.locator('#counts span[data-state="draft"]')).toHaveText('1');
});

test('action buttons follow the state and the actor', async ({ page, request }) => {
  await request.post(`${BASE}/api/orders`, { data: { owner: 'ana', shippingAddress: 'x' } });
  await page.goto(BASE);
  await page.locator('#orders .order-row[data-id="1"]').click();
  // ana (owner) on a draft: cancel + submit
  await expect(page.locator('#actions button')).toHaveCount(2);
  await expect(page.locator('#actions button[data-action="submit"]')).toBeVisible();
  // eve (warehouse) on a draft: nothing
  await page.locator('#actor').selectOption('eve');
  await expect(page.locator('#actions button')).toHaveCount(0);
});

const { test, expect } = require('@playwright/test');
const BASE = 'http://localhost:3000';
const H = (u) => ({ 'X-User': u, 'Content-Type': 'application/json' });

test.beforeEach(async ({ request }) => { await request.post(`${BASE}/api/reset`); });

test('tabs: products first, exactly one view visible; user selector defaults to Ava', async ({ page }) => {
  await page.goto(BASE);
  await expect(page.locator('#user')).toHaveValue('ava');
  await expect(page.locator('#user option')).toHaveCount(4);
  await expect(page.locator('#view-products')).toBeVisible();
  await expect(page.locator('#view-orders')).toBeHidden();
  await expect(page.locator('#tab-invoices')).toBeVisible();
  await expect(page.locator('#notif-count')).toHaveText('0');
  await page.locator('#tab-orders').click();
  await expect(page.locator('#view-orders')).toBeVisible();
  await expect(page.locator('#view-products')).toBeHidden();
});

test('product form creates a product with the price in dollars', async ({ page, request }) => {
  await page.goto(BASE);
  await page.locator('#p-sku').fill('A-1');
  await page.locator('#p-name').fill('Widget');
  await page.locator('#p-price').fill('19.99');
  await page.locator('#p-save').click();
  const row = page.locator('#products .product-row[data-sku="A-1"]');
  await expect(row.locator('.price')).toHaveText('$19.99');
  await expect(row.locator('.status')).toHaveText('active');
  const p = await (await request.get(`${BASE}/api/products/A-1`, { headers: H('sam') })).json();
  expect(p.price).toBe(1999);
});

test('inventory table shows on hand/reserved per warehouse and a LOW flag', async ({ page, request }) => {
  await request.post(`${BASE}/api/products`, { headers: H('ava'), data: { sku: 'A-1', name: 'Widget', price: 1999, reorderPoint: 5 } });
  await request.post(`${BASE}/api/suppliers`, { headers: H('ava'), data: { name: 'Acme', email: 'a@b.c' } });
  await request.post(`${BASE}/api/purchase-orders`, { headers: H('ava'), data: { supplierId: 1, warehouse: 'B', lines: [{ sku: 'A-1', qty: 3, unitCost: 100 }] } });
  await request.post(`${BASE}/api/purchase-orders/1/receive`, { headers: H('wes') });
  await page.goto(BASE);
  await page.locator('#tab-inventory').click();
  const row = page.locator('#inventory .stock-row[data-sku="A-1"]');
  await expect(row.locator('.a')).toHaveText('0/0');
  await expect(row.locator('.b')).toHaveText('3/0');
  await expect(row.locator('.available')).toHaveText('3');
  await expect(row.locator('.low')).toHaveText('LOW');
  await expect(row.locator('.low')).toHaveClass(/is-low/);
});

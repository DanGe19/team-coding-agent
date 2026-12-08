// Hidden visual oracle for vbug_kanban_narrow_overflow. The agent never sees this file.
//
// Defect: in an 800 px wide window the three columns no longer fit: each column is forced to at
// least 300 px and the rule for narrow windows never applies, so the third column runs off the
// right edge and the page scrolls sideways. At 1280 px the board looks right.
//
// The checks accept any layout that keeps all three columns inside an 800 px window (stacked or
// side by side) and that still shows them side by side on a desktop window.
const { test, expect } = require('@playwright/test');
const BASE = process.env.VBUG_BASE_URL || 'http://localhost:3000';

const CARDS = [
  ['Write the project proposal', 'todo'],
  ['Collect benchmark results for every task and setting before the meeting', 'todo'],
  ['Book a room', 'todo'],
  ['Review the pull request', 'doing'],
  ['Fix the login page', 'doing'],
  ['Set up the repository', 'done'],
];

async function openBoard(page, request, width) {
  await request.delete(`${BASE}/api/cards`);
  for (const [title, column] of CARDS) await request.post(`${BASE}/api/cards`, { data: { title, column } });
  await page.setViewportSize({ width, height: 800 });
  await page.goto(`${BASE}/`);
  await expect(page.locator('.card')).toHaveCount(CARDS.length);
}

const columns = page => page.evaluate(() => [...document.querySelectorAll('.column')].map(c => {
  const r = c.getBoundingClientRect();
  return { name: c.dataset.column, left: r.left, right: r.right, top: r.top, width: r.width };
}));

test('at 800px all three columns fit in the window and the page does not scroll sideways', async ({ page, request }) => {
  await openBoard(page, request, 800);
  const cols = await columns(page);
  expect(cols.map(c => c.name)).toEqual(['todo', 'doing', 'done']);
  for (const c of cols) {
    expect(c.left, `column ${c.name} starts left of the window`).toBeGreaterThanOrEqual(-1);
    expect(c.right, `column ${c.name} runs past the right edge of an 800px window`).toBeLessThanOrEqual(801);
    expect(c.width, `column ${c.name} is too narrow to use`).toBeGreaterThan(150);
  }
  const page_ = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }));
  expect(page_.scroll, 'the page is wider than the window').toBeLessThanOrEqual(page_.client + 1);
});

test('at 1280px the three columns are side by side', async ({ page, request }) => {
  await openBoard(page, request, 1280);
  const cols = await columns(page);
  expect(Math.abs(cols[0].top - cols[1].top)).toBeLessThan(4);
  expect(Math.abs(cols[1].top - cols[2].top)).toBeLessThan(4);
  expect(cols[1].left).toBeGreaterThan(cols[0].right - 1);
  expect(cols[2].left).toBeGreaterThan(cols[1].right - 1);
  expect(cols[2].right).toBeLessThanOrEqual(1281);
});

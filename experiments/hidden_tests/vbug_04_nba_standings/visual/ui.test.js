// Hidden visual oracle for vbug_nba_tables_overflow. The agent never sees this file.
//
// Defect: in an 800 px wide window the two conference tables stay side by side with a forced
// minimum width, so the West table runs off the right edge and the page scrolls sideways.
// At 1280 px the page looks right.
//
// The checks accept any layout that keeps both tables readable inside an 800 px window: stacked,
// or narrower side by side, or each in its own scrolling box.
const { test, expect } = require('@playwright/test');
const BASE = process.env.VBUG_BASE_URL || 'http://localhost:3000';

async function openStandings(page, request, width) {
  await request.post(`${BASE}/api/import-sample`);
  await page.setViewportSize({ width, height: 800 });
  await page.goto(`${BASE}/`);
  await expect(page.locator('#standings-east tr.team-row')).toHaveCount(15);
  await expect(page.locator('#standings-west tr.team-row')).toHaveCount(15);
}

// The part of an element a person can see: its box cut by the window and by every ancestor that clips or scrolls.
const visibleBox = (page, selector) => page.locator(selector).evaluate(el => {
  const r = el.getBoundingClientRect();
  let left = Math.max(r.left, 0), right = Math.min(r.right, document.documentElement.clientWidth);
  for (let p = el.parentElement; p; p = p.parentElement) {
    if (getComputedStyle(p).overflowX !== 'visible') {
      const b = p.getBoundingClientRect();
      left = Math.max(left, b.left); right = Math.min(right, b.right);
    }
  }
  return { left: r.left, right: r.right, width: r.width, shown: Math.max(0, right - left) };
});

test('at 800px both conference tables are inside the window and the page does not scroll sideways', async ({ page, request }) => {
  await openStandings(page, request, 800);
  const page_ = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }));
  expect(page_.scroll, 'the page is wider than the window').toBeLessThanOrEqual(page_.client + 1);
  for (const id of ['#standings-east', '#standings-west']) {
    const box = await visibleBox(page, id);
    expect(box.left, `${id} starts left of the window`).toBeGreaterThanOrEqual(-1);
    expect(box.shown, `${id}: only ${Math.round(box.shown)}px of it can be seen at 800px`).toBeGreaterThan(300);
    // the first and the last column of the first team row are both on screen (or reachable in a scroll box)
    const cells = await page.locator(`${id} tr.team-row`).first().locator('td').evaluateAll(tds => tds.map(td => {
      const r = td.getBoundingClientRect();
      let scrollable = false;
      for (let p = td.parentElement; p; p = p.parentElement) if (['auto', 'scroll'].includes(getComputedStyle(p).overflowX) && p.scrollWidth > p.clientWidth) scrollable = true;
      return { left: r.left, right: r.right, scrollable };
    }));
    const last = cells[cells.length - 1];
    expect(last.right <= 801 || last.scrollable, `${id}: the last column ends at ${Math.round(last.right)}px, outside an 800px window`).toBe(true);
  }
});

test('at 1280px both tables fit in the window', async ({ page, request }) => {
  await openStandings(page, request, 1280);
  for (const id of ['#standings-east', '#standings-west']) {
    const box = await visibleBox(page, id);
    expect(box.left).toBeGreaterThanOrEqual(-1);
    expect(box.right).toBeLessThanOrEqual(1281);
  }
});

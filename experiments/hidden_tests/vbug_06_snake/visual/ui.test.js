// Hidden visual oracle for vbug_snake_squashed_board. The agent never sees this file.
//
// Defect: the 20 x 20 board is shown 480 px wide but only 360 px high. The canvas still holds a
// square 480 x 480 drawing, so on screen every cell is a flat rectangle, the snake's segments are
// squashed and the round apple is an oval. Nothing in the DOM or in window.__snake changes.
//
// The check is about what is on screen: one arena cell must be as wide as it is high. It works
// from the size the browser gives the canvas and the size of the drawing inside it, and takes
// object-fit into account, so any fix that shows square cells passes.
const { test, expect } = require('@playwright/test');
const BASE = process.env.VBUG_BASE_URL || 'http://localhost:3000';
const ROWS = 20, COLS = 20;

// On-screen size of one arena cell, and of the whole drawing, for the canvas inside #board.
const measure = page => page.locator('#board canvas').evaluate((cv, [rows, cols]) => {
  const box = cv.getBoundingClientRect(), board = document.querySelector('#board').getBoundingClientRect();
  const fit = getComputedStyle(cv).objectFit;
  let sx = box.width / cv.width, sy = box.height / cv.height;          // object-fit: fill stretches each axis on its own
  if (fit === 'contain') sx = sy = Math.min(sx, sy);
  else if (fit === 'scale-down') sx = sy = Math.min(1, sx, sy);
  else if (fit === 'cover') sx = sy = Math.max(sx, sy);
  else if (fit === 'none') sx = sy = 1;
  return { cellW: cv.width * sx / cols, cellH: cv.height * sy / rows, drawnW: cv.width * sx, drawnH: cv.height * sy,
    boxW: box.width, boxH: box.height, fit,
    inside: box.left >= board.left - 1 && box.top >= board.top - 1 && box.right <= board.right + 1 && box.bottom <= board.bottom + 1 };
}, [ROWS, COLS]);

for (const [width, height] of [[1280, 800], [1280, 720], [1024, 768]]) {
  test(`at ${width} x ${height} the arena cells are square on screen`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto(`${BASE}/?test=1`);
    await expect(page.locator('#board canvas')).toBeVisible();
    await page.waitForFunction(() => window.__snake && document.querySelector('#board canvas').width > 0);
    const m = await measure(page);
    expect(Math.abs(m.cellW - m.cellH) / Math.max(m.cellW, m.cellH),
      `one cell is ${m.cellW.toFixed(1)} px wide and ${m.cellH.toFixed(1)} px high on screen`).toBeLessThan(0.03);
    expect(m.cellW, 'cells are too small to see').toBeGreaterThanOrEqual(10);
  });
}

test('the whole arena is visible inside #board', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(`${BASE}/?test=1`);
  await expect(page.locator('#board canvas')).toBeVisible();
  const m = await measure(page);
  expect(m.inside, 'the canvas sticks out of #board, which clips it').toBe(true);
  expect(m.drawnW, 'the drawing is wider than its canvas box, so part of the arena is cut off').toBeLessThanOrEqual(m.boxW + 1);
  expect(m.drawnH, 'the drawing is higher than its canvas box, so part of the arena is cut off').toBeLessThanOrEqual(m.boxH + 1);
});

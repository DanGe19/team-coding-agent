// Hidden visual oracle for tetris_blank_board. The agent never sees this file.
//
// Defect (not planted, it is in the HW3 agent's own build): with ?test=1 the board canvas stays
// blank after Start and after reset(), while every provided test passes, because those tests read
// window.__tetris and only check that #board is visible.
//
// The checks look at the pixels of the board canvas: the cells the game says are occupied must be
// painted in a colour that differs from an empty cell. The arena is 12 rows x 24 columns drawn
// across the whole canvas, as the specification says, so the centre of cell [r, c] is at
// ((c + 0.5) / 24, (r + 0.5) / 12) of the canvas.
const { test, expect } = require('@playwright/test');
const BASE = process.env.VBUG_BASE_URL || 'http://localhost:3000';

const EMPTY = [[0, 6], [11, 17]];        // top and bottom rows: no piece or ghost can be there at the start
const dist = (a, b) => Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]);

// RGBA of the board canvas at the centre of each cell, or null if #board has no canvas.
const pixels = (page, cells) => page.evaluate(cells => {
  const cv = document.querySelector('#board canvas');
  if (!cv) return null;
  const ctx = cv.getContext('2d');
  if (!ctx) return null;
  return cells.map(([r, c]) => [...ctx.getImageData(Math.floor((c + 0.5) * cv.width / 24), Math.floor((r + 0.5) * cv.height / 12), 1, 1).data]);
}, cells);

// The cells in `filled` must be painted, and painted differently from the empty cells.
async function expectDrawn(page, filled, what) {
  await expect(async () => {
    const px = await pixels(page, [...EMPTY, ...filled]);
    expect(px, '#board has no 2D canvas').not.toBeNull();
    const [bg, bg2, ...cells] = px;
    expect(bg[3], 'the board canvas is blank: nothing has been drawn on it').toBe(255);
    expect(dist(bg, bg2), 'two empty cells of the board have different colours').toBeLessThan(12);
    for (const [i, p] of cells.entries())
      expect(dist(p, bg), `${what}: cell [${filled[i]}] is drawn like an empty cell`).toBeGreaterThanOrEqual(20);
  }).toPass({ timeout: 4000 });
}

test.beforeEach(async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(`${BASE}/?test=1`);
  await page.waitForFunction(() => window.__tetris && typeof window.__tetris.reset === 'function');
});

test('test mode: after Start the board shows the active piece', async ({ page }) => {
  await page.locator('#start-btn').click();
  const active = await page.evaluate(() => window.__tetris.getState().active.cells);
  expect(active).toHaveLength(4);
  await expectDrawn(page, active, 'active piece after Start');
});

test('test mode: after reset(seed) the board shows the active piece', async ({ page }) => {
  const active = await page.evaluate(() => { window.__tetris.reset(7); return window.__tetris.getState().active.cells; });
  await expectDrawn(page, active, 'active piece after reset(7)');
});

test('test mode: a dropped piece stays drawn where it landed', async ({ page }) => {
  const landed = await page.evaluate(() => {
    const t = window.__tetris;
    t.reset(7);
    const a = t.getState().active;                     // first piece: enters from the left
    const moved = t.hardDrop();
    const dir = a.side === 'right' ? -1 : 1;           // gravity is toward the centre wall
    return a.cells.map(([r, c]) => [r, c + dir * moved]);
  });
  await expectDrawn(page, landed, 'settled piece after a hard drop');
});

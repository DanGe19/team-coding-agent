// Hidden visual oracle for vbug_pixel_no_active_tool. The agent never sees this file.
//
// Defect: nothing on the page shows which tool and which colour are selected. The `active` class is
// still set (so the functional tests pass), but the selected button looks exactly like the others.
//
// Each check compares how one control is drawn when it is selected with how the same control is
// drawn when it is not. Any visible highlight passes: border, glow, outline, fill, text colour,
// weight, size, a ::before / ::after mark. The mouse is moved away and focus is dropped first, so
// hover and focus styles do not count as a highlight.
const { test, expect } = require('@playwright/test');
const BASE = process.env.VBUG_BASE_URL || 'http://localhost:3000';

// What is read from the browser for one element. `own` is false for swatches, whose fill is their
// palette colour whether selected or not.
const look = (page, selector, own = true) => page.locator(selector).evaluate((el, own) => {
  const s = getComputedStyle(el), b = getComputedStyle(el, '::before'), a = getComputedStyle(el, '::after');
  const outline = x => (x.outlineStyle === 'none' ? 'none' : [x.outlineStyle, x.outlineWidth, x.outlineColor, x.outlineOffset].join(' '));
  const border = x => ['Top', 'Right', 'Bottom', 'Left'].map(k => [x[`border${k}Style`], x[`border${k}Width`], x[`border${k}Color`]].join(' ')).join(' / ');
  const pseudo = x => (x.content === 'none' || x.content === 'normal' ? 'none' : [x.content, x.backgroundColor, x.color, border(x), x.opacity].join(' '));
  const box = el.getBoundingClientRect();
  return JSON.stringify({
    border: border(s), outline: outline(s), shadow: s.boxShadow, opacity: s.opacity, transform: s.transform, filter: s.filter,
    size: [Math.round(box.width), Math.round(box.height)], before: pseudo(b), after: pseudo(a),
    ...(own ? { fill: s.backgroundColor, image: s.backgroundImage, text: s.color, weight: s.fontWeight, decoration: s.textDecorationLine } : {}),
  });
}, own);

// Take the pointer off the controls, drop keyboard focus, and let any transition finish.
async function settle(page) {
  await page.mouse.move(2, 2);
  await page.evaluate(() => { if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur(); });
  await page.waitForTimeout(400);
}

test.beforeEach(async ({ page, request }) => {
  await request.post(`${BASE}/api/reset`);
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(BASE);
  await expect(page.locator('#palette .swatch')).toHaveCount(8);
  await settle(page);
});

test('the selected tool looks different from the same tool when it is not selected', async ({ page }) => {
  await expect(page.locator('#tool-paint')).toHaveClass(/active/);
  const paintOn = await look(page, '#tool-paint'), fillOff = await look(page, '#tool-fill');
  await page.locator('#tool-fill').click();
  await expect(page.locator('#tool-fill')).toHaveClass(/active/);
  await settle(page);
  const paintOff = await look(page, '#tool-paint'), fillOn = await look(page, '#tool-fill');
  expect(paintOn, 'Paint is drawn the same whether or not it is the selected tool').not.toBe(paintOff);
  expect(fillOn, 'Fill is drawn the same whether or not it is the selected tool').not.toBe(fillOff);
});

test('the selected colour swatch looks different from the same swatch when it is not selected', async ({ page }) => {
  await expect(page.locator('#palette .swatch[data-color="0"]')).toHaveClass(/active/);
  const s0 = '#palette .swatch[data-color="0"]', s3 = '#palette .swatch[data-color="3"]';
  const blackOn = await look(page, s0, false), orangeOff = await look(page, s3, false);
  await page.locator(s3).click();
  await expect(page.locator(s3)).toHaveClass(/active/);
  await settle(page);
  const blackOff = await look(page, s0, false), orangeOn = await look(page, s3, false);
  expect(blackOn, 'the black swatch is drawn the same whether or not it is selected').not.toBe(blackOff);
  expect(orangeOn, 'the orange swatch is drawn the same whether or not it is selected').not.toBe(orangeOff);
});

test('the eraser looks different when it is selected', async ({ page }) => {
  const eraserOff = await look(page, '#eraser');
  await page.locator('#eraser').click();
  await expect(page.locator('#eraser')).toHaveClass(/active/);
  await settle(page);
  expect(await look(page, '#eraser'), 'the eraser is drawn the same whether or not it is selected').not.toBe(eraserOff);
});

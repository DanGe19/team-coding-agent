// Hidden visual oracle for vbug_kanban_button_overlap. The agent never sees this file.
//
// Defect: the row of card buttons is positioned over the card title, so the title cannot be read
// and the buttons sit on top of the text.
//
// The check measures, for every card, whether any button's box intersects the title's text.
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

for (const width of [1280, 800]) {
  test(`card buttons do not cover the card title (${width}px)`, async ({ page, request }) => {
    await openBoard(page, request, width);
    const overlaps = await page.evaluate(() => {
      const out = [];
      for (const card of document.querySelectorAll('.card')) {
        const title = card.querySelector('.card-title');
        const range = document.createRange();
        range.selectNodeContents(title);
        const lines = [...range.getClientRects()];
        for (const button of card.querySelectorAll('button')) {
          const b = button.getBoundingClientRect();
          if (!b.width || !b.height) continue;
          for (const t of lines) {
            const w = Math.min(t.right, b.right) - Math.max(t.left, b.left);
            const h = Math.min(t.bottom, b.bottom) - Math.max(t.top, b.top);
            if (w > 2 && h > 2) { out.push(`"${title.textContent.slice(0, 30)}" is under the ${button.className} button`); break; }
          }
        }
      }
      return out;
    });
    expect(overlaps).toEqual([]);
  });

  test(`buttons and title stay inside their card (${width}px)`, async ({ page, request }) => {
    await openBoard(page, request, width);
    const outside = await page.evaluate(() => {
      const out = [];
      for (const card of document.querySelectorAll('.card')) {
        const c = card.getBoundingClientRect();
        for (const el of card.querySelectorAll('button, .card-title')) {
          const r = el.getBoundingClientRect();
          if (!r.width || !r.height) continue;
          if (r.left < c.left - 2 || r.right > c.right + 2 || r.top < c.top - 2 || r.bottom > c.bottom + 2)
            out.push(`${el.className} of card ${card.dataset.id} sticks out of the card`);
        }
      }
      return out;
    });
    expect(outside).toEqual([]);
  });
}

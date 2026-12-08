// Hidden visual oracle for vbug_chat_text_invisible. The agent never sees this file.
//
// Defect: the text of every message is drawn in the same colour as the card of another user's
// message (lavender on lavender), so the cards show a name and a time but no readable message.
//
// The check finds each message by its text and computes the contrast between the text colour and
// the background behind it, so it holds for any readable colour, not only the specified dark gray.
const { test, expect } = require('@playwright/test');
const BASE = process.env.VBUG_BASE_URL || 'http://localhost:3000';

const MESSAGES = [
  ['Tom', 'Hello everyone'],
  ['Jerry', "Does anyone have the notes from Monday's lecture?"],
  ['Jenny', 'I can share mine after lunch'],
];

async function openChat(page, request) {
  await request.delete(`${BASE}/api/messages`);
  for (const [username, text] of MESSAGES) await request.post(`${BASE}/api/message`, { data: { username, text } });
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(`${BASE}/`);
  await expect(page.getByText(MESSAGES[0][1], { exact: true })).toBeVisible();
  // cards fade in; measure only once every animation on the page has finished
  await page.evaluate(() => Promise.all(document.getAnimations().map(a => a.finished.catch(() => {}))));
}

const contrast = locator => locator.evaluate(el => {
  const nums = c => (String(c).match(/[\d.]+/g) || []).map(Number);
  const lum = ([r, g, b]) => {
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const style = getComputedStyle(el);
  const fg = nums(style.color);
  let bg = [255, 255, 255], opacity = 1;
  for (let n = el; n; n = n.parentElement) opacity *= Number(getComputedStyle(n).opacity);
  for (let n = el; n; n = n.parentElement) {
    const c = nums(getComputedStyle(n).backgroundColor);
    if (c.length >= 3 && (c.length < 4 || c[3] > 0.5)) { bg = c; break; }
  }
  const a = lum(fg), b = lum(bg);
  const alpha = (fg.length > 3 ? fg[3] : 1) * opacity;
  return { ratio: (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05), alpha, fontSize: parseFloat(style.fontSize),
           color: style.color, background: `rgb(${bg.slice(0, 3)})`, shown: style.visibility !== 'hidden' && style.display !== 'none' };
});

test("the text of every message can be read against its card", async ({ page, request }) => {
  await openChat(page, request);
  for (const [, text] of MESSAGES) {
    const c = await contrast(page.getByText(text, { exact: true }));
    expect(c.shown, `"${text}" is hidden`).toBe(true);
    expect(c.alpha, `"${text}" is transparent`).toBeGreaterThan(0.6);
    expect(c.fontSize, `"${text}" is too small to read`).toBeGreaterThan(9);
    expect(c.ratio, `"${text}" is ${c.color} on ${c.background}`).toBeGreaterThan(3);
  }
});

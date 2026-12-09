// Hidden visual oracle for vbug_park_legend_colors. The agent never sees this file.
//
// Defect: on the map the marker colours for short and long waits are the wrong way round
// (a long wait is drawn green, a short one red), against the legend under the map.
//
// The checks read the colour a person sees on each marker and compare it with the wait number
// printed inside it, so they hold for any palette as long as short = green and long = red.
const { test, expect } = require('@playwright/test');
const BASE = process.env.VBUG_BASE_URL || 'http://localhost:3000';

const ALL = ['mario-kart', 'yoshi', 'mine-cart', 'wing-gliders', 'dragon-rally', 'fyre-drill', 'stardust',
  'carousel', 'monsters', 'werewolf', 'ministry'];
const rgb = s => (String(s).match(/[\d.]+/g) || []).slice(0, 3).map(Number);
const dist = (a, b) => Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]);

// One ride in each wait band without using the random strategy:
// mario-kart long (64 min), yoshi medium (16 min), mine-cart short (3 min), every other ride closed.
async function seedBands(request) {
  const post = (path, data) => request.post(`${BASE}${path}`, { data });
  await post('/api/reset', { seed: 1, leaveProbability: 0 });
  for (const id of ALL) if (id !== 'mario-kart') await post(`/api/rides/${id}/status`, { status: 'closed' });
  await post('/api/guests', { count: 200, strategy: 'shortest' });
  await post('/api/tick', { n: 1 });                                  // 200 guests queue at mario-kart
  await post('/api/rides/yoshi/status', { status: 'open' });
  await post('/api/guests', { count: 96, strategy: 'shortest' });
  await post('/api/tick', { n: 1 });                                  // 96 guests queue at yoshi
  await post('/api/rides/mine-cart/status', { status: 'open' });
  await post('/api/guests', { count: 12, strategy: 'shortest' });
  await post('/api/tick', { n: 1 });                                  // 12 guests queue at mine-cart
  const state = await (await request.get(`${BASE}/api/state`)).json();
  const wait = Object.fromEntries(state.rides.map(r => [r.id, r.waitMinutes]));
  // the scenario itself: if these fail, the simulation changed, not the colours
  expect(wait['mario-kart']).toBeGreaterThanOrEqual(45);
  expect(wait['yoshi']).toBeGreaterThanOrEqual(15);
  expect(wait['yoshi']).toBeLessThan(45);
  expect(wait['mine-cart']).toBeLessThan(15);
  expect(wait['carousel']).toBeNull();
}

async function openMap(page) {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(`${BASE}/?test=1`);
  await page.locator('#btn-view').click();
  await expect(page.locator('#map .marker')).toHaveCount(11);
}

const markerColor = async (page, id) =>
  rgb(await page.locator(`#map .marker[data-ride="${id}"]`).evaluate(el => getComputedStyle(el).backgroundColor));

test.afterEach(async ({ request }) => { await request.post(`${BASE}/api/clock`, { data: { running: false } }); });

test('map markers: a short wait is green, a long wait is red, and the four states differ', async ({ page, request }) => {
  await seedBands(request);
  await openMap(page);
  const low = await markerColor(page, 'mine-cart');      // 3 min
  const mid = await markerColor(page, 'yoshi');          // 16 min
  const high = await markerColor(page, 'mario-kart');    // 64 min
  const closed = await markerColor(page, 'carousel');
  expect(low[1] - low[0], `a ${'<'} 15 min marker should look green, got rgb(${low})`).toBeGreaterThan(30);
  expect(high[0] - high[1], `a 45+ min marker should look red, got rgb(${high})`).toBeGreaterThan(30);
  const all = { low, mid, high, closed };
  const names = Object.keys(all);
  for (let i = 0; i < names.length; i++) for (let j = i + 1; j < names.length; j++)
    expect(dist(all[names[i]], all[names[j]]), `${names[i]} and ${names[j]} markers look the same`).toBeGreaterThan(40);
});

test('each marker has the colour the legend shows for its wait', async ({ page, request }) => {
  await seedBands(request);
  await openMap(page);
  // Legend entries: elements in the map view (not markers) that carry a wait-* class; the colour is on
  // the entry itself or on its ::before / ::after dot.
  const legend = await page.evaluate(() => {
    const visible = c => c && c !== 'transparent' && !/rgba\(.*,\s*0\)$/.test(c);
    const out = {};
    for (const band of ['low', 'mid', 'high', 'closed']) {
      const el = [...document.querySelectorAll(`#map .wait-${band}`)].find(e => !e.closest('.marker'));
      if (!el) continue;
      const colours = [getComputedStyle(el, '::before').backgroundColor, getComputedStyle(el, '::after').backgroundColor,
        getComputedStyle(el).backgroundColor].filter(visible);
      if (colours.length) out[band] = colours[0];
    }
    return out;
  });
  test.skip(Object.keys(legend).length < 4, 'the legend is built in a way this check does not read');
  const shown = { low: 'mine-cart', mid: 'yoshi', high: 'mario-kart', closed: 'carousel' };
  for (const [band, id] of Object.entries(shown)) {
    const marker = await markerColor(page, id);
    expect(dist(marker, rgb(legend[band])), `the ${band} marker is rgb(${marker}) but the legend shows ${legend[band]}`).toBeLessThan(40);
  }
});

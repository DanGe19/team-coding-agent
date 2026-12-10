// Hidden visual oracle for vbug_park_marker_stack. The agent never sees this file.
//
// Defect: the map markers are placed with left/top in pixels instead of percent, so all eleven
// pile up in the top-left corner of the map instead of sitting at their x/y position.
//
// The checks compare where each marker is drawn with the ride's x/y (0-100) from the API, and
// look for markers lying on top of each other. They hold for any marker size or map size.
const { test, expect } = require('@playwright/test');
const BASE = process.env.VBUG_BASE_URL || 'http://localhost:3000';

async function openMap(page, request, width) {
  await request.post(`${BASE}/api/reset`, { data: { seed: 1 } });
  await page.setViewportSize({ width, height: 800 });
  await page.goto(`${BASE}/?test=1`);
  await page.locator('#btn-view').click();
  await expect(page.locator('#map .marker')).toHaveCount(11);
  const state = await (await request.get(`${BASE}/api/state`)).json();
  const drawn = await page.evaluate(() => {
    const markers = [...document.querySelectorAll('#map .marker')];
    const b = markers[0].offsetParent.getBoundingClientRect();           // the positioned map box
    return {
      box: { left: b.left, top: b.top, width: b.width, height: b.height },
      markers: markers.map(m => {
        const r = m.getBoundingClientRect();
        return { id: m.dataset.ride, left: r.left, top: r.top, right: r.right, bottom: r.bottom };
      }),
    };
  });
  return { rides: state.rides, ...drawn };
}

test.afterEach(async ({ request }) => { await request.post(`${BASE}/api/clock`, { data: { running: false } }); });

for (const width of [1280, 800]) {
  test(`every marker is drawn at its ride's x/y position on the map (${width}px)`, async ({ page, request }) => {
    const { rides, box, markers } = await openMap(page, request, width);
    expect(box.width, 'the map box is too small to place markers on').toBeGreaterThan(300);
    for (const ride of rides) {
      const m = markers.find(k => k.id === ride.id);
      expect(m, `no marker for ${ride.id}`).toBeTruthy();
      // the point (x%, y%) of the map must lie on the marker (centre or corner anchoring both pass)
      const px = box.left + ride.x / 100 * box.width;
      const py = box.top + ride.y / 100 * box.height;
      const slack = 8;
      const on = px >= m.left - slack && px <= m.right + slack && py >= m.top - slack && py <= m.bottom + slack;
      expect(on, `${ride.id} (x ${ride.x}, y ${ride.y}) should be near (${Math.round(px)}, ${Math.round(py)}) `
        + `but is drawn at (${Math.round(m.left)}-${Math.round(m.right)}, ${Math.round(m.top)}-${Math.round(m.bottom)})`).toBe(true);
    }
  });

  test(`markers do not lie on top of each other (${width}px)`, async ({ page, request }) => {
    const { markers } = await openMap(page, request, width);
    for (let i = 0; i < markers.length; i++) for (let j = i + 1; j < markers.length; j++) {
      const a = markers[i], b = markers[j];
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      const shared = w > 0 && h > 0 ? w * h : 0;
      const smaller = Math.min((a.right - a.left) * (a.bottom - a.top), (b.right - b.left) * (b.bottom - b.top));
      expect(shared / smaller, `${a.id} and ${b.id} overlap`).toBeLessThan(0.25);
    }
  });
}

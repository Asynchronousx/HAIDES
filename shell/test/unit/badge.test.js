'use strict';
// How many sessions wait, on the app's icon (`badge.js`, `badge_sign.js`), over a made-up app and window on the three
// systems, and through `main.js`. Each test's first comment line says what it would catch. No real badge is ever made.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const zlib = require('node:zlib');                                           // a PNG's content
const badge = require('../../badge');                                        // under test
const sign = require('../../badge_sign');                                    // its drawing
const { FakeApp, fakeWindowClass } = require('./electron_fakes');            // Electron's
const { GOOD, rig, settle } = require('./main_rig');                         // the start over fakes

const nativeImage = { createFromBuffer: (png) => ({ png }) };                // a picture that keeps its bytes

/** A badge on `host`, with a window; what the app and the window were asked. */
function made(host) {
  const app = new FakeApp(), Window = fakeWindowClass([]), at = { win: new Window({}) };  // stand-ins
  const it = badge.create({ app, host, nativeImage, window: () => at.win });  // under test
  it.made(at.win);
  return { app, at, it, Window };
}

for (const host of [undefined, 'macos']) {                                   // the first host, the second
  test(`${host || 'the first host'}: the number itself, once for each change, gone at zero`, () => {
    // Catches: a call at every line; a number left at zero; a number that needs a window (the second host closes it).
    const { app, at, it } = made(host);
    at.win.destroy();                                                        // closed: the app still runs there
    for (const n of [0, 2, 2, 3, 0, 0]) it.tell(n);
    assert.deepEqual([app.badges, at.win.signs], [[2, 3, 0], []]);
  });
}

test('the third host: our sign on the button, with its words; taken away at zero; no number', () => {
  // Catches: a call that system has not; a sign that stays; one a screen reader cannot read.
  const { app, at, it } = made('windows');
  for (const n of [1, 1, 12, 0]) it.tell(n);
  assert.deepEqual(app.badges, []);
  assert.deepEqual(at.win.signs.map(([picture, words]) => [picture && picture.png.equals(sign.png(12)), words]),
    [[false, '1 session needs you'], [true, '12 sessions need you'], [null, '']]);
});

test('the third host: told before there is a window, or while its button is not there: put on when it shows', () => {
  // Catches: sessions that waited before the window came and are never said; an empty sign on every new window.
  const { at, it, Window } = made('windows');
  at.win.emit('show'); assert.deepEqual(at.win.signs, []);                   // nobody waits
  at.win = null; it.tell(2);                                                 // no window at all
  at.win = new Window({}); it.made(at.win);
  assert.deepEqual(at.win.signs.map(([, words]) => words), ['2 sessions need you']);
  at.win.emit('show'); assert.equal(at.win.signs.length, 2);                 // its button came later
});

test('a system that refuses is silent', () => {
  // Catches: an error out of the backend's own reading; a second try of the same number.
  let asked = 0;
  const refuses = () => { asked += 1; throw new Error('not here'); };
  for (const host of [undefined, 'windows']) {
    const win = { isDestroyed: () => false, setOverlayIcon: refuses };
    const it = badge.create({ app: { setBadgeCount: refuses }, host, nativeImage, window: () => win });
    it.tell(1); it.tell(1);
  }
  assert.equal(asked, 2);
});

test('the sign: 16 x 16, a PNG; 1 to 9 all different, and one for all above; its corners empty, its number on the disc', () => {
  // Catches: a picture that Windows cannot read; two numbers with one drawing; a square instead of a disc.
  const seen = new Set();
  for (let n = 1; n <= 9; n += 1) seen.add(sign.png(n).toString('hex'));
  assert.equal(seen.size, 9);
  assert.ok(sign.png(10).equals(sign.png(99)) && !seen.has(sign.png(10).toString('hex')));
  const png = sign.png(4), at = png.indexOf('IDAT');                         // its pixels' part
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20), png.subarray(1, 4).toString()], [16, 16, 'PNG']);
  const rows = zlib.inflateSync(png.subarray(at + 4, at + 4 + png.readUInt32BE(at - 4)));  // as a reader unpacks them
  assert.equal(rows.length, 16 * (16 * 4 + 1));
  const px = sign.pixels(8), dot = (x, y) => [...px.subarray((y * 16 + x) * 4, (y * 16 + x) * 4 + 4)];
  assert.deepEqual([dot(0, 0)[3], dot(15, 15)[3], dot(2, 8)], [0, 0, [0xe8, 0x98, 0x5c, 255]]);
  assert.deepEqual(dot(8, 3).slice(0, 3), [0x14, 0x14, 0x14]);               // the top of the 8
});

for (const host of [undefined, 'macos', 'windows']) {                        // the whole start
  test(`${host || 'the first host'}: the backend's line reaches the icon, and its end takes the number away`, async () => {
    // Catches: a module that nothing calls; a number left on the icon of an app whose backend is gone.
    const r = rig({ host });
    r.app.readyNow(); r.child.out(`ADDRESS ${GOOD}\nNEED_YOU 3\n`);
    await settle();
    r.child.end(1);
    const seen = host === 'windows' ? r.windows[0].signs.map(([, words]) => words) : r.app.badges;
    assert.deepEqual(seen.slice(0, 1).concat(seen.slice(-1)),
      host === 'windows' ? ['3 sessions need you', ''] : [3, 0]);
  });
}

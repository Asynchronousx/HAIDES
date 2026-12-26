'use strict';
// The start screen's picture (`ade/web/js/start_mist.js`, `start_gate.js`; the dog of `start_dog.js` is asked in
// `page_pixels.test.js`), asked in Node with no browser: one moment gives one picture, the gate leaves the card's lines free, it
// gives way in a small room, the mist stays away from what is read. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a script of the page

const ROOM = { cell: 4, size: 128, zoom: 1, side: 180, up: 112, down: 104 };  // a window of 1440 × 900 at zoom 100

/** @returns {Promise<{mist: object, gate: object}>} the two classic scripts' names */
async function art() {
  await pageModule('start_mist.js'); await pageModule('start_gate.js');      // in the page's order
  return { mist: globalThis.startMist, gate: globalThis.startGate };
}

const none = (cols, rows) => new Float32Array(cols * rows);                  // nothing is kept free

/** What a function puts down: `x,y` to its step. */
function drawn(draw) {
  const cells = new Map();
  draw((x, y, step) => cells.set(`${x},${y}`, step));
  return cells;
}

test('the gate stands round the card\'s lines at every zoom, whole on both sides', async () => {
  // Catches: a column across a line, a column with a stone missing, a left half that is not the right one's.
  const { gate } = await art();
  for (const [cell, zoom] of [[4, 1], [6, 1.4], [3, 0.8], [2, 1], [8, 2]]) {
    const of = gate.plan({ ...ROOM, cell, zoom, size: 128 * zoom, side: 300, up: 150, down: 300 });
    assert.ok(of.stands, `${cell} ${zoom}`);
    assert.ok(of.open * cell >= 208 * zoom, `${cell} ${zoom}`);              // the lines' own half, inside it
    const cells = new Map(gate.stones(of).map(([x, y, step]) => [`${x},${y}`, step]));
    for (let y = 3 - of.lift; y < of.foot; y++) for (let x = of.open; x < of.end; x++) assert.ok(cells.get(`${x},${y}`) > 0);
    for (const [key, step] of cells) {
      const [x, y] = key.split(',').map(Number);
      assert.equal(cells.get(`${-x},${y}`), step, key);                      // turned
      assert.ok(Math.abs(x) >= of.open - 1 || y <= 2 - of.lift || y >= of.foot, key);  // nothing in the opening
    }
  }
});

test('a low room lowers the gate; with too little room there is none', async () => {
  // Catches: a gate cut by the window's edge, by the list or by the key menu, or one over the top bar.
  const { gate } = await art();
  const low = gate.plan({ ...ROOM, up: 47, down: 85 });
  assert.ok(low.stands && low.lift < gate.plan(ROOM).lift && low.foot < 85);
  assert.ok(Math.min(...gate.stones(low).map(([, y]) => y)) > -47 + 9);      // under the top bar
  assert.equal(gate.plan({ ...ROOM, up: 40 }).stands, false);                // too low
  assert.equal(gate.plan({ ...ROOM, side: 55 }).stands, false);              // the list is too near
  assert.equal(gate.plan({ ...ROOM, side: 56 }).stands, true);               // the window as it comes, with its list
});

test('one moment is one picture: fires, flowers, boat and mist', async () => {
  // Catches: a chance of its own in a drawing, so that the picture jumps when the page takes over from the launch page.
  const { mist, gate } = await art();
  const of = gate.plan(ROOM), free = none(90, 60);
  const at = { cols: 90, rows: 60, ground: 40, t: 3.3, share: 1, mine: free, veil: free, thin: 0, hands: [] };
  const all = () => [drawn((put) => gate.fire(put, of.fire, of.rim, of.roof, 2.2, 1)), drawn((put) => gate.flowers(put, of, 180, () => true, 2.2, 1)),
    drawn((put) => gate.boat(put, of.foot, 180, 4000)), (() => { const out = new Uint8Array(5400); mist.fill(out, at); return out; })()];
  assert.deepEqual(all(), all());
  for (const one of all()) assert.ok([...one.values()].some((step) => step > 0));  // and there is something
  assert.ok(Math.max(...all()[3]) <= 3);                                     // the mist never takes a light's step
});

test('a fire that flares is higher; no flower before the list', async () => {
  // Catches: a press on a fire that changes nothing, flowers on the list's rows.
  const { gate } = await art();
  const of = gate.plan(ROOM), top = (lit) => Math.min(...[...drawn((put) => gate.fire(put, of.fire, of.rim, of.roof, 2, lit)).entries()]
    .filter(([, step]) => step >= 5).map(([key]) => Number(key.split(',')[1])));
  assert.ok(top(1.75) < top(1) - 4);
  const right = drawn((put) => gate.flowers(put, of, 180, (x) => x > 0, 2, 1));
  assert.ok(right.size > 0 && [...right.keys()].every((key) => Number(key.split(',')[0]) > 0));
});

test('the mist leaves what is read free, and comes back softly; mark and name from the first moment', async () => {
  // Catches: mist behind a word, or a cut edge round it; mist on the mark or the name until the card is there.
  const { mist } = await art();
  const room = { cols: 200, rows: 100 }, veil = mist.veils(room, [[80, 40, 120, 50, 10]]);
  const lies = (kept) => Array(300).fill(0).map((_, n) => {                  // many moments: what lies at each distance
    const out = new Uint8Array(20000);
    mist.fill(out, { ...room, ground: 45, t: n / 3, share: 1, hands: [], ...kept });
    return [0, 3, 6, 12].map((far) => [...Array(40).keys()].reduce((sum, i) => sum + out[(40 - far) * 200 + 80 + i], 0));
  }).reduce((sums, one) => sums.map((sum, i) => sum + one[i]));
  const card = lies({ mine: none(200, 100), veil, thin: 1 });                // the card's words, once they are there
  assert.equal(card[0], 0);                                                  // none at the word
  assert.ok(card[1] < card[2] && card[2] < card[3], String(card));           // more and more away from it
  assert.ok(lies({ mine: none(200, 100), veil, thin: 0 })[0] > 0);           // before that it drifts there
  assert.deepEqual(lies({ mine: veil, veil: none(200, 100), thin: 0 }), card);  // the mark and the name: never
});

test('a hand opens the mist, and what it opened closes', async () => {
  // Catches: a pointer that nothing answers, or a hole that stays.
  const { mist } = await art();
  const sum = (left) => { const out = new Uint8Array(6000);
    mist.fill(out, { cols: 100, rows: 60, ground: 30, t: 5, share: 1, mine: none(100, 60), veil: none(100, 60), thin: 0,
      hands: left ? [{ x: 50, y: 30, left }] : [] });
    let n = 0; for (let y = 24; y < 36; y++) for (let x = 44; x < 56; x++) n += out[y * 100 + x]; return n; };
  assert.ok(sum(0) > 60 && sum(1) === 0 && sum(0.3) > 0 && sum(0.3) < sum(0), `${sum(0)} ${sum(1)} ${sum(0.3)}`);
});

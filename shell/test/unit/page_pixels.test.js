'use strict';
// The start card's two drawings (`ade/web/js/pixel_art.js`) and the play between them (`ade/web/js/pixel_play.js`), asked
// in Node with no browser: each is whole, the ways begin and end exactly on them, the eyes tell the sessions that need
// the person. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page
const { LIT36, REST36 } = require('../../launch');                           // the mark's shapes, the page's numbers

const SHUT = [0, 1].flatMap((tail) => [0, 1].map((n) => ({ tail: tail + 1, look: [n, 1 - n, n], lift: [n, 1, 1 - n],
  shut: [n, 0, n] })));                                                      // four other ways it stands

/** @returns {Promise<object>} both modules' exports together */
async function both() {
  return { ...await pageModule('pixel_art.js'), ...await pageModule('pixel_play.js') };
}

/** @param {Map} drawing @returns {Array} its drawn cells and tones, in the cells' order */
function drawn(drawing) {
  return [...drawing].filter(([, tone]) => tone !== 'k').sort(([a], [b]) => a - b);
}

/** Whether a point of the mark's 36 units is in one of its shapes: 't', 'b' or null. */
function shapeAt(x, y) {
  const within = (r) => x >= r.x && x <= r.x + r.width && y >= r.y && y <= r.y + r.height;
  if (within(LIT36)) return 't';                                             // the lit square
  if (REST36.some(([name, attrs]) => name === 'rect' && within(attrs))) return 'b';  // the stem, the bar
  return x >= 24 && x <= 36 && y >= 22 && y <= 36 && !(x > 27 && x < 33 && y > 25 && y < 33) ? 'b' : null;  // the pane
}

test('both drawings are whole and inside the stage', async () => {
  // Catches: a row typed one character short or long (a part torn), a part put outside the stage, a head or a tail left out.
  const { HIGH, RESTING, WIDE, dog, mark, placeOf } = await both();
  for (const drawing of [mark(), ...[RESTING, ...SHUT].map((pose) => dog(pose, 1))]) {
    for (const [key, tone] of drawing) {
      const [x, y] = placeOf(key);
      assert.ok(x >= 0 && x < WIDE && y >= 0 && y < HIGH && 'bsltok'.includes(tone), `${x},${y} ${tone}`);
    }
  }
  const count = (drawing) => drawn(drawing).reduce((n, [, tone]) => ({ ...n, [tone]: (n[tone] || 0) + 1 }), {});
  assert.deepEqual(count(mark()), { b: 6 * 24 + 7 * 6 + 8 * 9 - 4 * 5, t: 8 * 9 });
  assert.equal(count(dog(RESTING, 0)).t, 16);                                // the lit square it wears
  const sizes = [0, 1, 2].map((tail) => drawn(dog({ ...RESTING, tail }, 0)).length);
  assert.deepEqual(sizes, Array(3).fill(sizes[0]));                          // its three tails are of one size
  const [xs, ys] = [0, 1].map((i) => drawn(dog(RESTING, 0)).map(([key]) => placeOf(key)[i]));
  assert.deepEqual([Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)], [1, 34, 2, 25]);
});

test("the mark's cells are its own drawing's shapes, within one cell", async () => {
  // Catches: a mark that changes its shape when the canvas takes the place of its drawing.
  const { HIGH, MIDDLE, WIDE, cell, mark } = await both();
  const cells = mark(), unit = (n, i) => 18 + (n + 0.5 - MIDDLE[i]) * 1.5;   // a cell's middle in the 36 units
  for (let y = 0; y < HIGH; y++) for (let x = 0; x < WIDE; x++) {
    const near = [-1.5, 0, 1.5].flatMap((dx) => [-1.5, 0, 1.5].map((dy) => shapeAt(unit(x, 0) + dx, unit(y, 1) + dy)));
    assert.ok(near.includes(cells.get(cell(x, y)) ?? null), `${x},${y}`);    // there, or one cell away
  }
  const at = [...cells.keys()].map((key) => [key % 64, key >> 6]);           // its centre: the stage's
  for (const i of [0, 1]) {
    const line = at.map((one) => one[i]);
    assert.equal((Math.min(...line) + Math.max(...line) + 1) / 2, MIDDLE[i]);
  }
});

test('every way begins on the one drawing and ends on the other', async () => {
  // Catches: a jump at either end; a cell nobody goes to; a lit pixel that turns grey; a way that leaves its two ends.
  const { RESTING, cell, dog, mark, stand, ways } = await both();
  for (const pose of [RESTING, ...SHUT]) {
    const moves = ways(mark(), dog(pose, 2));
    const all = (end) => [...new Map(moves.map((one) => [cell(one[end].x, one[end].y), one[end].tone]))].sort(([a], [b]) => a - b);
    assert.deepEqual(all('from'), drawn(mark()));                            // each cell, its tone
    assert.deepEqual(all('to'), drawn(dog(pose, 2)));
    assert.ok(moves.every((one) => (one.from.tone === 't') === (one.to.tone === 't')));  // teal goes to teal
    assert.ok(moves.every((one) => stand(one, 0).along === 0 && stand(one, 0).rise === 0));  // none has left
    assert.ok(moves.every((one) => stand(one, 1).along === 1 && stand(one, 1).rise === 0));  // all are there
  }
});

test('a way turned round goes on from where it stands', async () => {
  // Catches: pixels that jump when the pointer comes back while they are on their way home.
  const { WAY_MS, turned } = await both();
  for (const passed of [0, 100, 310, WAY_MS]) {
    const now = 5000, began = turned(now - passed, now);
    assert.equal((now - began) / WAY_MS, 1 - passed / WAY_MS);               // as far from the other end
  }
});

test('one, two and three sessions light the middle, the left and the right head', async () => {
  // Catches: eyes that tell another number than the title, a wrong head first, an eye lit for nobody.
  const { RESTING, dog, placeOf } = await both();
  const heads = (need) => ['left', 'middle', 'right'].filter((_, n) => [...dog(RESTING, need)].some(([key, tone]) => (
    tone === 'o' && Math.floor(placeOf(key)[0] / 12) === n)));               // each head has a third of the stage
  assert.deepEqual([0, 1, 2, 3, 9].map(heads), [[], ['middle'], ['left', 'middle'], ['left', 'middle', 'right'],
    ['left', 'middle', 'right']]);
  assert.ok(![...dog({ ...RESTING, shut: [1, 1, 1] }, 3).values()].includes('o'));  // shut for one look
});

test('the heads look at the pointer, lift to it, and wag with it there', async () => {
  // Catches: heads that look away from the pointer; a tail that never rests; eyes shut for more than one look.
  const { RESTING, next } = await both();
  const seen = { now: 125, pointer: null, happy: false, chance: () => 1 };   // no blink
  assert.deepEqual(next(RESTING, seen), RESTING);                            // nobody there: as it stands
  const to = (x, y, over = true) => next(RESTING, { ...seen, pointer: { x, y, over } });
  assert.deepEqual([to(2, 12).look, to(12, 12).look, to(35, 12).look], [[0, 0, 0], [1, 0, 0], [1, 1, 1]]);
  assert.deepEqual([to(2, 12).lift, to(2, 1).lift], [[0, 0, 0], [1, 1, 1]]);
  assert.deepEqual([to(2, 12).tail, to(2, 12, false).tail], [1, 0]);         // gone: still
  const pressed = [0, 125, 250].map((now) => next(RESTING, { ...seen, now, happy: true }).lift);
  assert.deepEqual(pressed, [[1, 0, 0], [0, 1, 0], [0, 0, 1]]);              // one head after the other
  const blinked = next(RESTING, { ...seen, chance: () => 0 });
  assert.deepEqual([blinked.shut, next(blinked, { ...seen, chance: () => 0 }).shut], [[1, 1, 1], [0, 0, 0]]);
});

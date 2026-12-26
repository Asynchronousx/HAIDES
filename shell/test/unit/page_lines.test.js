'use strict';
// The page's signs as thin lines (`ade/web/js/line_signs.js`, `ade/web/js/cerberus_lines.js`) and how they are laid on
// the screen's pixels (`ade/web/js/lines.js`), asked in Node with no browser: the two families hold the same signs,
// every straight line is sharp and inside its box at every zoom and on every screen, and a path is read as a browser
// reads it, whatever a coding CLI's file says. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page

const ICONS = [...Array(52).keys()].map((n) => n + 14);                      // an icon's side, in the screen's pixels: zoom 90 to 400
const SHARES = [1, 0.875, 0.75];                                             // a sign as an icon, a CLI's, a small one

/** @returns {Promise<object>} what is under test, together */
async function all() {
  const [lines, own, dog, signs] = await Promise.all(['lines.js', 'line_signs.js', 'cerberus_lines.js', 'signs.js']
    .map((name) => pageModule(name)));
  return { ...lines, ...own, ...dog, ...signs };
}

/** @param {number} icon its side @returns {number} how thick each line of the window is then (`js/cells` `weight`) */
const weightAt = (icon) => Math.max(1, Math.round(icon / 14));

/** Every sign at every size it can have: its name, its drawing, the box and the weight. */
function* sizes({ LINE_SIGNS, CERBERUS_LINES }) {
  for (const icon of ICONS) {
    const thick = weightAt(icon);
    for (const [name, drawing] of Object.entries(LINE_SIGNS)) {
      for (const share of SHARES) yield [name, drawing, Math.floor(icon * share), Math.floor(icon * share), thick];
    }
    yield ['lead', CERBERUS_LINES, Math.floor(icon * 1.7), icon, thick];     // as wide as lead.css has him
  }
}

test('each sign of the family is drawn both ways, and none is drawn twice', async () => {
  // Catches: a sign that stays in cells among the thin lines, or a drawing that no sign asks for; one copied for two.
  const { LINE_SIGNS, SIGNS, linesIn } = await all();
  assert.deepEqual(Object.keys(LINE_SIGNS).sort(), Object.keys(SIGNS).sort());
  const faces = Object.values(LINE_SIGNS).map((one) => JSON.stringify(linesIn(one, 22, 22, 2)));
  assert.equal(new Set(faces).size, faces.length);
});

test('every straight line is sharp, and whole inside its box, at every size', async () => {
  // Catches: a line between two pixels (a soft edge on both sides), a side pushed out of the box by the rounding.
  const signs = await all();
  let seen = 0;
  for (const [name, drawing, wide, high, thick] of sizes(signs)) {
    for (const { d } of signs.linesIn(drawing, wide, high, thick)) {
      let pen = null;
      for (const [letter, ...n] of signs.stepsOf(d)) {
        const at = n.slice(-2), said = `${name} ${wide}x${high} ${thick}: ${d}`;
        if (!at.length) continue;                                            // closed
        assert.ok(at.every(Number.isFinite), said);
        [wide, high].forEach((side, k) => assert.ok(at[k] >= thick / 2 && at[k] <= side - thick / 2, said));
        for (const k of letter === 'L' ? [0, 1] : []) {
          if (pen[k] !== at[k]) continue;                                    // not along this way
          assert.equal((at[k] + thick / 2) % 1, 0, said);                    // its edge is a pixel's edge
          seen += 1;
        }
        pen = at;
      }
    }
  }
  assert.ok(seen > 10000);                                                   // really read
});

test('the two sides of a drawing stay alike', async () => {
  // Catches: a robot, a person, a cross or Cerberus with one side a pixel wider than the other.
  const signs = await all();
  const alike = ['user', 'x', 'plus', 'clis', 'dots', 'chevron-down', 'lead'];
  for (const [name, drawing, wide, high, thick] of sizes(signs)) {
    if (!alike.includes(name)) continue;
    const reach = signs.linesIn(drawing, wide, high, thick).flatMap(({ d }) => {
      const out = [];
      let pen = [0, 0];
      for (const [, ...n] of signs.stepsOf(d)) if (n.length) { pen = n.slice(-2); out.push(pen[0]); }
      return out;
    });
    const middle = (Math.min(...reach) + Math.max(...reach)) / 2;            // of the ink
    const off = [...new Set(reach.map((x) => Math.round(Math.abs(x - middle) * 100)))].sort((a, b) => a - b);
    for (const one of off.filter(Boolean)) {
      const [left, right] = [-1, 1].map((way) => reach.some((x) => Math.abs((x - middle) * way * 100 - one) < 2));
      assert.ok(left && right, `${name} ${wide} ${one}`);
    }
  }
});

test('a path is read as a browser reads it', async () => {
  // Catches: packed numbers and flags taken for one, a small letter counted from the corner, a smooth curve's handle lost.
  const { stepsOf } = await all();
  assert.deepEqual(stepsOf('M5 5h4v-2l1 1z'), [['M', 5, 5], ['L', 9, 5], ['L', 9, 3], ['L', 10, 4], ['Z']]);
  assert.deepEqual(stepsOf('m1 1 2 2'), [['M', 1, 1], ['L', 3, 3]]);         // more places after a move are lines
  assert.deepEqual(stepsOf('M.5-.5a1 1 0 012 1'), [['M', 0.5, -0.5], ['A', 1, 1, 0, 0, 1, 2.5, 0.5]]);
  assert.deepEqual(stepsOf('M0 0c0 1 1 2 2 2s2-1 2-2'),
    [['M', 0, 0], ['C', 0, 1, 1, 2, 2, 2], ['C', 3, 2, 4, 1, 4, 0]]);
  assert.deepEqual(stepsOf('M0 0q1 1 2 0t2 0'), [['M', 0, 0], ['Q', 1, 1, 2, 0], ['Q', 3, -1, 4, 0]]);
  assert.deepEqual(stepsOf('M1e1 2'), [['M', 10, 2]]);
});

test('whatever a file says draws its beginning, or nothing', async () => {
  // Catches: a page that stops drawing its list for one CLI's file; a number that is none on the page.
  const { linesIn, stepsOf } = await all();
  assert.deepEqual([stepsOf('M'), stepsOf('M5'), stepsOf('M5 5L6'), stepsOf('M5 5A1 1')],
    [[], [], [['M', 5, 5]], [['M', 5, 5]]]);
  for (const d of ['M', 'MZ', 'M5 5Z A1 1 0 0 1 6 6', 'M-900 5H900', 'M5 5a0 0 0 0 1 0 0', 'M5 5C']) {
    for (const { d: drawn } of linesIn({ grid: 14, parts: [['path', { d }]] }, 14, 14, 1)) assert.ok(!drawn.includes('NaN'), d);
  }
});

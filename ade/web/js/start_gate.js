// What stands on the start screen round the mark and the name: a gate with whole columns, a fire on each end of its
// roof, asphodel at its feet, and Charon's boat, which crosses behind it once when it is called. The gate is measured
// from the room there is (`plan`): its opening is wider than the card's lines, so that no line ever stands across a
// column; it gets lower in a low window, and with too little room there is none. All in cells from the mark's centre, a
// step for each: 1 to 4 flat steps of petrol, 5 and 6 a light. Every function is one of the clock.
// A classic script with one name, `startGate`: see js/start_mist.
"use strict";
{
const { chance } = globalThis.startMist;                             // the same one for the same place
const COLUMN = 208, LINES = 210;                                     // half the card's lines, and how far under the mark they go, px at zoom 100
const SHAFT = [2, 1, 2, 3];                                          // a column across, its fluting, its outer edge the lightest
const BEAM = 6;                                                      // the beam over them, rows
const LIFT = { most: 28, least: 17 }, GABLE = { most: 17, least: 7 };  // the beam over the mark's centre; the gable over it
const OVER = 11;                                                     // the window's own line over the gate, rows
const FLAME = { high: 18, wide: 5.6 };                               // a flame, and half its width
const FLARE_MS = 1100;                                               // after a press on it
const BOAT_MS = 11000;                                               // from one side to the other
const BOAT = `.........................p... ................hhh.....p.... ...............hhhhh...p.... ...............l.lhh..p.....
  ...............hhhhh.p...... ..............hhhhhhp....... 5............hhhhhhp........ b............hhhhhphh.......b
  bb..5..5.....hhhhphhh......bb .bb.55.55...hhhhphhhh....bbb .bbb55.55...hhhphhhhh...bbb. ..bbbbbbbbbbbbbbbbbbbbbbbbb..
  ...bbbbbbbbbbbbbbbbbbbbbbb... .....bbbbbbbbbbbbbbbbbbb.....`.split(/\s+/);  // to the left; its lantern before it
const BOAT_IS = { h: 4, b: 5, p: 4, l: 6, 5: 6 };                    // the ferryman, the hull, the pole, his eyes, a light
const FLOWER = [".4.4.", "44644", ".444.", "4.3.4"];                 // asphodel: petals round a light
const BUD = ["4.4", "363", ".3."];                                   // and a small one
const PALM = ["3..", "3.3", "33.", "3.."];                           // the leaves on the gable's top, their right half
const GEM = ["3..", ".4.", "..4", "6..4", "..4", ".4.", "3.."];         // and what it holds: a light, set

/**
 * The gate for the room there is.
 * @param {object} room in cells but for its first three
 * @param {number} room.cell a cell, px
 * @param {number} room.size the mark's box, px
 * @param {number} room.zoom the page's zoom, 1 at 100 %: the mark gives way in a low window, the lines do not
 * @param {number} room.side how far it may reach to each side of the mark's centre
 * @param {number} room.up the rows over that centre
 * @param {number} room.down and under it, down to the key menu
 * @returns {object} `foot`, the ground's row; `stands`, whether there is a gate; `open`, half its opening; `end`, where its
 *   beam ends; `lift`, the beam's row; `gable`, its height; `whole`, whether its step goes across, under the lines; `fire`, a
 *   fire's middle, `rim`, its bowl's row, and `roof`, what it stands on
 */
function plan({ cell, size, zoom, side, up, down }) {
  const open = Math.ceil(COLUMN * zoom / cell), lines = Math.ceil((LINES * zoom + size / 2) / cell), end = open + SHAFT.length;
  const foot = Math.min(lines + 14, down - 6), high = up - OVER - BEAM - 4;  // for the opening and the gable
  const gable = Math.max(GABLE.least, Math.min(GABLE.most, high - LIFT.least));  // the opening gives way first
  const lift = Math.min(LIFT.most, high - gable), roof = -lift - BEAM;
  return { foot, open, end, lift, gable, roof, whole: foot > lines + 2, fire: end - 6, rim: roof - 5,
    stands: lift >= LIFT.least && side >= end && foot > LIFT.least };
}

/**
 * Put a small drawing down.
 * @param {function(number, number, number): void} put one cell: column, row, step
 * @param {string[]} rows the drawing
 * @param {number} x its left column
 * @param {number} y its top row
 * @param {object} [is] a character's step; left out: the character itself
 */
function stamp(put, rows, x, y, is = {}) {
  rows.forEach((row, j) => { for (let i = 0; i < row.length; i++) if (row[i] !== ".") put(x + i, y + j, is[row[i]] || +row[i]); });
}

/**
 * The gate's own cells, which never move once they stand: its right half, and the left one, turned.
 * @param {object} of `plan`'s
 * @returns {number[][]} column, row, step of each
 */
function stones(of) {
  const cells = new Map(), { open, end, lift, gable, foot, roof } = of;
  const at = (x, y, step) => { for (const side of x ? [x, -x] : [0]) cells.set(`${side},${y}`, [side, y, step]); };
  for (let y = 3 - lift; y < foot; y++) SHAFT.forEach((step, i) => at(open + i, y, step));  // a column, whole
  for (let x = open - 1; x <= end; x++) {                            // its head and its base
    at(x, 1 - lift, 3); if (x >= open && x < end) { at(x, 2 - lift, 2); at(x, foot - 2, 2); }
    at(x, foot - 1, 3);
  }
  for (let x = 0; x <= end; x++) {                                   // the beam: an edge, a band in threes, an edge
    at(x, -lift, 2); at(x, roof, 3);
    for (let y = roof + 1; y < -lift; y++) at(x, y, y > roof + 1 && y < -lift - 1 && x % 9 < 4 && x % 9 !== 2 ? 2 : 1);
  }
  for (let x = 0; x <= end; x++) {                                   // the gable's two slopes, open between them
    const top = roof - Math.round(gable * (1 - x / (end + 1)));
    at(x, top, 3); if (top + 1 < roof) at(x, top + 1, 2);
  }
  stamp(at, PALM, 0, roof - gable - 3);                              // leaves on its top
  if (gable > 12) stamp(at, GEM, 0, roof - 9);                      // room for it in the middle
  for (let j = 0; j < 4; j++) {                                      // the steps under it, each wider than the last
    for (let x = of.whole ? 0 : open - 2; x <= end; x++) at(x, foot + j, j % 2 ? 1 : 3 - (j >> 1));
  }
  return [...cells.values()];
}

/**
 * One fire: its bowl on its legs, its light in the air, its flame and the sparks over it.
 * @param {function(number, number, number): void} put one cell, from the mark's centre
 * @param {number} x the bowl's middle
 * @param {number} rim its row
 * @param {number} foot the row it stands on
 * @param {number} t the clock, s
 * @param {number} lit how much of it burns, 0 to 1; over 1 it flares
 */
function fire(put, x, rim, foot, t, lit) {
  const own = x > 0 ? 0 : 7;                                         // each fire has a play of its own
  for (let y = rim + 3; y < foot; y++) {                             // its legs
    const wide = Math.round((y - rim) / 5);
    put(x, y, 2); put(x - wide, y, 3); put(x + wide, y, 3);
  }
  for (let i = -6; i <= 6; i++) {                                    // the bowl
    put(x + i, rim, 4); if (Math.abs(i) < 6) put(x + i, rim + 1, 3); if (Math.abs(i) < 4) put(x + i, rim + 2, 3);
  }
  const high = FLAME.high * lit * (0.86 + 0.14 * Math.sin(t * 5.1 + own) + 0.1 * Math.sin(t * 8.3 + own * 2));
  for (let j = 0; j < high; j++) {                                   // the flame, from its foot to its tip
    const part = j / high, lean = Math.sin(t * 3.3 + own - j * 0.42) * part * 2.1;
    const wide = FLAME.wide * Math.min(1.25, 0.5 + lit / 2) * Math.sin(Math.PI * Math.min(1, 0.3 + part * 0.7)) ** 0.8;
    for (let i = Math.ceil(-wide); i <= wide; i++) {
      const off = Math.abs(i) / Math.max(1, wide);                   // from its middle
      put(x + i + Math.round(lean), rim - 1 - j, off < 0.62 - part && part > 0.06 ? 6 : off < 0.92 - part * 0.6 ? 5 : 4);
    }
  }
  for (let n = 0; n < 3 + (lit > 1) * 5; n++) {                      // sparks, each on its own way up
    const life = (t * (0.55 + n * 0.07) + chance(n, own)) % 1, turn = Math.floor(t * (0.55 + n * 0.07) + chance(n, own));
    if (lit > 0.9 && life > 0.35) {
      put(Math.round(x + (chance(turn, n + own) - 0.5) * 9 + Math.sin(t * 2 + n) * 1.5), Math.round(rim - 4 - life * 20 * lit), life < 0.7 ? 4 : 3);
    }
  }
}

/** The light of a fire on what is round it: the ground's cells alone, fewer the farther. */
function glow(put, x, y, lit) {
  const wide = 23 * Math.min(1.35, lit);                             // how far it reaches
  for (let j = Math.ceil(-wide); j <= wide; j++) for (let i = Math.ceil(-wide); i <= wide; i++) {
    const far = Math.hypot(i, j) / wide;
    if (far < 1 && (i + j) % 2 === 0) put(x + i, y + j, far < 0.55 ? 2 : far < 0.8 || i % 2 === 0 ? 1 : 0);  // an even grain
  }
}

/**
 * The asphodel on both sides, in a slow wind: tall by the gate, lower and fewer away from it.
 * @param {function(number, number, number): void} put one cell
 * @param {object} of `plan`'s
 * @param {number} side the room's cells to each side
 * @param {function(number, number): boolean} free whether something may stand there: none before the list
 * @param {number} t the mist's time, s: they stand still with it
 * @param {number} grown how much of them is out of the ground, 0 to 1
 */
function flowers(put, of, side, free, t, grown) {
  if (grown <= 0) return;                                            // none yet
  const from = of.end + 5;                                            // beside the steps
  for (const way of [-1, 1]) for (let n = 0; from + n * 4 < side + 6; n++) {
    const x = Math.round(from + n * 4 + chance(n, way) * 3), far = (x - from) / 110;  // away from the gate
    if (chance(n, way + 30) < far * 1.1 - 0.05 || !free(way * x, of.foot - 6)) continue;   // none before the list
    const tall = Math.round((5 + chance(n, way + 9) * 14) * (1 - far * 0.4) * grown), foot = of.foot + 4 - Math.round(chance(n, way + 5) * 4);
    const lean = Math.sin(t * 1.1 + n * 1.7 + way) * 1.4;            // the wind
    for (let j = 0; j < tall; j++) put(way * x + Math.round(lean * j / tall), foot - j, 3);
    for (const [i, j] of [[-1, 0], [-2, 1], [-2, 2], [1, 1], [2, 2], [2, 3]]) put(way * x + i, foot - j, 2);  // its leaves
    if (tall > 9) stamp(put, FLOWER, way * x - 2 + Math.round(lean), foot - tall - 3);
    else stamp(put, BUD, way * x - 1 + Math.round(lean), foot - tall - 2);
  }
}

/**
 * The boat on its way behind the gate, from the right to the left.
 * @param {function(number, number, number): void} put one cell
 * @param {number} foot the ground's row
 * @param {number} side the room's cells to each side
 * @param {number} ms since it was called
 */
function boat(put, foot, side, ms) {
  const t = ms / 1000, x = Math.round(side + 2 - ms / BOAT_MS * (2 * side + BOAT[0].length + 4)), dip = Math.floor(t * 1.4) % 2;
  stamp(put, BOAT, x, foot - BOAT.length + 1 + dip, BOAT_IS);        // it rides one cell up and down
  for (let j = -8; j <= 8; j++) for (let i = -8; i <= 8; i++) {      // its lantern's light before it
    if ((i + j) % 2 === 0 && Math.hypot(i, j) < 8 && (i < -1 || j < -2)) put(x + i, foot - 5 + j + dip, Math.hypot(i, j) < 5 ? 3 : 2);
  }
  for (let j = 0; j < 3; j++) for (let i = -4 - j * 3; i < 44 + j * 6; i++) {  // the water it draws with it
    if (chance((i + x + Math.floor(t * 9)) >> 2, j + foot) < 0.4) put(x + i, foot + 1 + j + dip, 3 - (j > 0));
  }
}

globalThis.startGate = { BOAT_MS, FLAME, FLARE_MS, boat, fire, flowers, glow, plan, stones };  // the one name
}

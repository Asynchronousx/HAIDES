// The light mist of the start screen: patches of cells that drift slowly to the left and lie the thicker the nearer the
// ground, over the whole window. It thins out near what is read (`veils`: a share for each cell), parts where a hand is and
// closes behind it, and a press sends one ring through it. The same moment gives the same cells, so that the launch page
// (`shell/launch.js`) and the page draw one mist and nothing jumps when one takes the other's place.
// A classic script with one name, `startMist`: the launch page carries this file whole (`shell/launch.js`), and the
// page has it before its first paint, long before a module.
"use strict";
{
const HAND = 18;                                                     // how far a hand parts it, in cells
const FADE_MS = 900;                                                 // how long it stays open behind the hand
const RING_MS = 750;                                                 // a press's ring
const FAR = 70;                                                      // and how far it goes
const ORDER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];  // which cell of four by four is lit first: an even grain

/** @returns {number} 0 to 1, always the same for the same two numbers */
function chance(x, y) {
  let n = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263);  // two large primes
  n = Math.imul(n ^ (n >>> 13), 1274126177);                         // stirred
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;                      // of 32 bits
}

/**
 * One row of soft noise, added to what a line holds: 0 to 1 at each place, times its weight.
 * @param {Float32Array} line one number a place
 * @param {number} from the first place's column in the noise
 * @param {number} step from one place to the next
 * @param {number} y the noise's row
 * @param {number} weight how much of it
 */
function along(line, from, step, y, weight) {
  const j = Math.floor(y), v = y - j, b = v * v * (3 - 2 * v);       // between which two rows, slow at both ends
  const at = (i) => chance(i, j) * (1 - b) + chance(i, j + 1) * b;   // a whole number's own value there
  let i = Math.floor(from), one = at(i), two = at(i + 1);            // the two whole numbers it is between
  for (let n = 0; n < line.length; n++) {
    const x = from + n * step;
    if (x >= i + 1) { i = Math.floor(x); one = at(i); two = at(i + 1); }  // past the second one
    const u = x - i;
    line[n] += (one + (two - one) * u * u * (3 - 2 * u)) * weight;   // soft between them
  }
}

/**
 * How much each cell of the room is kept free for what is read there: whole in a box, none some cells away, here nearer and
 * there farther, so that the mist ends in wisps and never along the box.
 * @param {{cols: number, rows: number}} room its cells
 * @param {number[][]} boxes left, top, right, bottom of each, in the room's cells, and over how many cells it comes back, about
 * @returns {Float32Array} a share for each cell, row after row
 */
function veils({ cols, rows }, boxes) {
  const all = new Float32Array(cols * rows), uneven = new Float32Array(cols * rows).fill(0.55);  // free of nothing; the reach
  for (let j = 0; j < rows; j++) along(uneven.subarray(j * cols, (j + 1) * cols), 7, 0.11, j * 0.17 + 91, 1.3);  // a hand of cells a wisp
  for (const [left, top, right, bottom, soft] of boxes) {            // around each box
    const from = Math.max(0, Math.floor(left - soft * 1.85)), to = Math.min(cols, Math.ceil(right + soft * 1.85));
    for (let j = Math.max(0, Math.floor(top - soft * 1.85)); j < Math.min(rows, Math.ceil(bottom + soft * 1.85)); j++) {
      const dy = Math.max(top - j, j + 1 - bottom, 0);               // how far over it, or under it
      for (let i = from; i < to; i++) {
        const at = j * cols + i, far = Math.hypot(Math.max(left - i, i + 1 - right, 0), dy);  // from its nearest edge
        const share = 1 - far / (soft * uneven[at]);
        if (share > all[at]) all[at] = share;                        // the nearest box counts
      }
    }
  }
  return all;
}

/** What the hands do to the mist at a cell: under nought it parts, over nought it is thicker, at the edge of the parting. */
function stirred(hands, x, y) {
  let most = 0;                                                      // no hand near
  for (const { x: hx, y: hy, left, press } of hands) {
    const far = Math.hypot(x - hx, (y - hy) * 1.25);                 // a parting a little wider than high
    if (press) {
      const off = Math.abs(far - (1 - left) * FAR);                  // from the ring's line
      if (off < 5) most += (1 - off / 5) * left * 0.75;
    } else if (far < HAND) most -= (1 - far / HAND) * left * 1.5;    // open
    else if (far < HAND + 8) most += (1 - (far - HAND) / 8) * left * 0.3;  // what it pushed away
  }
  return most;
}

/**
 * The mist of one moment, over the cells as they are.
 * @param {Uint8Array} out a step for each cell: 0 the ground, 1 to 3 the mist; only a cell of the ground is changed
 * @param {object} at what is drawn
 * @param {number} at.cols the room's cells across
 * @param {number} at.rows and down
 * @param {number} at.ground the ground's row
 * @param {number} at.t the mist's own time, s: it stands still when this does
 * @param {number} at.share how much of it is there, 0 to 1
 * @param {Float32Array} at.mine as `veils` gave it: the mark and the name, free from the first moment on
 * @param {Float32Array} at.veil the same with all that is read there
 * @param {number} at.thin how much of that counts, 0 to 1
 * @param {{x: number, y: number, left: number, press?: boolean}[]} at.hands where hands were, in the room's cells, and what is
 *   left of each, 0 to 1
 */
function fill(out, { cols, rows, ground, t, share, mine, veil, thin, hands }) {
  const line = new Float32Array(Math.ceil(cols / 4));                // one measure for four by two
  for (let j = 0; j < rows; j += 2) {
    const low = (j - ground + 6) / 26, bank = 0.42 * Math.exp(-low * low);  // thicker along the ground
    line.fill(0);
    along(line, t * 0.21 - cols * 0.0095, 0.076, j * 0.062 + 33, 0.62);  // wide patches, slow ones
    along(line, t * 0.36 - cols * 0.026, 0.208, j * 0.13 - 14.7 + t * 0.05, 0.38);  // and smaller, quicker ones
    for (let n = 0; n < line.length; n++) {
      const thick = Math.min(0.85, (line[n] - 0.47) * 2.1 + bank);   // under nought: the ground shows
      const is = (thick + (hands.length ? stirred(hands, n * 4 + 2, j + 1) : 0)) * share;
      if (is > 0) lay(out, cols, rows, n * 4, j, is, (at) => Math.max(mine[at], veil[at] * thin));
    }
  }
}

/** Four cells by two of the mist, `is` thick, thinner near a word (`near`); the cells that hold something stay. */
function lay(out, cols, rows, i, j, is, near) {
  for (let v = j; v < j + 2 && v < rows; v++) for (let u = i; u < i + 4 && u < cols; u++) {
    const at = v * cols + u;
    if (out[at]) continue;                                           // the gate stands there
    const own = is - near(at) * 1.1;                                 // none at a word
    const step = Math.floor(own * 3 + (ORDER[(v & 3) * 4 + (u & 3)] - 11) / 16);  // an even grain between two steps
    if (step > 0) out[at] = Math.min(3, step);
  }
}

globalThis.startMist = { FADE_MS, RING_MS, chance, fill, veils };  // the one name
}

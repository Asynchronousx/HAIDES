'use strict';
/**
 * The sign over the taskbar's button on the third host: a disc in the orange of «needs you» with the number in it, 1 to
 * 9, then «9+». Drawn here, dot by dot, 16 × 16 (the size Electron's documentation gives for it), and given as a PNG.
 * The number is near black: the taskbar may be light or dark, and the disc is the ground it is read on. Nothing of
 * Electron here.
 */
const zlib = require('node:zlib');                                           // a PNG's packing and its check sums

const SIZE = 16;                                                             // the overlay's side, in pixels
const DISC = [0xe8, 0x98, 0x5c];                                             // `--orange` of the page's first palette
const INK = [0x14, 0x14, 0x14];                                              // the number
const STEPS = 8;                                                             // looks along a pixel's side, for the edge
const MAGIC = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);  // how a PNG begins
const TALL = {                                                               // one digit alone: 6 × 10, strokes of two
  1: ['..##..', '.###..', '####..', '..##..', '..##..', '..##..', '..##..', '..##..', '######', '######'],
  2: ['.####.', '######', '##..##', '....##', '...##.', '..##..', '.##...', '##....', '######', '######'],
  3: ['.####.', '######', '##..##', '....##', '..###.', '..###.', '....##', '##..##', '######', '.####.'],
  4: ['...##.', '..###.', '..###.', '.####.', '.#.##.', '##.##.', '######', '######', '...##.', '...##.'],
  5: ['######', '######', '##....', '#####.', '######', '....##', '....##', '##..##', '######', '.####.'],
  6: ['.####.', '######', '##....', '##....', '#####.', '######', '##..##', '##..##', '######', '.####.'],
  7: ['######', '######', '....##', '....##', '...##.', '...##.', '..##..', '..##..', '.##...', '.##...'],
  8: ['.####.', '######', '##..##', '##..##', '.####.', '######', '##..##', '##..##', '######', '.####.'],
  9: ['.####.', '######', '##..##', '##..##', '######', '.#####', '....##', '....##', '######', '.####.'],
};
const MORE = [                                                               // «9+»: 12 × 8
  '.####.......', '##..##......', '##..##...#..', '##..##...#..', '.#####.#####', '....##...#..', '...##....#..', '.###........',
];

/** @param {number} n one or more @returns {string[]} the rows of dots that say it */
function glyph(n) {
  return n > 9 ? MORE : TALL[n];                                             // more than nine is not counted out
}

/** @param {number} x @param {number} y a pixel @returns {number} how much of it the disc covers, 0 to 1 */
function covered(x, y) {
  let inside = 0;                                                            // looks that fall in the disc
  for (let i = 0; i < STEPS * STEPS; i += 1) {                               // evenly over the pixel
    const dx = x + ((i % STEPS) + 0.5) / STEPS - SIZE / 2, dy = y + (Math.floor(i / STEPS) + 0.5) / STEPS - SIZE / 2;
    if (dx * dx + dy * dy <= (SIZE / 2) ** 2) inside += 1;                   // as wide as the picture
  }
  return inside / STEPS ** 2;                                                // the edge is smooth
}

/** @param {number} n one or more @returns {Buffer} the picture's pixels, four bytes each: red, green, blue, cover */
function pixels(n) {
  const rows = glyph(n), out = Buffer.alloc(SIZE * SIZE * 4);                // the number's dots; nothing drawn yet
  const left = (SIZE - rows[0].length) / 2, top = (SIZE - rows.length) / 2;  // in the middle
  for (let i = 0; i < SIZE * SIZE; i += 1) {                                 // each pixel
    const x = i % SIZE, y = Math.floor(i / SIZE);                            // where it is
    const ink = (rows[y - top] || '')[x - left] === '#';                     // a dot of the number
    out.set([...(ink ? INK : DISC), Math.round(covered(x, y) * 255)], i * 4);  // on the disc
  }
  return out;                                                                // row by row, from the top
}

/** @param {string} name four letters @param {Buffer} data its content @returns {Buffer} one part of a PNG */
function part(name, data) {
  const body = Buffer.concat([Buffer.from(name, 'latin1'), data]);           // what the check sum is of
  const length = Buffer.alloc(4), sum = Buffer.alloc(4);                     // before it; after it
  length.writeUInt32BE(data.length);                                         // the content's alone
  sum.writeUInt32BE(zlib.crc32(body));                                       // the name's too
  return Buffer.concat([length, body, sum]);                                 // whole
}

/** @param {number} n how many sessions need the person, one or more @returns {Buffer} the sign, a PNG */
function png(n) {
  const raw = pixels(n), head = Buffer.alloc(13), lines = [];                // the pixels; what they are; the rows
  head.writeUInt32BE(SIZE, 0); head.writeUInt32BE(SIZE, 4);                  // its size
  head.set([8, 6], 8);                                                       // eight bits each; colour with its cover
  for (let y = 0; y < SIZE; y += 1) lines.push(Buffer.from([0]), raw.subarray(y * SIZE * 4, (y + 1) * SIZE * 4));
                                                                             // each row as it is, unfiltered
  return Buffer.concat([MAGIC, part('IHDR', head), part('IDAT', zlib.deflateSync(Buffer.concat(lines))),
    part('IEND', Buffer.alloc(0))]);                                         // the whole file
}

module.exports = { SIZE, pixels, png };                                      // for badge.js and the checks

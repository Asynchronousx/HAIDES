'use strict';
/**
 * The window's frames across the swap from the launch page to the page, for the launch's checks (`entry.js`'s mode
 * `swap`, `run.js`'s `swapRun`): every frame Electron presents for the window's contents (`beginFrameSubscription`;
 * with `E2E_FRAMES_HOW=poll`, `capturePage` in a loop instead), each kept at a quarter of its size with the time it
 * came, from a few frames before the page's navigation started until the recorder is stopped. A frame holds the mark at
 * a place when the middle of its stem is a grey far from the ground and the middle of its lit square a teal (read in
 * either byte order: green high, red and blue apart), at the launch page's place or at the card's, both read after the
 * run. Nothing here judges: `run.js` does, from the summary. With `E2E_FRAMES_DIR` (a picture run), four frames are
 * written there in full: the launch page's last, the page's first, the first without the mark (when one is), the last.
 */
const fs = require('node:fs');                                               // the pictures
const path = require('node:path');                                           // their names

const SCALE = 4;                                                             // each frame kept at a quarter of its size
const BEFORE = 6;                                                            // frames kept from before the navigation
const FULL = 60;                                                             // a picture run: frames kept in full
const TEAL = 35;                                                             // the lit square: its two far channels
const GREY = 50;                                                             // the stem: this far from the ground
const FLAT = 40;                                                             // and its channels this close (no hue)
const BAR_PX = 36;                                                           // the page's top bar: its first rows
const CAPTURE_MS = 1000;                                                     // `poll`: one capture, at most

/**
 * Record the window's frames from now on.
 * @param {object} win the window (its contents' frames)
 * @param {{how?: string, keep?: boolean}} o `poll` for `capturePage` in a loop, else the subscription; `keep`: the
 *   frames kept in full too, for the pictures
 * @returns {{stop: function(): Promise<{frames: Array, times: object}>}} the recorder
 */
function record(win, o = {}) {
  const contents = win.webContents;                                          // the page's contents, both documents
  const before = [];                                                         // the last frames before the navigation
  const after = [];                                                          // every frame from it on
  const times = { start: null, commit: null, finish: null };                 // the page's navigation, as heard here
  let stopped = false;                                                       // no frame kept after the stop
  const take = (image) => {                                                  // one frame
    if (stopped || !image || image.isEmpty()) return;                        // none to keep
    const small = image.resize({ width: Math.max(1, Math.round(image.getSize().width / SCALE)), quality: 'good' });
    const frame = { t: Date.now(), small, ...(o.keep && after.length < FULL ? { full: image } : {}) };  // when it came
    if (times.start === null) { before.push(frame); if (before.length > BEFORE) before.shift(); }  // the last few
    else after.push(frame);                                                  // every one
  };
  heard(contents, times);                                                    // the navigation's three moments
  const loop = o.how === 'poll' ? polled(contents, take, () => stopped) : null;  // capturePage in a loop
  if (!loop) contents.beginFrameSubscription(false, (image) => take(image)); // or every frame presented
  return {
    stop: async () => {                                                      // the recording ends
      stopped = true;                                                        // nothing more kept
      if (loop) await loop; else contents.endFrameSubscription();            // its source stopped
      return { frames: [...before, ...after], times };                       // in their order
    },
  };
}

/**
 * The page's navigation as the main process hears it: its start (a main frame towards `http:`), its commit and its
 * load's end, each the first time.
 * @param {object} contents the window's contents
 * @param {object} times filled: `start`, `commit`, `finish` (ms since the epoch)
 */
function heard(contents, times) {
  const page = (url) => String(url || '').startsWith('http:');               // the backend's page, not the launch's
  contents.on('did-start-navigation', (event, url, inPlace, isMain) => {     // Electron 45: the details on the event
    const main = event && typeof event.isMainFrame === 'boolean' ? event.isMainFrame : isMain;  // either form
    if (times.start === null && main && page((event && event.url) || url)) times.start = Date.now();  // the swap starts
  });
  contents.on('did-navigate', (event, url) => { if (times.commit === null && page(url)) times.commit = Date.now(); });
  contents.on('did-finish-load', () => {                                     // a document loaded
    if (times.finish === null && page(contents.getURL())) times.finish = Date.now();  // the page's
  });
}

/**
 * `capturePage` in a loop until stopped, each capture bounded (between two documents one may never answer).
 * @param {object} contents the window's contents
 * @param {function(object): void} take keeps a frame
 * @param {function(): boolean} done whether to stop
 * @returns {Promise<void>} settled once stopped
 */
async function polled(contents, take, done) {
  const bound = () => new Promise((settle) => setTimeout(() => settle(null), CAPTURE_MS));  // no answer: none
  while (!done()) {                                                          // until stopped
    const image = await Promise.race([contents.capturePage().catch(() => null), bound()]);  // the window as shown
    if (image) take(image); else await new Promise((settle) => setTimeout(settle, 10));  // kept, or a short pause
  }
}

/** @param {object} f a frame @returns {object} the same, its bitmap and its size read (once) */
function loaded(f) {
  if (!f.px) { f.px = f.small.toBitmap(); f.w = f.small.getSize().width; f.h = f.small.getSize().height; }  // once
  return f;                                                                  // for the reader
}

/**
 * @param {object} f a frame @param {number} x CSS px @param {number} y CSS px
 * @returns {number[]} its pixel there, three channels in the bitmap's order (the order matters to no reading here)
 */
function pixel(f, x, y) {
  loaded(f);                                                                 // its bitmap, before its size is read
  const qx = Math.min(f.w - 1, Math.max(0, Math.floor(x / SCALE)));          // its column, inside
  const qy = Math.min(f.h - 1, Math.max(0, Math.floor(y / SCALE)));          // its row, inside
  const i = (qy * f.w + qx) * 4;                                             // four bytes a pixel
  return [f.px[i], f.px[i + 1], f.px[i + 2]];                                // blue-or-red, green, red-or-blue
}

/** @param {number[]} p a pixel @returns {number} its mean */
const mean = (p) => (p[0] + p[1] + p[2]) / 3;                                // its brightness

/**
 * @param {object} f a frame
 * @param {?{x: number, y: number, size: number}} r a mark's box, in CSS px (the 48-unit box of the 36-unit drawing)
 * @returns {boolean} the mark drawn there: its stem's middle grey, its lit square's middle teal
 */
function markAt(f, r) {
  if (!r || !(r.size > 0)) return false;                                     // no place
  const ground = pixel(loaded(f), 2, f.h * SCALE - 2);                       // the window's corner
  const at = (x, y) => pixel(f, r.x + x * r.size, r.y + y * r.size);         // a share of the box, across and down
  return drawn(ground, at(0.22, 0.5), at(0.75, 0.27));                       // 0..9 and 24..36 of 48 units
}

/** @param {number[]} ground @param {number[]} stem @param {number[]} lit @returns {boolean} the one grey, the other teal */
function drawn(ground, stem, lit) {
  const grey = Math.abs(mean(stem) - mean(ground)) > GREY && Math.abs(stem[1] - stem[0]) < FLAT
    && Math.abs(stem[1] - stem[2]) < FLAT;                                   // the stem in dim
  const far = Math.abs(lit[0] - lit[2]) > TEAL && lit[1] - Math.min(lit[0], lit[2]) > TEAL;  // green with one apart
  return grey && far;                                                        // both
}

/** @param {object} f a frame @returns {string} its corner's colour, `#rrggbb` when the bitmap's order is Skia's BGRA */
function corner(f) {
  const p = pixel(loaded(f), 2, f.h * SCALE - 2);                            // the window's corner
  return `#${[p[2], p[1], p[0]].map((v) => v.toString(16).padStart(2, '0')).join('')}`;  // as a colour
}

/** @param {object} f a frame @returns {boolean} the page's top bar drawn: something but the ground in its rows */
function barDrawn(f) {
  const ground = mean(pixel(loaded(f), 2, f.h * SCALE - 2));                 // the corner
  let seen = 0;                                                              // pixels that are not the ground
  for (let x = 0; x < f.w * SCALE; x += SCALE) {                             // each column
    for (let y = 0; y < BAR_PX; y += SCALE) if (Math.abs(mean(pixel(f, x, y)) - ground) > GREY) seen += 1;  // row
  }
  return seen > 4;                                                           // a few: a drawing, not noise
}

module.exports = { SCALE, barDrawn, corner, markAt, pixel, record };         // read by swap.js

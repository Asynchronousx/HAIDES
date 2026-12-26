'use strict';
/**
 * The window as it was left: ONE file, `window.json`, in the shell's own folder (`paths.js`, `appFolders(...).shell`),
 * mode 0o600, written whole to a temporary file beside it and renamed. It holds four colours, a word, a size, two
 * states, a bar's height and a rectangle, never a path, a session's name or anything of the person's:
 * - `width` (400 to 16384) and `height` (300 to 16384), whole numbers: the window's NORMAL size (never the maximised
 *   or fullscreen one); `maximized` and `fullscreen`, true or false;
 * - `ground`, `accent`, `dim`, `text`, each `#rrggbb` (the default palette's by default): the launch page's and the
 *   frame's; `text` is the name's under the mark;
 * - `style`, `retro` (the default) or `minimal`: how the page draws its signs, for the launch page's own picture;
 * - `bar` (24 to 96, whole): the page's top bar's height in CSS pixels, the overlay's height;
 * - `mark`, absent, or `{x, y, size, w, h}` (whole numbers, `size` 16 to 256, `w` and `h` the page's inner size at the
 *   measure, each 1 to 16384, the square inside `w` x `h` whatever the kept size: a maximised window's page is larger
 *   than the normal size), or `{x, y, size}` as an older build wrote it (the square inside `width` x `height`): where
 *   the page's mark was; the launch page reads only its size (its mark always in the window's middle, `launch.js`).
 * Each field absent or not valid takes its default; a file that is not JSON, not an object, not a regular file or over
 * 4096 bytes is all defaults. Reading never throws and never blocks (a regular file only: a pipe is never opened).
 * The position is never kept: on Wayland an app neither reads nor sets it.
 */
const fs = require('node:fs');                                               // the file
const path = require('node:path');                                           // beside the shell's other files

const FILE = 'window.json';                                                  // its name, in the shell's folder
const TEMPORARY = `${FILE}.tmp`;                                             // written whole, then renamed
const MODE = 0o600;                                                          // the owner's alone
const LIMIT = 4096;                                                          // bytes read, at most
const COLOUR = /^#[0-9a-f]{6}$/i;                                            // `#rrggbb`
const STYLES = ['retro', 'minimal'];                                         // the page's setting `style`
const RANGES = { width: [400, 16384], height: [300, 16384], bar: [24, 96], size: [16, 256], view: [1, 16384] };  // the
                                                                             // bounds; `view`: the mark's `w` and `h`
const DEFAULTS = Object.freeze({ width: 1280, height: 800, maximized: false, fullscreen: false,
  ground: '#20282a', accent: '#10b8b8', dim: '#97a2a2', text: '#d3dddd', style: 'retro', bar: 36 });  // the default
                                                                             // palette's; no mark

/** @returns {object} a fresh copy of the defaults (no mark) */
function defaults() {
  return { ...DEFAULTS };                                                    // the caller's own
}

/**
 * @param {*} value anything
 * @param {string} range a key of `RANGES`
 * @returns {boolean} a whole number inside that range
 */
function inRange(value, range) {
  const [low, high] = RANGES[range];                                         // its bounds
  return Number.isInteger(value) && value >= low && value <= high;           // whole, inside
}

/**
 * @param {number} value a measured number (a size the person dragged the window to)
 * @param {string} range a key of `RANGES`
 * @returns {number} it, whole, brought inside the range
 */
function fit(value, range) {
  const [low, high] = RANGES[range];                                         // its bounds
  return Math.min(Math.max(Math.round(Number(value) || low), low), high);    // never outside, never fractional
}

/** @param {*} value anything @returns {?string} a `#rrggbb` colour in lower case, or null */
function colour(value) {
  return typeof value === 'string' && COLOUR.test(value) ? value.toLowerCase() : null;  // the one form kept
}

/**
 * A mark with its viewport (`w` and `h` both given) is judged inside that viewport; one with neither (`undefined` or
 * `null`: an older build's) inside the window's kept size; one with only one of the two, or a bad one, is refused.
 * @param {*} mark anything
 * @param {number} width the window's kept width
 * @param {number} height the window's kept height
 * @returns {?object} `{x, y, size, w, h}` or `{x, y, size}` when whole, its size in range and inside its viewport
 */
function markIn(mark, width, height) {
  if (!mark || typeof mark !== 'object') return null;                       // none
  const { x, y, size, w, h } = mark;                                         // its numbers
  const older = w == null && h == null;                                      // neither: an older build's form
  if (!older && !(inRange(w, 'view') && inRange(h, 'view'))) return null;    // one alone, not whole, out of bounds
  const [right, bottom] = older ? [width, height] : [w, h];                  // the viewport it is judged in
  const whole = Number.isInteger(x) && Number.isInteger(y) && inRange(size, 'size');  // whole, sized
  if (!(whole && x >= 0 && y >= 0 && x + size <= right && y + size <= bottom)) return null;  // outside
  return older ? { x, y, size } : { x, y, size, w, h };                      // the form it came in
}

/**
 * Every field by its rule.
 * @param {*} raw what the file held
 * @returns {object} the state: each field valid, or its default
 */
function valid(raw) {
  const given = raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {};  // an object of fields, or nothing
  const state = defaults();                                                  // the defaults first
  for (const key of ['width', 'height', 'bar']) if (inRange(given[key], key)) state[key] = given[key];  // the numbers
  for (const key of ['maximized', 'fullscreen']) if (typeof given[key] === 'boolean') state[key] = given[key];  // states
  for (const key of ['ground', 'accent', 'dim', 'text']) state[key] = colour(given[key]) || state[key];  // the colours
  if (STYLES.includes(given.style)) state.style = given.style;               // how the signs are drawn
  const mark = markIn(given.mark, state.width, state.height);                // inside the size kept
  if (mark) state.mark = mark;                                               // absent otherwise
  return state;                                                              // whole
}

/**
 * Read the kept state.
 * @param {string} folder the shell's folder
 * @param {object} [fsys] the file system (a check gives its own)
 * @returns {object} the state; all defaults when there is no usable file
 */
function read(folder, fsys = fs) {
  try {
    const file = path.join(folder, FILE);                                    // the one file
    const info = fsys.lstatSync(file);                                       // never followed, never opened first
    if (!info.isFile() || info.size > LIMIT) return defaults();              // a pipe, a folder, a link, too large
    const bytes = fsys.readFileSync(file);                                   // a regular file of a few bytes
    return bytes.length > LIMIT ? defaults() : valid(JSON.parse(bytes.toString('utf8')));  // grown meanwhile: refused
  } catch (error) {
    return defaults();                                                       // absent, unreadable, not JSON
  }
}

/**
 * Write the state whole: a temporary file beside it (0o600), then renamed over it.
 * @param {string} folder the shell's folder
 * @param {object} state the state (`valid`'s form)
 * @param {object} [fsys] the file system (a check gives its own)
 * @returns {boolean} whether it was written (a failure is never thrown: the window goes on)
 */
function write(folder, state, fsys = fs) {
  const kept = valid(state);                                                 // only the fields, only valid values
  try {
    fsys.writeFileSync(path.join(folder, TEMPORARY), `${JSON.stringify(kept)}\n`, { mode: MODE });  // whole
    fsys.renameSync(path.join(folder, TEMPORARY), path.join(folder, FILE));  // then in place, at once
    return true;                                                             // written
  } catch (error) {
    return false;                                                            // a full disk, a folder gone: not kept
  }
}

/**
 * The size given back, limited to the primary display's work area. An area smaller than the file's lowest bounds is
 * not a display to fit (a run with no display answers 1 x 1): then the size is as kept.
 * @param {{width: number, height: number}} state the kept state
 * @param {?{width: number, height: number}} area the work area's size, or none (no limit)
 * @returns {{width: number, height: number}} the window's size
 */
function sized(state, area) {
  const real = area && area.width >= RANGES.width[0] && area.height >= RANGES.height[0];  // a display to fit
  if (!real) return { width: state.width, height: state.height };            // none read: as kept
  return { width: Math.min(state.width, area.width), height: Math.min(state.height, area.height) };  // never past it
}

module.exports = { DEFAULTS, FILE, LIMIT, MODE, RANGES, STYLES, TEMPORARY, colour, defaults, fit, inRange, markIn, read,
  sized, valid, write };                                                   // read by window_keep.js, main.js, the checks

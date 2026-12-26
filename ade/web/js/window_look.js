// What the page tells the host window for its first frame at the next start (`js/shell_bridge`'s `look`): the
// palette's ground, accent, dim and text as pushed (`state.settings.vars`; never computed here), how the signs are
// drawn (`style`: the setting, `retro` or `minimal`), the top bar's height as drawn (`bar`: whole CSS pixels, held
// within the shell's 24 to 96; the launch page reads the zoom from it), and the empty pane's mark while the card is on
// screen (`mark`: `{x, y, size, w, h}`, whole CSS pixels in the window, `w` and `h` the page's inner width and height
// at that measure: the launch page reads only its size, its mark always in the window's middle), left out otherwise
// (the shell then keeps the mark it has). `js/theme` tells it when the palette's values applied, `js/card_empty` when
// the card was drawn, moved or removed, `js/topbar` when the bar's height changed. A value is sent only when it
// changed, at most once in 500 ms: a change inside that time is sent when it ends, the last value winning (the shell
// never keeps an older look than the page's). Nothing is sent before the four colours and the bar's height are known,
// nor beside a shell without the call.
import { look } from "./shell_bridge.js";                            // the host window's call

const EVERY_MS = 500;                                                // one send at most in this time
const BAR = { lo: 24, hi: 96 };                                      // the bar's height as the shell takes it
const HEX = /^#[0-9a-fA-F]{6}$/;                                     // a colour as the shell takes it
const COLOURS = ["ground", "accent", "dim", "text"];                 // each pushed as `--<name>`
const now = { ground: null, accent: null, dim: null, text: null, bar: null };  // the values known now
let style = "retro";                                                 // how the signs are drawn, as pushed
let card = null;                                                     // the card's mark, while drawn
let sent = "";                                                       // the last value sent, as text
let last = -Infinity;                                                // when it was sent (`performance.now()`)
let timer = null;                                                    // the send at the end of the 500 ms

/**
 * The palette's values applied: its four colours as pushed, and how the signs are drawn.
 * @param {object} vars `state.settings.vars`
 * @param {string} drawn `state.settings.values.style`: `retro` or `minimal`
 */
export function palette(vars, drawn) {
  style = drawn;                                                     // the start screen has its own drawing for each
  for (const key of COLOURS) {                                       // as pushed, or none
    const its = vars[`--${key}`] || "";
    now[key] = HEX.test(its) ? its : null;
  }
  push();                                                            // sent if it changed
}

/**
 * The top bar's height as drawn.
 * @param {number} height in CSS pixels
 */
export function bar(height) {
  now.bar = Math.min(BAR.hi, Math.max(BAR.lo, Math.round(height)));  // whole, within the shell's range
  push();                                                            // sent if it changed
}

/**
 * The empty pane's mark drawn, moved or removed.
 * @param {Element|null} el the mark's drawing while the card shows it, else null
 */
export function cardMark(el) {
  card = el;                                                         // measured at each send
  push();                                                            // sent if it changed
}

/**
 * The look as it stands now, or null while a colour or the bar is not known.
 * @returns {object|null} the value `look` takes
 */
function current() {
  if (Object.values(now).some((v) => v === null)) return null;       // not known yet
  const value = { ...now, style };                                   // the colours, the bar, the signs
  const r = card && card.isConnected ? card.getBoundingClientRect() : null;  // the mark as drawn
  if (r && r.width > 0) value.mark = { x: Math.round(r.left), y: Math.round(r.top), size: Math.round(r.width),
    w: Math.round(window.innerWidth), h: Math.round(window.innerHeight) };  // and the viewport it was measured in
  return value;                                                      // `mark` left out when not on screen
}

/**
 * Send the look if it changed: now when the last send is 500 ms old, else when that time ends (the last value then).
 */
function push() {
  const value = current();                                           // as it stands
  if (!value) return;                                                // nothing to send yet
  const text = JSON.stringify(value);                                // compared as text
  if (text === sent) return;                                         // the shell has it
  const wait = last + EVERY_MS - performance.now();                  // how long until a send may go
  if (wait > 0) {                                                    // too soon
    if (!timer) timer = setTimeout(() => { timer = null; push(); }, wait);  // once, at the end: the last value
    return;                                                          // nothing lost
  }
  sent = text;                                                       // what the shell gets
  last = performance.now();                                          // when
  look(value);                                                       // not there: nothing happens
}

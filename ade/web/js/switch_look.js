// The loose end of the ground under the switcher's marked entry (js/switcher, switcher.css): the ground is full from the
// entry's left edge and comes apart to the right into square cells, fewer the further out, always the same ones, the
// last at the entry's right edge, so that the ground keeps one distance from both sides of the box. No cell is ever
// drawn where a session's dot stands, nor beside it. The drawing is made once, in cells; the sheet gives a cell its
// size (a whole number of the screen's pixels, at every zoom), so nothing is measured here and a step costs one move.
const SVG = "http://www.w3.org/2000/svg";                            // the namespace of inline drawings
const WIDE = 20;                                                     // columns of the loose end, as in switcher.css
const HIGH = 16;                                                     // rows: more than an entry has, cut at its foot
const CLEAR = { from: 12, to: 18, down: 8 };                         // the dot's columns and rows, a cell more on each side
let made = null;                                                     // the one drawing, moved from entry to entry

/**
 * Whether a cell is drawn: each has a chance that falls evenly from the first column to the last.
 * @param {number} x its column, 0 beside the full ground
 * @param {number} y its row, 0 at the top
 * @returns {boolean} true: a cell of the ground
 */
function filled(x, y) {
  if (x >= CLEAR.from && x < CLEAR.to && y < CLEAR.down) return false;  // the dot's place
  return ((x * x * 19 + y * y * 11 + x * y * 3 + x * 7) % 23) / 23 >= x / (WIDE + 1);  // scattered, always alike
}

/**
 * The drawing: a path a column, so that they can come one after the other (`--n`, switcher.css).
 * @returns {SVGElement} hidden from a screen reader: the entry says that it is the marked one
 */
function looseEnd() {
  const svg = document.createElementNS(SVG, "svg");                  // sized by the sheet
  svg.setAttribute("class", "switch-end");
  svg.setAttribute("viewBox", `0 0 ${WIDE} ${HIGH}`);                // one unit is one cell
  svg.setAttribute("aria-hidden", "true");
  for (let x = 0; x < WIDE; x += 1) {                                // left to right
    const rows = [...Array(HIGH).keys()].filter((y) => filled(x, y));  // its cells
    const path = document.createElementNS(SVG, "path");
    path.setAttribute("d", rows.map((y) => `M${x} ${y}h1v1h-1z`).join(""));
    path.style.setProperty("--n", x);                                // when it comes
    svg.append(path);
  }
  return svg;
}

/**
 * Put the loose end under the marked entry; under it already, nothing moves.
 * @param {HTMLElement} el the entry
 */
export function mark(el) {
  made ||= looseEnd();                                               // once
  const line = el.firstElementChild;                                 // where a row's sign is too: out of the lines' flow
  if (made.parentNode !== line) line.append(made);                   // moved: its cells come again
}

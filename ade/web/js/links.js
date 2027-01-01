// Links on the terminal's screen: finding the candidates is the second rule the page holds; the backend
// checks the one clicked string. This module opens a link only on a click that carries Shift.
// The page reads the screen through `terminal.lineAt` and `terminal.cell` (no hook into the widget): a click on
// the terminal names a cell, the cell's row gives the whole line it belongs to (rows the widget wrapped joined back,
// `terminal.lineAt`), and the candidate under the cell is sent as it stands, trailing punctuation and `:line`
// included. A plain click or a Ctrl+click does nothing here: it is the session's, unless the backend confirmed the
// candidate under the pointer, which `js/link_hover` then underlines, and opens or shows in its folder (Ctrl+click on a
// file, any click on a path outside the checkout that exists); on any other cell Claude Code's own Ctrl+click is left
// alone. A Shift+click on a path outside the checkout is refused, with why. What the backend could not open is said on
// the key menu's message line. The opening itself is `js/link_open`'s, shared with a terminal's own links (OSC 8): this
// screen tells it which Shift+clicks it opens, so that a link whose text is its address opens once. The words of such a
// link are not read here unless they hold an address (`js/link_leads.wordsOpen`): `v1.0.0` over an address is no path.
import { WINDOWS, host } from "./host.js";                           // whose paths the screen shows
import { wordsOpen } from "./link_leads.js";                         // a program's own link under the pointer
import { activate as openLink, opensOwn } from "./link_open.js";     // the one way a link opens
import { cell, lineAt } from "./terminal.js";                        // a row's whole line and the cells

const RUN = /\S+/g;                                                  // a run of characters between spaces
const LOOKS = /^[("'<[`]*https?:\/\/|\/|\.[A-Za-z0-9]/;              // an address, a slash, or a name with an extension
const LOOKS_THERE = new RegExp(`${LOOKS.source}|\\\\`);              // or `\`, where it stands between names
// A tool's line, `Update(src/a.py)`: a word and its bracket, what stands between, the closing one perhaps cut off.
const CALL = /^(["'<[({`]*\p{L}[\p{L}\p{N}_]*\()((?!\))[^()]*(?:\([^()]*\)[^()]*)*)\)?[)\]}>"'`.,;:!?]*$/u;

/**
 * Listen for clicks on the terminal: one that carries Shift and lands on a candidate is activated.
 * @param {HTMLElement} el `#term`
 */
export function mount(el) {
  opensOwn((event) => el.contains(event.target) && hitOf(event) !== null);  // opened here
  el.addEventListener("click", (event) => {                          // after the widget's own handling
    if (!event.shiftKey) return;                                     // a plain click is the session's
    const hit = hitOf(event);                                        // the candidate under the pointer
    if (hit) activate(event, hit.text);                              // sent as it stands
  }, true);                                                          // capture: before the widget can stop it
}

/**
 * Open a clicked candidate as every terminal link opens (`js/link_open.activate`: Shift+click only, through the
 * backend); kept here by its name, which the page's contracts freeze.
 * @param {MouseEvent} event the click
 * @param {string} text the clicked candidate
 */
export function activate(event, text) {
  openLink(event, text);                                             // the one rule, in its own module
}

/**
 * The candidate under a pointer event on the screen that is the screen's to open, or null.
 * @param {MouseEvent} event a click, the release the widget takes as one, or a move onto a program's link
 * @returns {{start: number, end: number, text: string}|null} the candidate, with its columns
 */
function hitOf(event) {
  const at = place(event);                                           // which cell
  if (!at) return null;                                              // outside the grid
  const { text, before } = lineAt(at.row);                           // the whole line, wrapped rows joined
  const col = before + at.col;                                       // the cell's place in that line
  const hit = candidates(text).find((c) => c.start <= col && col < c.end);  // the candidate under it
  return hit && wordsOpen(hit.text) ? hit : null;                    // none on a program's link: that one leads
}

/**
 * The paths and http addresses on one line of the screen. In a tool's line (`Update(src/a.py:12)`, its end perhaps cut
 * off by a space) the candidate is what stands between the brackets, as the backend reads it
 * (`model/paths.clean_clicked`): the word before them is no part of the link.
 * @param {string} text one row of the terminal
 * @returns {{start: number, end: number, text: string}[]} each candidate with its columns
 */
export function candidates(text) {
  const out = [], looks = host() === WINDOWS ? LOOKS_THERE : LOOKS;  // left to right; what a path has here
  for (const { 0: run, index } of text.matchAll(RUN)) {              // each run between spaces
    const [, word = "", inside = run] = CALL.exec(run) || [];        // a tool's line: its two parts; else the whole run
    const start = index + word.length;                               // after the bracket
    if (looks.test(inside)) out.push({ start, end: start + inside.length, text: inside });  // its own columns
  }
  return out;                                                        // the backend decides what each one is
}

/**
 * The cell under a pointer event, from the widget's drawn grid.
 * @param {MouseEvent} event the click
 * @returns {{col: number, row: number}|null} the cell, or null outside the grid
 */
function place(event) {
  const grid = cell();                                               // origin and cell size
  const col = Math.floor((event.clientX - grid.x) / grid.w);         // the column
  const row = Math.floor((event.clientY - grid.y) / grid.h);         // the row
  return col >= 0 && row >= 0 && grid.w > 0 && grid.h > 0 ? { col, row } : null;  // inside, or not
}

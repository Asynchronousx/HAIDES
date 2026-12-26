// Lists without native scroll bars: a list scrolls by wheel and keys, one row a notch, and says `… n more`
// under it while a row at or after the first shown one is cut or hidden below its bottom edge. Rows above the first
// shown one are hidden; the region clips what does not fit below. At the end the last
// row sits on the list's bottom edge, the row cut (if any) is the first shown one at the top, and the hint takes no
// room. A list with more rows than fit carries `list-overflow` on its region, which the sheets read for its
// section's size (never the hint's visibility, so the two cannot feed each other). Every choice is taken on two
// rooms measured in one arrangement whatever is shown (every row in flow, the class set): beside the hint, without it.
// A region that carries `data-wheel="pass"` (the help's two lists, `js/panel_help`, and no other) leaves a wheel turn
// it did not use to the panel that holds it: none of its rows moved (every row fits, or it is at its end that way).
// The hint is for the eye: a list of choices tells a screen reader how many they are with each one (`js/aria`).
import { mute } from "./aria.js";                                    // the hint kept from a reader
import { place } from "./same.js";                                 // rows placed without taking a kept one out

const PASS = "pass";                                                 // `data-wheel`'s value: an unused turn goes on

/**
 * Turn a region into such a list.
 * @param {HTMLElement} el the region that holds the rows (with `data-wheel="pass"`: an unused turn goes on)
 * @returns {{setRows: function(HTMLElement[]): void, reveal: function(number): void}} replace the rows; bring one into view
 */
export function makeList(el) {
  const body = document.createElement("div");                        // the rows
  const more = document.createElement("div");                        // `… n more`
  body.className = "list-body";                                      // clips, never scrolls natively
  more.className = "list-more";                                      // dim, under the rows
  mute(more);                                                        // for the eye alone
  el.append(body, more);                                             // in the region
  const list = { el, rows: [], top: 0, end: false, body, more };     // the first shown row, or the end
  body.addEventListener("wheel", (event) => {                        // a wheel turn over the list
    const moved = scrollBy(list, Math.sign(event.deltaY));           // one row per notch; whether a row moved
    if (moved || el.dataset.wheel !== PASS) event.preventDefault();  // kept here; the panel scrolls only a passed one
  }, { passive: false });                                            // so that it can be prevented
  new ResizeObserver(() => layout(list)).observe(body);              // a new height shows more or fewer rows
  return {
    setRows: (rows) => setRows(list, rows),                          // replace the rows
    reveal: (index) => reveal(list, index),                          // bring one into view
  };
}

/**
 * Make `rows` the list's rows, keeping the first shown one (or the end) where it can be. A row kept from the last
 * call stays in the page (a press on it survives); only rows that came, went or moved are touched,
 * and the list is laid out again only then (a row patched in place keeps its height).
 * @param {object} list the list's state
 * @param {HTMLElement[]} rows the new rows
 */
function setRows(list, rows) {
  const moved = place(list.body, rows);                              // inserted, moved and removed: only those
  list.rows = rows;                                                  // kept
  if (moved) layout(list);                                           // shown from there
}

/**
 * Lay the list out again where it is (a new height, new rows).
 * @param {object} list the list's state
 */
function layout(list) {
  const g = measure(list);                                           // the rooms and the rows' places
  if (g) draw(list, g);                                              // drawn; a list not on screen waits
}

/**
 * One notch: a row down until the end, where a notch down changes nothing; from the end, a notch up shows the
 * last first row from which the rest does not fit.
 * @param {object} list the list's state
 * @param {number} delta rows, + down
 * @returns {boolean} whether the rows moved (false: every row fits, or the list is at its end that way)
 */
function scrollBy(list, delta) {
  const g = measure(list);                                           // the rooms and the rows' places
  if (!g) return false;                                              // not on screen: nothing moved
  const [top, end] = [list.top, list.end];                           // where it was
  if (!g.over) { draw(list, g); return false; }                      // every row in view: nothing to move
  if (delta > 0 && !list.end) list.top += 1;                         // one row down; `settle` finds the end
  if (delta < 0) list.top = list.end ? lastTop(g) : list.top - 1;    // one row up, or out of the end
  if (delta < 0) list.end = false;                                   // shown from the top again
  draw(list, g);                                                     // settled and shown
  return list.top !== top || list.end !== end;                       // moved, once settled
}

/**
 * Bring row `index` wholly into view: start there when it is above (or cut at the top), go down until it fits
 * when it is below.
 * @param {object} list the list's state
 * @param {number} index the row
 */
function reveal(list, index) {
  if (index < 0 || index >= list.rows.length) return;                // no such row
  const g = measure(list);                                           // the rooms and the rows' places
  if (!g) return;                                                    // not on screen
  if (!g.over) return draw(list, g);                                 // every row in view already
  settle(list, g);                                                   // where the list is
  const [from, to] = view(list, g);                                  // what is in view now
  if (g.tops[index] < from - 0.5) [list.top, list.end] = [index, false];  // above: start there
  else if (g.bottoms[index] > to + 0.5) {                            // below: down until it fits
    while (list.top < index && g.bottoms[index] - g.tops[list.top] > g.room + 0.5) list.top += 1;  // a row at a time
  }
  draw(list, g);                                                     // settled and shown
}

/**
 * The rooms and the rows' places, read in one arrangement whatever is shown: every row in flow from the top, the
 * region's class set (its section's size when it scrolls), the hint's line taken, then given back. Null when the
 * list is not on screen (a hidden region has no sizes).
 * @param {object} list the list's state
 * @returns {{room: number, roomEnd: number, tops: number[], bottoms: number[], over: boolean}|null} in px
 */
function measure(list) {
  const { el, body, more, rows } = list;                             // the parts
  if (!body.getClientRects().length) return null;                    // not laid out: nothing to read
  rows.forEach((row) => { row.hidden = false; });                    // every row in flow
  body.classList.remove("list-end");                                 // from the top
  el.classList.add("list-overflow");                                 // the room a list that scrolls gets
  more.hidden = false;                                               // the hint's line taken
  const room = body.getBoundingClientRect().height;                  // the room beside the hint
  const origin = rows.length ? rows[0].getBoundingClientRect().top - margin(rows[0]) : 0;  // the first row's edge
  const tops = rows.map((row) => row.getBoundingClientRect().top - margin(row) - origin);  // where each starts
  const bottoms = rows.map((row) => row.getBoundingClientRect().bottom - origin);  // where each ends
  more.hidden = true;                                                // the hint's line given back
  const roomEnd = body.getBoundingClientRect().height;               // the room at the end
  const over = rows.length > 0 && bottoms[rows.length - 1] > room + 0.5;  // more rows than fit beside the hint
  return { room, roomEnd, tops, bottoms, over };                     // in the rows' own coordinates
}

/**
 * The space a row keeps above itself (a list whose items are spaced by a top margin).
 * @param {HTMLElement} row a row
 * @returns {number} px
 */
function margin(row) {
  return parseFloat(getComputedStyle(row).marginTop) || 0;           // the computed margin
}

/**
 * Where the list may be: the end once the rows from the first shown one fit in the end's room (the top itself
 * excepted: nothing scrolled is drawn as it always was). While every row fits, the list is drawn from the top and
 * its place is kept as it was, for when it scrolls again (a section collapsed and back, the panels re-rooting after a
 * selection).
 * @param {object} list the list's state
 * @param {object} g the measures
 */
function settle(list, g) {
  const last = g.tops.length - 1;                                    // the last row
  list.top = Math.max(0, Math.min(list.top, last));                  // within the rows
  if (!g.over) return;                                               // everything fits: the place kept
  if (list.top > 0 && g.bottoms[last] - g.tops[list.top] <= g.roomEnd + 0.5) list.end = true;  // the rest fits: the end
}

/**
 * The last first row from which the rest does not fit in the end's room: where a notch up from the end goes.
 * @param {object} g the measures
 * @returns {number} its index (0 when none)
 */
function lastTop(g) {
  const last = g.tops.length - 1;                                    // the last row
  let top = last;                                                    // from the bottom up
  while (top > 0 && g.bottoms[last] - g.tops[top] <= g.roomEnd + 0.5) top -= 1;  // the rest fits from there
  return top;                                                        // the first that does not
}

/**
 * What is in view, in the rows' coordinates: from the first shown row beside the hint, or the end's room ending
 * at the last row (never above the first row).
 * @param {object} list the list's state
 * @param {object} g the measures
 * @returns {number[]} [from, to]
 */
function view(list, g) {
  const last = g.tops.length - 1;                                    // the last row
  if (!list.end) return [g.tops[list.top] || 0, (g.tops[list.top] || 0) + g.room];  // beside the hint
  const from = Math.max(0, g.bottoms[last] - g.roomEnd);             // the end: the last row on the bottom edge
  return [from, from + g.roomEnd];                                   // without the hint
}

/**
 * Show the list where it settled: the rows above the view hidden, the end's rows on the bottom edge, the class
 * that sizes its section, and `… n more` while a row at or after the first shown one is cut or hidden below.
 * @param {object} list the list's state
 * @param {object} g the measures
 */
function draw(list, g) {
  settle(list, g);                                                   // one state
  const end = g.over && list.end;                                    // at the end: only a list that scrolls
  const [from, to] = g.over ? view(list, g) : [0, Infinity];         // a list that fits: every row, from the top
  const first = !g.over ? 0 : end ? g.bottoms.findIndex((b) => b > from + 0.5) : list.top;  // the first row in view
  const below = end ? 0 : g.bottoms.filter((b, i) => i >= first && b > to + 0.5).length;  // cut or hidden below
  list.rows.forEach((row, i) => { row.hidden = i < first; });        // the rows scrolled past
  list.el.classList.toggle("list-overflow", g.over);                 // its section's size (bar.css)
  list.body.classList.toggle("list-end", end && from > 0.5);         // the rows on the bottom edge (style.css)
  list.more.textContent = below ? `… ${below} more` : "";            // while something is below
  list.more.hidden = below === 0;                                    // takes no room otherwise
}

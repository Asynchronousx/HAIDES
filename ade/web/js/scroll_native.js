// The bar's two lists, scrolled by the browser (the person found them laggy when `js/scroll.makeList` moved them
// one whole row a notch by hiding rows, reading every row's box twice a notch). Here the rows scroll natively
// (`.list-body`: `overflow-y: auto`, no bar of the browser's drawn, bar.css, and no thumb of js/scroll_bars)
// by the browser's own distance; nothing snaps to rows. This module says `… n more`, keeps the place and brings a row
// into view, with the same two calls and the same class names as `makeList`. The hint is drawn over the list's last
// line on the ground and lets the pointer through (bar.css); while shown it counts the rows whose bottom is below its
// own top, and it is hidden only once no row's bottom is below the list's bottom edge (the end: the last row on that
// edge). It never changes the list's height. The rows' offsets are read at `setRows`, at a new size and when the rows'
// height changed, never per row per scroll; a scroll asks one frame for the hint. `list-overflow` on the region (its
// section's size, bar.css) is decided with the class set, as `js/scroll` decides it, so the two cannot feed each other.
// The place survives a hidden list (a fold, a hidden or peeked bar): the offset last seen is put back when the list has
// a size again. It survives a list grown for a moment at its end too (a selection's panels arrive a push after it, the
// Files section hidden meanwhile), which the browser pulls up to its new end: that pull is noted and the place the
// person left is given back once the room allows it. A push keeps the rows in view where they were, matched by key,
// path or link (the Files tree makes a new element for each line at each draw, so the browser's anchoring is off): it
// holds on to the first of them the push leaves in the list, so a fold that takes the topmost ones away moves none of
// the others; a caller that moved a row itself names the row to keep there before those (js/row_drag, which also
// scrolls with `scrollTo`). The hint is for the eye: every row stays on the page, and a screen reader has them all.
import { mute } from "./aria.js";                                    // the hint kept from a reader
import { place } from "./same.js";                                 // rows placed without taking a kept one out

/**
 * Turn a region into a list the browser scrolls.
 * @param {HTMLElement} el the region that holds the rows
 * @returns {{setRows: function(HTMLElement[], object=): void, reveal: function(number): void,
 *   scrollTo: function(number): void}} replace the rows; bring one into view; go to an offset within the list
 */
export function makeNativeList(el) {
  const body = document.createElement("div");                        // the rows, scrolled by the browser
  const more = document.createElement("div");                        // `… n more`, over the last line
  body.className = "list-body";                                      // scrolls natively (bar.css)
  more.className = "list-more";                                      // dim, on the ground
  mute(more);                                                        // for the eye alone
  more.hidden = true;                                                // until a row is below the bottom edge
  el.append(body, more);                                             // in the region
  const list = { el, body, more, rows: [], tops: [], bottoms: [], height: -1, kept: 0, pulled: null, asked: false };
  body.addEventListener("scroll", () => scrolled(list), { passive: true });  // the browser moved the rows
  new ResizeObserver(() => resized(list)).observe(body);             // a new size, or shown again
  new MutationObserver(() => regained(list)).observe(el.closest("#bar") || document.body,  // a region shown or hidden
    { subtree: true, childList: true, attributes: true, attributeFilter: ["hidden", "class"] });  // before a frame
  return {
    setRows: (rows, kept = null) => setRows(list, rows, kept),       // replace the rows
    reveal: (index) => reveal(list, index),                          // bring one into view
    scrollTo: (top) => moveTo(list, top),                            // a row held at an edge of the list
  };
}

/**
 * Make `rows` the list's rows: kept rows stay in the page (`same.place`); when rows came, went or moved, the offsets
 * are read again and the first row in view that is still there is put back where it was (a list scrolled from its top
 * only).
 * @param {object} list the list's state
 * @param {HTMLElement[]} rows the new rows
 * @param {?{row: HTMLElement, name: string, at: number}} kept the row to put back instead, and how far from the top
 *   edge it stood: one the person has moved themselves; null: the first in view
 */
function setRows(list, rows, kept) {
  const at = list.pulled === null ? list.body.scrollTop : list.kept;  // the person's place
  const seen = at > 0.5 ? [...(kept ? [kept] : []), ...inView(list, at)] : [];  // what they see there, when scrolled
  const moved = place(list.body, rows);                              // inserted, moved and removed: only those
  list.rows = rows;                                                  // kept
  if (!moved) return ask(list);                                      // a row patched in place: its height, at a frame
  if (!size(list)) return;                                           // not laid out: read when it is (`resized`)
  measure(list);                                                     // the new rows' offsets, the class
  hold(list, seen);                                                  // the rows in view where they were
  hint(list);                                                        // said at once
}

/**
 * The browser scrolled the rows: the place is kept (while laid out) and one frame is asked for the hint. A list that
 * grew at its end is pulled up by the browser to its new end (`pulledUp`): that move is not the person's, and the place
 * kept stays the one they left, given back once the list is shorter again (a selection's panels read, a peek left).
 * @param {object} list the list's state
 */
function scrolled(list) {
  if (!list.body.clientHeight) return;                               // hidden: no place to keep
  pulledUp(list);                                                    // at the end, above the place kept: the browser's
  const top = list.body.scrollTop;                                   // the place now
  if (list.pulled === null || Math.abs(top - list.pulled) > 0.5) [list.kept, list.pulled] = [top, null];  // theirs
  ask(list);                                                         // the hint, once a frame
}

/**
 * Note the browser's own move: the list at its end and above the place kept, which only a list grown at its end gives
 * (a move of the person's up the list never lands on the end). Read wherever the module reads the list's layout.
 * @param {object} list the list's state
 */
function pulledUp(list) {
  const { body } = list, top = body.scrollTop, end = body.scrollHeight - body.clientHeight;  // the place; the end
  if (top < list.kept - 0.5 && top >= end - 0.5) list.pulled = top;  // pulled up: the place kept stays
}

/**
 * A new size: hidden, nothing is read; with a size, the offsets are read and the place kept is put back before the
 * hint (a list shown again; a list the browser pulled up when it grew, shorter again).
 * @param {object} list the list's state
 */
function resized(list) {
  if (!size(list)) return;                                           // hidden: its place kept as it was
  pulledUp(list);                                                    // a list grown at its end, pulled up
  measure(list);                                                     // the room, the offsets, the class
  regained(list);                                                    // the place kept, if it can be
  hint(list);                                                        // said for the new room
}

/**
 * The place kept given back when the list's room allows it again. Also run at once after any change in the bar that
 * can move the list's room (a region shown or hidden, a section folded: a selection's panels are read a push later),
 * since such a room can come and go before a frame, and only its pull of the list is left to see.
 * @param {object} list the list's state
 */
function regained(list) {
  if (!size(list)) return;                                           // hidden: kept as it was
  pulledUp(list);                                                    // grown now: the browser's pull noted
  if (Math.abs(list.body.scrollTop - list.kept) <= 0.5) return;      // where it was
  list.body.scrollTop = list.kept;                                   // the place kept, or the end
  pulledUp(list);                                                    // still short of it: still the browser's
}

/**
 * Ask one animation frame for the hint (a scroll, a row patched in place).
 * @param {object} list the list's state
 */
function ask(list) {
  if (list.asked) return;                                            // asked already this frame
  list.asked = true;                                                 // once
  requestAnimationFrame(() => { list.asked = false; hint(list); });  // drawn at the frame
}

/**
 * Read the rows' offsets (in the rows' own coordinates: 0 at the first row's top) and decide `list-overflow` with the
 * class set, the arrangement its section gets when the list scrolls, as `js/scroll` decides it: set while the rows do
 * not fit beside the hint's line there (so a section keeps the size it had with `js/scroll`). The scroll place is
 * kept through the measure.
 * @param {object} list the list's state
 */
function measure(list) {
  const { el, body, rows } = list;                                   // the parts
  const at = body.scrollTop;                                         // the place, kept through the measure
  const was = el.classList.contains("list-overflow");                // as drawn (a write of the same is a change)
  if (!was) el.classList.add("list-overflow");                       // one arrangement: the room of a list that scrolls
  const box = body.getBoundingClientRect(), origin = box.top - body.scrollTop;  // the rows' coordinates
  const boxes = rows.map((row) => row.getBoundingClientRect());      // one read each, in one layout
  list.tops = boxes.map((r) => r.top - origin);                      // where each starts
  list.bottoms = boxes.map((r) => r.bottom - origin);                // where each ends
  list.height = body.scrollHeight;                                   // the rows' height as read
  const room = box.height - line(list);                              // beside the hint's line
  const over = rows.length > 0 && list.bottoms[rows.length - 1] > room + 0.5;  // the rows do not fit there
  el.classList.toggle("list-overflow", over);                        // its section's size (bar.css)
  if (body.scrollTop !== at) body.scrollTop = at;                    // a clamp under the class undone
}

/**
 * Say `… n more` over the last line while a row's bottom is below the list's bottom edge, with the count of rows
 * whose bottom is below the hint's top; hidden at the end. Rows grown without a new size (a new font) read again.
 * @param {object} list the list's state
 */
function hint(list) {
  const v = view(list);                                              // the place, the room, the hint's line
  if (!v) return;                                                    // not laid out
  const from = v.top + v.h - v.line;                                 // the hint's top, in the rows' coordinates
  const holds = (i) => Number(list.rows[i].dataset.holds ?? 1);      // a group's line stands for those not drawn
  const below = v.cut ? list.bottoms.reduce((n, b, i) => (b > from + 0.5 ? n + holds(i) : n), 0) : 0;  // under the hint or below it
  set(list.more, "textContent", below ? `… ${below} more` : "");     // its words
  set(list.more, "hidden", below === 0);                             // drawn only while something is below
  if (below) cover(list, list.bottoms.findIndex((b) => b > from + 0.5));  // no line of a row half under it
}

/**
 * The hint's ground reaches up over the line that its upper edge would cut (`--covers`, bar.css): a row's second line,
 * or all of the row where its first one is cut. The hint keeps its height, so nothing else moves.
 * @param {object} list the list's state
 * @param {number} index the first row that is not whole over the hint
 */
function cover(list, index) {
  const row = list.rows[index], top = list.more.getBoundingClientRect().top;  // where the hint begins
  const cut = [...row.children].map((el) => el.getBoundingClientRect())  // its lines, or the pieces of its one line
    .filter((box) => box.top < top - 0.5 && box.bottom > top + 0.5);  // half over the edge
  const line1 = row.firstElementChild, first = line1 ? line1.getBoundingClientRect().bottom : top;  // where it ends
  const from = cut.length ? Math.min(...cut.map((box) => box.top)) : top;  // where the line that is cut begins
  const whole = cut.length && first > top + 0.5 ? row.getBoundingClientRect().top : from;  // the first: all of the row
  list.more.style.setProperty("--covers", `${Math.max(0, top - whole)}px`);  // drawn by the hint's own `::before`
}

/**
 * Bring row `index` wholly into view by the least move, at once: above, its top on the list's top edge; below, its
 * bottom on the hint's top while the hint would still be shown there, else the list's end.
 * @param {object} list the list's state
 * @param {number} index the row
 */
function reveal(list, index) {
  if (index < 0 || index >= list.rows.length) return;                // no such row
  const v = view(list);                                              // the place, the room, the hint's line
  if (!v) return;                                                    // not on screen
  const room = v.h - (v.cut ? v.line : 0);                           // the rows' room beside the hint, as drawn
  const top = list.tops[index], bottom = list.bottoms[index];        // the row, in the rows' coordinates
  if (top < v.top - 0.5) moveTo(list, top);                         // above: its top on the top edge
  else if (bottom > v.top + room + 0.5) moveTo(list, under(list, bottom, v));  // below
  hint(list);                                                        // said at once
}

/**
 * Move the rows to `to` at once (no smooth scroll), the place kept from now on; a list grown for a moment keeps the
 * place asked for, given back once it is shorter again.
 * @param {object} list the list's state
 * @param {number} to the scroll offset
 */
function moveTo(list, to) {
  list.body.scrollTop = to;                                          // the browser may stop it at the end
  [list.kept, list.pulled] = [to, null];                             // the place asked for
  pulledUp(list);                                                    // stopped short of it: the browser's
}

/**
 * Where a row below the view is brought to: its bottom on the hint's top when a row would still be cut below the
 * bottom edge there; otherwise the end, where the hint is hidden and the last row sits on the bottom edge.
 * @param {object} list the list's state
 * @param {number} bottom the row's bottom, in the rows' coordinates
 * @param {object} v the view (`view`)
 * @returns {number} the new scroll offset
 */
function under(list, bottom, v) {
  const at = bottom - (v.h - v.line);                                // its bottom on the hint's top
  const last = list.bottoms[list.bottoms.length - 1];                // the rows' end
  return last > at + v.h + 0.5 ? at : list.body.scrollHeight - list.body.clientHeight;  // still cut there, or the end
}

/**
 * The view now: the scroll offset, the list's height, the hint's line, and whether a row's bottom is below the bottom
 * edge (the end excepted: there nothing is left to scroll, whatever a rounding leaves). Offsets are read again first
 * when the rows' height changed. Null while not laid out.
 * @param {object} list the list's state
 * @returns {{top: number, h: number, line: number, cut: boolean}|null} in px
 */
function view(list) {
  const h = size(list);                                              // the list's height
  if (!h) return null;                                               // not laid out
  pulledUp(list);                                                    // read in a layout another module changed
  if (list.body.scrollHeight !== list.height) measure(list);         // the rows grew or shrank: read again
  const { body, bottoms } = list;                                    // the parts
  const top = body.scrollTop, end = body.scrollHeight - body.clientHeight - top <= 0.5;  // the place; at the end
  const cut = !end && bottoms.length > 0 && bottoms[bottoms.length - 1] > top + h + 0.5;  // a row below the edge
  return { top, h, line: line(list), cut };                          // what the hint and a reveal need
}

/**
 * The rows in view at a place, top to bottom, each by element and by name, with its top's distance from the list's top
 * edge (cached offsets).
 * @param {object} list the list's state
 * @param {number} top the scroll offset
 * @returns {{row: HTMLElement, name: string|null, at: number}[]} the rows, none when nothing is in view
 */
function inView(list, top) {
  const from = list.bottoms.findIndex((b) => b > top + 0.5);         // the first row not scrolled past
  if (from < 0) return [];                                           // nothing in view
  const past = list.tops.findIndex((t) => t >= top + list.body.clientHeight);  // the first row under the bottom edge
  return list.rows.slice(from, past < 0 ? list.tops.length : Math.max(past, from + 1))  // between the two edges
    .map((row, n) => ({ row, name: named(row), at: list.tops[from + n] - top }));  // where each was
}

/**
 * Put the first of the rows seen that is still in the list back at its distance from the top edge: the same element,
 * else the row of the same name. None left: the place stays as it is.
 * @param {object} list the list's state
 * @param {{row: HTMLElement, name: string|null, at: number}[]} seen what was in view, top to bottom
 */
function hold(list, seen) {
  for (const { row, name, at } of seen) {                            // the topmost first
    let i = list.rows.indexOf(row);                                  // kept by the list
    if (i < 0 && name !== null) i = list.rows.findIndex((r) => named(r) === name);  // made anew
    if (i >= 0) return moveTo(list, Math.max(0, list.tops[i] - at));  // the same distance from the top edge
  }
}

/**
 * A row's name: the session's key, or the tree line's path (the two lists' own data).
 * @param {HTMLElement} row a row
 * @returns {string|null} the name, or null
 */
function named(row) {
  return row.dataset.key || row.dataset.path || null;                     // read by the harness too
}

/**
 * The list's height in CSS pixels, or 0 while it is not laid out (a hidden region).
 * @param {object} list the list's state
 * @returns {number} px
 */
function size(list) {
  return list.body.getClientRects().length ? list.body.getBoundingClientRect().height : 0;  // laid out, or nothing
}

/**
 * The hint's line (`--hint` and `--s2` above it, as `.list-more` draws it), read from its style even while hidden.
 * @param {object} list the list's state
 * @returns {number} px
 */
function line(list) {
  const s = getComputedStyle(list.more);                             // its computed style
  const tall = Math.max(parseFloat(s.minHeight) || 0, parseFloat(s.lineHeight) || 0);  // its text's line, at least
  return tall + (parseFloat(s.paddingTop) || 0) + (parseFloat(s.paddingBottom) || 0);  // with the step above it
}

/**
 * Set one property only when it differs (a write of the same value is still a change of the page).
 * @param {object} target an element
 * @param {string} name the property
 * @param {*} value its value
 */
function set(target, name, value) {
  if (target[name] !== value) target[name] = value;                  // only what changed
}

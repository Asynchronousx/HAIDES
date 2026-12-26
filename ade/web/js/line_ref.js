// The numbers of a file's lines, pressed, in the file pane and in the Diff tab: the line's reference (`path:line`) goes
// into the selected session's own input and is never sent, the person goes on typing. Nothing is drawn on a number at rest: its box lights under the
// pointer, or while the keys are on it (diff.css). A press puts one line; with Shift the first press marks a line (it
// stays lit) and the second puts the range between the two; a press without Shift, Esc, another file or another
// session drops the mark.
// By keys the numbers are one stop of Tab, on the first line in view, and Shift+Tab in the list goes to it (to the
// pane's body, in a file drawn with no numbers): ↑ ↓ PgUp PgDn Home End move, ↵ or Space presses, Shift+↵ presses as
// Shift does. Esc drops the mark, then gives the keys back to where they were, the session or the list; a mark the
// pointer made took the keys for itself, so one Esc does both. Any other key is the page's (`js/keys`).
// Whether the reference may be typed, and how it is written, is the backend's answer (`reference`); `js/input_text`
// types it, or says why not.
// The Diff tab holds the lines of many files: there a number carries its file (`data-file`), and a removed line's is one of
// the file before its change (`data-old`), which the reference says; a range has both its ends in one file and on one side.
// A screen reader is told what a press does, then the line's own text.
import { sendCommand } from "./api.js";                              // `reference`
import { write } from "./aria.js";                                   // what a reader is told
import * as inputText from "./input_text.js";                        // the text typed
import { span } from "./look.js";                                    // the look's small builders
import { getState } from "./store.js";                               // whether a file is open

const NUMBER = ".gutter[data-line]";                                 // a number that can be pressed
const STEPS = { ArrowUp: () => -1, ArrowDown: () => 1, Home: () => -Infinity, End: () => Infinity,
  PageUp: (page) => -page, PageDown: (page) => page };               // how many lines a key moves
const place = () => ({ body: null, block: null, path: "", of: "", mark: null, stop: null,  // what scrolls, the lines, their
  back: "terminal", lent: false });                                  // file as the pane names it, whose they are, the
// marked number and Tab's stop (`keyOf`); where the keys were, and whether a mark alone took them
const PANE = place(), TAB = place();                                 // the file pane; the Diff tab

/**
 * Listen on the pane's body, once: every number there answers through it.
 * @param {HTMLElement} body the scrolled part of the file pane (`js/filepane`)
 */
export function mount(body) {
  listen(PANE, body);                                                // its numbers
  window.addEventListener("keydown", fromList);                      // last of all: after the key map's own listener
}

/**
 * Listen on the Diff tab's column, once.
 * @param {HTMLElement} column what scrolls there (`js/diff_files`)
 */
export function mountTab(column) {
  listen(TAB, column);                                               // the numbers of every unfolded file
}

/**
 * Listen on what scrolls: every number in it answers through this.
 * @param {object} at the place, `PANE` or `TAB`
 * @param {HTMLElement} body what scrolls there
 */
function listen(at, body) {
  at.body = body;                                                    // the numbers come and go inside it
  body.addEventListener("mousedown", (ev) => { if (numberOf(ev)) ev.preventDefault(); });  // no selection, no focus
  body.addEventListener("click", (ev) => {                           // a press
    const el = numberOf(ev);                                         // on which number
    if (el && ev.detail < 2) press(at, el, ev.shiftKey);             // a double press puts one reference
  });
  body.addEventListener("mouseover", (ev) => dress(numberOf(ev)));   // its hint, before it is read
  body.addEventListener("focusin", (ev) => {                         // reached by Tab, or given the keys
    dress(numberOf(ev));                                             // likewise
    const from = ev.relatedTarget;                                   // who had them: nobody after a redraw
    if (from && !body.contains(from)) at.back = from.closest("#sessions") ? "list" : "terminal";  // for Esc
  });
  body.addEventListener("keydown", (ev) => onKey(at, ev));           // before the page's key map
  body.addEventListener("scrollend", () => follow(at));              // Tab's stop stays in view
}

/**
 * A line's gutter in the file pane, the same text as the Diff tab's, its number in a box of its own that lights.
 * @param {number} number the line's number in the file on disk
 * @param {string} tail what follows the number
 * @returns {HTMLElement} the gutter
 */
export function gutter(number, tail) {
  const digits = String(number), el = span("gutter");                // the number as written
  el.dataset.line = digits;                                          // what a press reads
  el.append(" ".repeat(Math.max(0, 3 - digits.length)), span("line-no", digits), tail);  // right-aligned in three
  return el;                                                         // placed by the caller
}

/**
 * The gutters of one file's lines in the Diff tab, on both sides.
 * @param {string} path the file, relative to the checkout
 * @returns {function(number, string, boolean): HTMLElement} a line's gutter: its number, what follows it, whether it is
 *   a removed line's (`js/diff.fillLines`)
 */
export function sided(path) {
  return (number, tail, old) => {                                    // one line
    const el = gutter(number, tail);                                 // as in the file pane
    el.prepend(" ");                                                 // the tab's own first column
    el.dataset.file = path;                                          // whose line it is
    if (old) el.dataset.old = "1";                                   // before the change
    return el;                                                       // placed by the caller
  };
}

/**
 * Which number a gutter is, among those of its place.
 * @param {HTMLElement} el the gutter
 * @returns {string} its line, its side and its file
 */
function keyOf(el) {
  return `${el.dataset.line}\n${el.dataset.old || ""}\n${el.dataset.file || ""}`;  // a path holds no line's end here
}

/**
 * Whether the keys are on a number: asked before its line is drawn again, given back to `drawn` after.
 * @param {boolean} [tab] of the Diff tab, not of the file pane
 * @returns {boolean} on one
 */
export function hasKeys(tab = false) {
  return keysIn(tab ? TAB : PANE);                                   // the place asked about
}

/**
 * Whether the keys are on a number of a place.
 * @param {object} at the place
 * @returns {boolean} on one
 */
function keysIn(at) {
  const el = document.activeElement;                                 // a line taken away loses them
  return at.block !== null && at.block.contains(el) && el.matches(NUMBER);  // a head of the Diff tab is no number
}

/**
 * The pane drew its lines again: the same file of the same session keeps its mark, its stop and the keys; any other
 * starts with none.
 * @param {HTMLElement} block the lines' block, in the page
 * @param {string} session the selected row's key
 * @param {string} path the file, as the pane names it
 * @param {boolean} had whether the keys were on a number (`hasKeys`)
 */
export function drawn(block, session, path, had) {
  settle(PANE, block, JSON.stringify([session, path]), path, had);   // one file's
}

/**
 * The Diff tab drew lines, or took some away: likewise, for the session's whole tab.
 * @param {string|null} session the selected row's key
 * @param {boolean} had whether the keys were on a number (`hasKeys`)
 */
export function drawnTab(session, had) {
  settle(TAB, TAB.body, JSON.stringify([session]), "", had);         // each number names its file
}

/**
 * Which number of the Diff tab the keys are on, before its files are drawn again.
 * @returns {string|null} for `giveTab`
 */
export function tabKeys() {
  return keysIn(TAB) ? keyOf(document.activeElement) : null;         // a head has none
}

/**
 * The keys back to a number of the Diff tab, once its files are drawn again.
 * @param {string|null} key `tabKeys`'s
 */
export function giveTab(key) {
  const el = key === null ? null : numbers(TAB).find((one) => keyOf(one) === key);  // when it is still there
  if (el && document.activeElement !== el) enter(TAB, el, true);     // nothing scrolls
}

/**
 * The lines of a place are drawn: its mark, its stop and the keys, where they were.
 * @param {object} at the place
 * @param {HTMLElement} block what holds the lines
 * @param {string} of whose they are
 * @param {string} path the file, "" where each number names its own
 * @param {boolean} had whether the keys were on a number
 */
function settle(at, block, of, path, had) {
  if (of !== at.of) at.mark = at.stop = null;                        // another file, or another session's
  Object.assign(at, { block, path, of });                            // the lines drawn now
  const lines = numbers(at);                                         // none in a file with no lines
  const same = lines.find((el) => keyOf(el) === at.stop);            // Tab's stop, when the line is still there
  const whose = at.mark === null ? null : at.mark.split("\n")[2];    // its file: in the Diff tab they are drawn in turn
  const there = lines.filter((el) => (el.dataset.file || "") === whose);  // that file's lines, once it is drawn
  if (there.length && !there.some((el) => keyOf(el) === at.mark)) at.mark = null;  // its line went
  show(at);                                                          // the mark, drawn again
  if (same) stopAt(at, same); else follow(at);                       // or the first line in view
  if (had && same) enter(at, same, true);                            // the keys stay where they were
}

/**
 * The file closed, or its lines gone: no mark, no stop.
 */
export function forget() {
  Object.assign(PANE, { block: null, path: "", of: "", mark: null, stop: null });  // nothing to press
}

/**
 * The number an event is about, or null: its whole gutter counts, a removed line's has none.
 * @param {Event} ev a press, a key, the pointer over it
 * @returns {HTMLElement|null} the gutter
 */
function numberOf(ev) {
  return ev.target instanceof Element ? ev.target.closest(NUMBER) : null;  // the gutter that carries a line
}

/**
 * The numbers drawn now, from the first line down.
 * @param {object} at the place
 * @returns {HTMLElement[]} the gutters
 */
function numbers(at) {
  return at.block ? [...at.block.querySelectorAll(NUMBER)] : [];     // read when asked: a push replaces them
}

/**
 * A number's hint and its name, written when it is first pointed at or reached (a file has thousands of lines), and
 * after them what its line says: whether it was added, its text.
 * @param {HTMLElement|null} el the gutter
 */
function dress(el) {
  if (!el || el.title) return;                                       // no number, or written already
  const which = `line ${el.dataset.line}${el.dataset.old ? " of the file before the change" : ""}`;  // on its side
  el.title = `Put ${which} in the session's input; with Shift, two lines give a range`;  // its hint
  const line = el.parentElement, text = line.textContent.slice(el.textContent.length).trim();  // after the gutter
  const said = [line.classList.contains("add") ? "added" : el.dataset.old ? "removed" : "", text].filter(Boolean).join(", ");  // its ground
  write(el, { role: "button", "aria-label": el.title, "aria-description": said });  // read as a button
}

/**
 * The keys given to a number: Tab's stop first, for a number that is none cannot take them.
 * @param {object} at the place
 * @param {HTMLElement} el the gutter
 * @param {boolean} [still] leave the pane where it is scrolled
 */
function enter(at, el, still = false) {
  stopAt(at, el);                                                    // Tab comes back here
  el.focus({ preventScroll: still });                                // scrolled into view by the browser, or not
}

/**
 * One number is Tab's stop, the others none: a file of a thousand lines is one stop.
 * @param {object} at the place
 * @param {HTMLElement} el the gutter
 */
function stopAt(at, el) {
  for (const old of at.block.querySelectorAll(`${NUMBER}[tabindex]`)) old.removeAttribute("tabindex");  // the last
  dress(el);                                                         // what it does, in words, before it is reached
  el.tabIndex = 0;                                                   // this one
  at.stop = keyOf(el);                                               // kept over a redraw of the file
}

/**
 * The lines were scrolled (or drawn): with the keys elsewhere, Tab's stop is the first line in view.
 * @param {object} at the place
 */
function follow(at) {
  if (!at.block || keysIn(at)) return;                               // no lines; or the keys are on one
  const top = at.body.getBoundingClientRect().top;                   // the pane's upper edge
  const first = numbers(at).find((el) => el.getBoundingClientRect().top >= top);  // whole, in view
  if (first) stopAt(at, first);                                      // reached without a jump
}

/**
 * Shift+Tab with the keys in the list: to the numbers, in one press (left to itself the browser stops at the page's edge
 * first); in a file with none, one drawn formatted, to the pane's body. A key map that gives the chord a meaning keeps
 * it.
 * @param {KeyboardEvent} ev the key
 */
function fromList(ev) {
  if (ev.defaultPrevented || ev.key !== "Tab" || !ev.shiftKey || document.activeElement.id !== "sessions") return;
  const at = PANE, stop = numbers(at).find((el) => keyOf(el) === at.stop);  // the first line in view, or where it was left
  if (!stop && (getState().view.file === null || !at.body.offsetHeight)) return;  // none on screen: the browser's own
  ev.preventDefault();                                               // taken
  if (stop) enter(at, stop); else at.body.focus({ preventScroll: true });  // the keys there
}

/**
 * A key on a number: a move, a press, or the way back. Any other, and a chord with Ctrl, Alt or the system key, is left
 * to the page.
 * @param {object} at the place
 * @param {KeyboardEvent} ev the key
 */
function onKey(at, ev) {
  const el = numberOf(ev);                                           // the number with the keys
  if (!el || ev.ctrlKey || ev.altKey || ev.metaKey) return;          // not here
  const step = STEPS[ev.key], pressed = ev.key === "Enter" || ev.key === " ";  // what it asks
  if (!step && !pressed && ev.key !== "Escape") return;              // the page's own key
  ev.preventDefault();                                               // taken here: neither scrolled nor mapped
  const page = Math.max(1, Math.floor(at.body.clientHeight / el.offsetHeight) - 1);  // the lines in view, less one
  if (step) return move(at, el, step(page));                         // the keys to another number
  if (!pressed) return leave(at);                                    // Esc
  if (!ev.repeat) press(at, el, ev.shiftKey);                        // a key held down presses once
}

/**
 * Esc: the mark goes, and the keys with it when they came for the mark alone; with no mark, the keys go back.
 * @param {object} at the place
 */
function leave(at) {
  const stay = at.mark !== null && !at.lent;                         // marked by keys: the next Esc leaves
  unmark(at);                                                        // no first line any more
  if (stay) return;                                                  // the person goes on from here
  const seen = document.getElementById("term").offsetHeight > 0;     // the session, unless it is out of sight
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: seen ? at.back : "list" }));  // routed by js/main
}

/**
 * The keys to the number `by` lines away, at most to the first or the last.
 * @param {object} at the place
 * @param {HTMLElement} el the number with the keys
 * @param {number} by lines down, negative up
 */
function move(at, el, by) {
  const all = numbers(at), to = Math.min(all.length - 1, Math.max(0, all.indexOf(el) + by));  // inside the file
  enter(at, all[to]);                                                // in view
}

/**
 * A number pressed. Without Shift: that line, and any mark goes. With Shift: the first is marked and takes the keys (so
 * that Esc drops the mark and never reaches the session), the second gives the range; one of another file, or of the
 * other side, is a first one again.
 * @param {object} at the place
 * @param {HTMLElement} el the gutter
 * @param {boolean} shift Shift held
 */
function press(at, el, shift) {
  const { line: own, old, file } = el.dataset, line = Number(own);   // this one
  const from = marked(at), one = from && from.dataset.file === file && from.dataset.old === old;  // one range with it
  if (shift && !one) {                                               // the range's first line
    at.mark = keyOf(el);                                             // waits for its second
    at.lent = !keysIn(at);                                           // the pointer's: the keys come for it alone
    show(at);                                                        // lit
    return enter(at, el, true);                                      // the keys with it
  }
  unmark(at);                                                        // spent, or dropped
  const range = shift ? { first: Number(from.dataset.line), last: line } : { first: line };  // the two in either order, or one
  inputText.put("reference", sendCommand("reference", { path: file || at.path, ...range, ...(old ? { old: true } : {}) }));
}

/**
 * The marked number, as drawn now, or null.
 * @param {object} at the place
 * @returns {HTMLElement|null} its gutter
 */
function marked(at) {
  return at.mark === null ? null : numbers(at).find((el) => keyOf(el) === at.mark) || null;  // compared, never looked up
}

/**
 * The mark gone.
 * @param {object} at the place
 */
function unmark(at) {
  at.mark = null;                                                    // no first line
  show(at);                                                          // its box dark again
}

/**
 * The marked number lit, no other.
 * @param {object} at the place
 */
function show(at) {
  if (!at.block) return;                                             // nothing drawn
  const now = marked(at);                                            // the one that waits
  for (const el of at.block.querySelectorAll(".gutter.marked")) {    // the last one
    el.classList.remove("marked");                                   // dark again
    write(el, { "aria-pressed": null });                             // and an ordinary one to a reader
  }
  if (now) now.classList.add("marked");                              // this one
  if (now) write(now, { "aria-pressed": true });                     // waiting for its second line
}

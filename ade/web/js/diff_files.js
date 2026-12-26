// The Diff tab's files: under the index every file is a head (fold mark,
// path, tag, counts, and the control that opens the file beside the session) with its lines folded at first. A
// click, ↵ or Space on a head sends `diff-unfold`. Which files are unfolded is the view's (`state.view.unfolded`): a
// press is drawn at once, the next push draws what the view keeps, and a refusal is said and drawn again from the
// state. An unfolded file's lines are fetched with `file-diff` once it is in view and its lines are stale (never
// while the tab is hidden), one file at a time; it shows `panels.diff.shown.lines` of the lines the page holds, then
// `… n more lines`, a control that shows as many more (the backend's own cut, dim, comes after the last one). How
// many lines a file shows is kept per path while the panel lists it. The column keeps its place across every redraw
// by a head's offset: the head an index entry brought to the top, else the file at the column's top.
// A screen reader is given each file as a group: its head, a button that says whether it is unfolded, then the control
// that opens the file (a button holds no other, so the group owns it), then the lines.
// A press on a line's number puts its place in the session's input, on both sides of the change (`js/line_ref`).
import { many } from "./aloud.js";                                   // how many, in words
import { sendCommand } from "./api.js";                              // the one way out
import { idOf, write } from "./aria.js";                             // what a reader is told
import { div, fileIcon, fileSaid, fillLines, tag } from "./diff.js"; // the tab's builders (function declarations)
import { refused, say } from "./keymenu.js";                         // a refusal, said with its name once
import { control, counts, icon, span } from "./look.js";             // the look's small builders
import * as panels from "./panels.js";                              // `open-file`, closing an open panel first
import * as paneMenu from "./pane_menu.js";                         // the menu of a head
import { hold } from "./pointed.js";                                 // the highlighted file (`o`)
import * as lineRef from "./line_ref.js";                            // the lines' numbers, pressed
import { getState } from "./store.js";                               // the view as last pushed

const OPEN = "Open the file beside the session";                     // the head's control: its hint and name
const lines = new Map();                                             // path → {answer, version}: lines fetched
const shown = new Map();                                             // path → lines shown, while the panel lists it
let scroller = null;                                                 // the tab's column
let session = null;                                                  // the selected row's key the lines are for
let version = 0;                                                     // bumped by every new panel: lines go stale
let busy = false;                                                    // one fetch at a time, in the column's order
let step = 0;                                                        // lines shown at a time, as pushed
let unfolded = new Set();                                            // the paths drawn open (pushed, or pressed)
let pinned = null;                                                   // the path an index entry brought to the top

/**
 * Take the tab's column: lines are fetched as it scrolls and when it is shown or resized; the person's own wheel or
 * press lets go of the head an index entry brought to the top.
 * @param {HTMLElement} el the column (`.diff-scroll`)
 */
export function attach(el) {
  scroller = el;                                                     // where the heads are drawn
  lineRef.mountTab(el);                                              // its lines' numbers answer the pointer and the keys
  el.addEventListener("scroll", () => fetchVisible());               // scrolled: what came into view
  new ResizeObserver(() => fetchVisible()).observe(el);              // shown (the tab) or resized
  for (const kind of ["wheel", "pointerdown"]) {                     // the person moves the column or presses in it
    el.addEventListener(kind, () => { pinned = null; }, { passive: true });  // the top is theirs again
  }
}

/**
 * Another session is selected: nothing of the old one's lines, counts or place is kept.
 * @param {string|null} key the selected row's key
 */
export function reset(key) {
  session = key;                                                     // the lines are for this one now
  lines.clear();                                                     // no line of the other checkout
  shown.clear();                                                     // nor its counts
  pinned = null;                                                     // nor its place
}

/**
 * A new panel: every file's lines go stale (read again once in view), the shown counts of files it no longer lists
 * are forgotten, and the pushed unfolded files are those drawn open.
 * @param {object|null} panel `model/state.DiffPanel`, null when no session is selected
 * @param {string[]} paths `state.view.unfolded`
 */
export function renew(panel, paths) {
  version += 1;                                                      // every file's lines read again
  step = panel ? panel.shown.lines : 0;                              // as pushed
  unfolded = new Set(paths);                                         // the view's
  const listed = new Set(panel ? [...panel.first, ...panel.second].map((file) => file.path) : []);  // its files
  for (const path of [...shown.keys()]) if (!listed.has(path)) shown.delete(path);  // kept while listed
}

/**
 * The files of one group, one section each: a 28 px head and its lines, folded unless the view lists the file.
 * @param {object[]} entries `FileState` of one group
 * @returns {HTMLElement} the sections
 */
export function heads(entries) {
  const el = div("diff-files");                                      // 16 px under the index
  for (const file of entries) el.append(section(file));              // in git's order
  return el;                                                         // placed by the caller
}

/**
 * Unfold the file of an index entry (never fold it) and bring its head to the column's top, kept there while lines
 * come above or under it, until the person scrolls or presses in the column.
 * @param {string} path the file, relative to the checkout
 */
export function reveal(path) {
  const el = find(path);                                             // its section
  if (!el) return;                                                   // not drawn
  pinned = path;                                                     // the column is kept on it
  place(el, 0);                                                      // its head at the top
  if (unfolded.has(path)) fetchVisible(); else press(path);          // its lines, or unfolded first
}

/**
 * Draw the heads open or folded as the pushed view lists them; no line is read again for it.
 * @param {string[]} paths `state.view.unfolded`
 */
export function refold(paths) {
  const keep = anchor();                                             // the column's place
  unfolded = new Set(paths);                                         // the view's
  for (const el of sections()) open(el, unfolded.has(el.dataset.path));  // each head
  settle(keep);                                                      // in place; lines in view fetched
}

/**
 * Where the column is before a redraw: the head it is kept on and that head's offset from the column's top (none at
 * the very top: the summary and the index stay in view), its scroll as a number, and the head, or the line's number, that has the focus.
 * @returns {{path: string|null, offset: number, top: number, focus: string|null, number: string|null}} the place
 */
export function anchor() {
  const top = scroller.getBoundingClientRect().top;                  // the column's top edge
  const focused = document.activeElement && document.activeElement.classList.contains("diff-head");  // a head?
  const focus = focused ? document.activeElement.parentElement.dataset.path : null;  // its file
  const number = lineRef.tabKeys();                                  // or a line's number
  if (pinned) return { path: pinned, offset: 0, top: scroller.scrollTop, focus, number };  // brought to the top: kept
  const el = scroller.scrollTop > 0 ? sections().find((s) => !s.hidden && s.getBoundingClientRect().bottom > top) : null;
  const offset = el ? el.firstChild.getBoundingClientRect().top - top : 0;  // the file at the top, its head's offset
  return { path: el ? el.dataset.path : null, offset, top: scroller.scrollTop, focus, number };  // as it is now
}

/**
 * Put the column back in place after a redraw (`anchor()`'s), give the focus back to its head, and fetch the lines
 * now in view.
 * @param {{path: string|null, offset: number, top: number, focus: string|null}} keep the place before
 */
export function settle(keep) {
  const el = keep.path ? find(keep.path) : null;                     // the head it was kept on
  if (el) place(el, keep.offset); else scroller.scrollTop = keep.top;  // by its offset, else by the number
  const focus = keep.focus ? find(keep.focus) : null;                // the head that had the focus
  if (focus && document.activeElement !== focus.firstChild) focus.firstChild.focus({ preventScroll: true });
  lineRef.giveTab(keep.number || null);                              // or its line's number
  fetchVisible();                                                    // the lines of what is in view
}

/**
 * One file's section: its head and its lines; open as the view says.
 * @param {object} file a `FileState`
 * @returns {HTMLElement} the section
 */
function section(file) {
  const el = div("diff-file");                                       // one file
  el.dataset.path = file.path;                                       // found again when its lines arrive
  if (file.drawable) el.dataset.drawable = "";                       // binary, conflict, submodule: the tag says it
  const top = head(file), body = div("diff-lines");                  // head, then lines
  el.append(top, body);                                              // in this order
  write(el, { role: "group", "aria-label": file.path,                // one file, to a reader
    "aria-owns": `${idOf(top.lastChild)} ${idOf(body)}` });          // its control beside the head, then the lines
  open(el, unfolded.has(file.path));                                 // folded at first
  return el;                                                         // placed by the caller
}

/**
 * A file's head: fold mark, path, tag, counts, and the control that opens it beside the session. Focusable; a click,
 * ↵ or Space folds or unfolds it; the pointer resting on it makes it the highlighted file of `o`.
 * @param {object} file a `FileState`
 * @returns {HTMLElement} the head
 */
function head(file) {
  const el = div("diff-head");                                       // 28 px, bold
  el.tabIndex = 0;                                                   // focusable: ↵ and Space reach it
  write(el, { role: "button", "aria-label": fileSaid(file), "aria-description": "" });  // read as a button, once
  el.title = file.path;                                              // the whole path, on hover
  el.append(span("fold-mark"), span("path", file.path), tag(file), counts(file.counts), opener(file));
  el.addEventListener("click", () => press(file.path));              // fold or unfold
  el.addEventListener("keydown", (event) => onKey(event, file.path));  // ↵, Space
  paneMenu.heading(el, file);                                        // a right press: the file's menu
  hold(el, file.path);                                               // `o` opens it while the pointer rests here
  return el;                                                         // placed by the caller
}

/**
 * The head's control: the file's icon, which opens it beside the session; its click never folds the head.
 * @param {object} file a `FileState`
 * @returns {HTMLElement} the control
 */
function opener(file) {
  return control(fileIcon(file.file_kind), OPEN, (event) => {        // the same place on every head
    event.stopPropagation();                                         // the head is not pressed too
    panels.openFile({ path: file.path });                            // the file pane
  });
}

/**
 * ↵ or Space on a focused head: pressed, and the default prevented, which the key map reads as taken (↵ never
 * also types in the session; Space never scrolls the column). Every other key and chord is the key map's.
 * @param {KeyboardEvent} event the key
 * @param {string} path the head's file
 */
function onKey(event, path) {
  if (event.key !== "Enter" && event.key !== " ") return;            // the key map's
  if (event.ctrlKey || event.altKey || event.metaKey) return;        // a chord: the key map's too
  event.preventDefault();                                            // taken here
  if (!event.repeat) press(path);                                    // a key held down presses once
}

/**
 * A head pressed: drawn the other way at once and `diff-unfold` sent; the push draws what the view keeps, and a
 * refusal is said and drawn again from the state.
 * @param {string} path the head's file
 */
function press(path) {
  const now = !unfolded.has(path);                                   // the other way, as drawn
  const sent = sendCommand("diff-unfold", { path, unfolded: now });  // asked first
  turn(path, now);                                                   // drawn at once; its lines fetched once in view
  sent.then((answer) => {                                            // the table's answer
    if (answer.ok) return;                                           // the push follows
    say(refused("diff-unfold", answer.error));                       // said
    const state = getState();                                        // as last pushed
    refold(state ? state.view.unfolded : []);                        // drawn again from it
  });
}

/**
 * Draw one file open or folded, the column kept in place.
 * @param {string} path the file
 * @param {boolean} now open after this
 */
function turn(path, now) {
  const keep = anchor();                                             // the column's place
  if (now) unfolded.add(path); else unfolded.delete(path);           // as drawn
  const el = find(path);                                             // its section
  if (el) open(el, now);                                             // its head and lines
  settle(keep);                                                      // in place; its lines fetched once in view
}

/**
 * Open or fold one section: the mark, the state read by a reader, the lines (those fetched, or none).
 * @param {HTMLElement} el a `.diff-file`
 * @param {boolean} now open after this
 */
function open(el, now) {
  const was = el.classList.contains("unfolded");                     // open before
  el.classList.toggle("unfolded", now);                              // as asked
  write(el.firstChild, { "aria-expanded": now });                    // said to a reader
  el.firstChild.firstChild.replaceChildren(icon(now ? "chevron-down" : "chevron-right"));  // the fold mark
  if (!now) return el.lastChild.replaceChildren();                   // folded: no line drawn
  const known = lines.get(el.dataset.path);                          // fetched for this or an earlier panel?
  if (known && !was) fill(el, known.answer);                         // shown until read again
}

/**
 * Draw a `file-diff` answer into a section: the first lines the page shows of it, then `… n more lines` when it
 * holds more; once every line is shown, the note and the backend's cut as `fillLines` draws them.
 * @param {HTMLElement} el a `.diff-file`
 * @param {{ok: boolean, result?: object, error?: string}} answer the table's answer
 */
function fill(el, answer) {
  const had = lineRef.hasKeys(true), numbered = lineRef.sided(el.dataset.path);  // the keys on a line; both its numbers
  const count = shown.get(el.dataset.path) || step;                  // shown so far
  const held = answer.ok ? answer.result.lines.length : 0;           // what the page holds
  if (held <= count) fillLines(el.lastChild, answer, " ", numbered, true);  // all of it, as the tab always drew it
  else fillPart(el, answer, count, numbered);                        // or the first of it
  lineRef.drawnTab(session, had);                                    // its mark and the keys, where they were
}

/**
 * Draw the first lines of an answer that holds more, then the control that shows the next ones.
 * @param {HTMLElement} el a `.diff-file`
 * @param {{ok: boolean, result: object}} answer the table's answer
 * @param {number} count how many lines
 * @param {function(number, string, boolean): HTMLElement} numbered a line's gutter
 */
function fillPart(el, answer, count, numbered) {
  const held = answer.result.lines.length;                           // what the page holds
  const part = { ...answer.result, lines: answer.result.lines.slice(0, count), note: null, cut: false };  // the first
  fillLines(el.lastChild, { ok: true, result: part }, " ", numbered, true);  // drawn as lines are
  el.lastChild.append(more(el, held - count, answer));               // then the control
}

/**
 * `… n more lines`: a control (not the backend's dim cut) that shows `step` more of what the page holds.
 * @param {HTMLElement} el the section
 * @param {number} left the lines held and not shown
 * @param {object} answer the answer drawn
 * @returns {HTMLElement} the control's line
 */
function more(el, left, answer) {
  const line = div("diff-page", `… ${left} more lines`);             // the Diff tab's role, pressable
  write(line, { role: "button", "aria-label": many(left, "more line") });  // read as a button, in words
  line.addEventListener("click", () => {                             // shows more
    shown.set(el.dataset.path, (shown.get(el.dataset.path) || step) + step);  // kept while listed
    fill(el, answer);                                                // drawn again, longer
  });
  return line;                                                       // placed by the caller
}

/**
 * Fetch the lines of the first unfolded file in view whose lines are not fresh for this panel, one file at a time:
 * an answer makes its section taller, which may push the next ones out of view, so each fetch is chosen after the
 * last. Nothing while the tab is hidden.
 */
function fetchVisible() {
  if (busy || !scroller) return;                                     // one at a time; not attached
  const view = scroller.getBoundingClientRect();                     // the column's visible box
  if (!view.height) return;                                          // the tab is hidden: nothing is in view
  const next = sections().find((el) => {                             // in the column's order
    if (el.hidden || !el.classList.contains("unfolded") || !("drawable" in el.dataset)) return false;  // filtered out,
                                                                     // folded, or no lines
    const box = el.getBoundingClientRect(), known = lines.get(el.dataset.path);  // where it is; fetched before?
    return box.top < view.bottom && box.bottom > view.top && !(known && known.version === version);  // in view, stale
  });
  if (next) fetchLines(next.dataset.path);                           // the first one
}

/**
 * Fetch one file's lines with `file-diff` and draw them in its section when it is open and still the same
 * session's, the column kept in place; then the next file in view.
 * @param {string} path the file, relative to the checkout
 */
async function fetchLines(path) {
  const forSession = session, forVersion = version;                  // what the answer is for
  busy = true;                                                       // the next waits for this one
  const answer = await sendCommand("file-diff", { session: forSession, path });  // `{ok, result}` or the error
  busy = false;                                                      // done
  if (session !== forSession) return fetchVisible();                 // another session since: dropped
  lines.set(path, { answer, version: forVersion });                  // kept; read again when the panel changes
  const keep = anchor(), el = find(path);                            // the place; its section now
  if (el && el.classList.contains("unfolded")) fill(el, answer);     // drawn when open
  settle(keep);                                                      // in place; the next one in view
}

/**
 * Every file's section in the column, in order.
 * @returns {HTMLElement[]} the `.diff-file` elements
 */
function sections() {
  return [...scroller.querySelectorAll(".diff-file")];               // both groups
}

/**
 * The section of one file, or null.
 * @param {string} path the file
 * @returns {HTMLElement|null} its `.diff-file`
 */
function find(path) {
  return sections().find((el) => el.dataset.path === path) || null;  // paths are unique in a panel
}

/**
 * Scroll the column so that a section's head is `offset` pixels under its top.
 * @param {HTMLElement} el a `.diff-file`
 * @param {number} offset px under the column's top
 */
function place(el, offset) {
  scroller.scrollTop += el.firstChild.getBoundingClientRect().top - scroller.getBoundingClientRect().top - offset;
}

// The list under the Files head (the Files switch): the git worktrees of the selected session's repository, then the
// other checkouts the session worked in, opened by a left press on the head's icon (the branch's, or `folders` where
// there is no branch: `fromIcon`), the pushed list when there is one, else the list read then. While the branch's
// name is hidden the list ends with one row «show the branch's name» (not a folder), which shows it again. One
// row a folder: its folder as the person reads it (cut in its middle when long), its branch (cut so too) or short commit (none for
// a checkout worked in), and a dim word on the session's own, which comes first, and on each checkout worked in; the
// row chosen is inverse, as a list's chosen row is, and starts on the folder shown.
// Its keys are the strip list's (`js/strip_more`), whole: while it is open the focus is in the list; Esc closes it
// and reaches neither the session nor the key map; a plain key goes nowhere; a chord with Ctrl or Alt closes it and
// goes on; a press elsewhere, of any button, is consumed and closes it (a right press's context menu too: it shows or
// hides nothing, and the browser's menu does not open). To that: ↑ ↓ move the choice, ↵ picks it. Opening it sends
// one `worktrees` (the list read now: a worktree an agent made since is there). The page decides nothing: which
// worktrees, their order, their words and which is shown are the backend's; which may be picked too.
// With fewer than two worktrees pushed, the left press on the icon sends `worktrees` and draws its answer: a list of
// one with one worktree. A read that answers no row, or is refused, still opens the list while the name is hidden: the
// name's row alone, so that a failed read never leaves the name hidden for good. A right press on the branch is not
// this module's: it shows or hides the name (`js/files`).
// A screen reader is given a list of choices and the one its keys are on. While the list is open a push draws it again
// only when it differs (`changed`): a row built again is read again.
import { listed, point, write } from "./aria.js";                    // what a reader is told
import { sendCommand } from "./api.js";                              // the one way out
import { refused, say } from "./keymenu.js";                         // a refused read, said once
import { span } from "./look.js";                                    // the look's small builders
import { fitBranch, fitMiddle } from "./middle_cut.js";              // a long folder or branch cut in its middle
import { changed } from "./same.js";                                 // what was drawn last
import { makeList } from "./scroll.js";                              // no native scroll bar

const parts = { box: null, list: null, pick: null };                // built once; what a pick does
const state = { open: false, back: null, down: null, rows: [], word: "", worked: "", session: null, cursor: 0,
  swallow: false, pressed: null, pushed: [], read: null, nameRow: false };  // open; the focus; the rows drawn, as
                                                                     // pushed and as a press read them; both words;
                                                                     // the name's row while the name is hidden
const SHOW_NAME = "show the branch's name";                          // that row's words

/**
 * Build the list inside the Files region, once, hidden.
 * @param {HTMLElement} region the Files region (`#files`), under whose head the list opens
 * @param {function(object): void} pick what a pick does (`worktree`, or `toggle-branch` for the name's row, through
 *   the Files module's own send)
 */
export function mount(region, pick) {
  parts.pick = pick;                                                 // the Files module's
  parts.box = document.createElement("div");                         // the list's box
  parts.box.className = "wt-list";                                   // under the head (files.css)
  parts.box.tabIndex = -1;                                           // takes the focus while open
  parts.box.hidden = true;                                           // until the folder is clicked
  const body = document.createElement("div");                        // the rows and their `… n more`
  body.className = "wt-rows";                                        // at most eight rows high
  write(parts.box, { role: "listbox", "aria-label": "Worktrees and folders" });  // choices, to a reader
  parts.box.append(body);                                            // in the box
  region.append(parts.box);                                          // inside the Files region
  parts.list = makeList(body);                                       // scrolls by the wheel
  parts.box.addEventListener("pointerdown", (ev) => { state.pressed = ev.button === 0 ? indexAt(ev) : null; });
  parts.box.addEventListener("pointerup", (ev) => {                  // the same row under it: a press
    const index = ev.button === 0 ? indexAt(ev) : null;              // by its place in the list
    if (index !== null && index === state.pressed) choose(index);    // picked, and the list closes
    state.pressed = null;                                            // used
  });
  window.addEventListener("keydown", onKey, true);                   // before the page's own listeners
  for (const kind of ["pointerdown", "pointerup", "mousedown", "mouseup", "click", "contextmenu"]) {
    window.addEventListener(kind, onPointer, true);                  // a press elsewhere, consumed whole
  }
}

/**
 * The selected session's list as pushed (`panels.files.worktrees`); drawn while open, closed when none is left.
 * @param {object|null} worktrees `model/worktree_state.WorktreesState`, or null (one worktree)
 * @param {string|null} session the selected row's key, for `worktrees`
 */
export function render(worktrees, session) {
  if (session !== state.session) close();                            // another session: its list is not this one
  state.session = session;                                           // kept for the next opening
  state.pushed = worktrees ? worktrees.rows : [];                    // the own first; none under two
  if (worktrees) state.word = worktrees.own_word;                    // the own row's dim word, as last pushed
  if (worktrees) state.worked = worktrees.worked_word || "";         // a worked-in row's, kept the same way
  state.rows = state.pushed.length || !state.read ? state.pushed : state.read;  // pushed, or as a press read them
  if (!state.open) return;                                           // nothing drawn while closed
  if ((!state.rows.length && !state.nameRow) || (state.rows.length < 2 && !state.read)) return close();  // nothing now
  state.cursor = Math.min(state.cursor, total() - 1);                // a row may have gone
  if (changed("worktrees", drawn())) draw();                         // drawn again, when it differs
}

/**
 * Open the list (or close it when open), the choice on the worktree shown; one `worktrees` is sent.
 */
export function toggle() {
  if (state.open) return close();                                    // a second click closes
  if (state.pushed.length < 2 || !state.session) return;             // nothing behind the folder
  state.rows = state.pushed;                                         // the list as pushed
  show();                                                            // under the head, the focus in it
  sendCommand("worktrees", { session: state.session });              // read now; the pushed list follows
}

/**
 * A left press on the head's icon: an open list closes; two pushed rows or more open as `toggle` opens them; else the
 * list is read now (a list of one with one worktree; the name's row alone while the name is hidden).
 */
export function fromIcon() {
  if (state.open) return close();                                    // a second press closes
  if (state.pushed.length >= 2) return toggle();                     // the pushed list
  read();                                                            // read now
}

/**
 * Whether the branch's name is hidden (and known): the list then ends with «show the branch's name». Called by the
 * Files module before each `render`.
 * @param {boolean} hidden the name hidden
 */
export function nameHidden(hidden) {
  state.nameRow = !!hidden;                                          // drawn at the next draw
}

/**
 * Send `worktrees` and open the list on its answer; open already, it is drawn again. A refusal is said. With no row
 * read, nothing opens unless the name is hidden: then the name's row alone.
 */
function read() {
  const session = state.session;                                     // the session pressed for
  if (!session) return;                                              // none selected
  sendCommand("worktrees", { session }).then((answer) => {           // the list read now
    if (!answer.ok) say(refused("worktrees", answer.error));         // said
    const rows = answer.ok ? answer.result : [];                     // a refusal reads nothing
    if (session !== state.session || (!rows.length && !state.nameRow)) return;  // nothing to open
    state.read = rows;                                               // as read, while the list is open
    state.rows = state.pushed.length ? state.pushed : state.read;    // the pushed list when there is one
    if (state.open) return draw();                                   // open already: drawn again
    show();                                                          // under the head, the focus in it
  });
}

/**
 * How many rows the open list holds: its folders, and the name's row while the name is hidden.
 * @returns {number} the count
 */
function total() {
  return state.rows.length + (state.nameRow ? 1 : 0);                // the last one may be the name's
}

/**
 * Open the box on the rows set, the choice on the worktree shown, the focus in it (where it was is kept for the close).
 */
function show() {
  state.back = state.down || document.activeElement;                 // where the focus was before the press
  state.open = true;                                                 // from now on
  state.cursor = Math.max(0, state.rows.findIndex((r) => r.picked)); // the worktree shown
  parts.box.hidden = false;                                          // under the head
  draw();                                                            // its rows
  parts.box.focus({ preventScroll: true });                          // out of the terminal
}

/**
 * Close the list; the focus goes back where it was when it opened.
 */
export function close() {
  if (!state.open) return;                                           // closed already
  state.open = false;                                                // from now on
  state.read = null;                                                 // a right press's rows go with it
  state.rows = state.pushed;                                         // the pushed list again
  parts.box.hidden = true;                                           // gone
  const back = state.back;                                           // the focus before
  state.back = null;                                                 // used
  if (back && back.isConnected && typeof back.focus === "function") back.focus({ preventScroll: true });
}

/**
 * Every input of the open list's rows, its width too (a folder is cut to it).
 * @returns {Array} plain values
 */
function drawn() {
  return [state.rows, state.nameRow, state.cursor, state.word, state.worked, parts.box.clientWidth];  // as drawn
}

/**
 * The open list's rows, drawn anew (a handful of rows), each folder fitted to its line once placed; which one the keys
 * are on, told a reader.
 */
function draw() {
  const rows = state.rows.map((item, index) => row(item, index));    // in the backend's order
  const all = state.nameRow ? [...rows, nameRow(rows.length)] : rows;  // the name's row last
  changed("worktrees", drawn());                                     // kept, for the next push
  listed(all, "on");                                                 // each its place, the choice
  point(parts.box, all[state.cursor]);                               // the keys are on it
  parts.list.setRows(all);                                           // placed; `… n more` under eight
  rows.forEach((el, index) => {                                      // the branch first: the folder has what it leaves
    fitBranch(el.children[1], state.rows[index].branch || "", "");   // `feat…nd-1`
    fitMiddle(el.firstChild, "", state.rows[index].shown, "");       // `~/…/name`
  });
}

/**
 * The list's last row while the branch's name is hidden: its words; chosen, inverse; picked, the name shown.
 * @param {number} index its place, after every folder
 * @returns {HTMLElement} the row
 */
function nameRow(index) {
  const el = document.createElement("div");                          // one line, no folder
  el.className = `wt-name${index === state.cursor ? " on" : ""}`;    // the choice, inverse
  el.textContent = SHOW_NAME;                                        // what a pick does
  return el;                                                         // placed by the list
}

/**
 * One row: the folder, the branch, the own's or a worked-in checkout's dim word; the chosen one inverse.
 * @param {object} item `WorktreeState`
 * @param {number} index its place
 * @returns {HTMLElement} the row
 */
function row(item, index) {
  const el = document.createElement("div");                          // one line
  el.className = `wt-row${index === state.cursor ? " on" : ""}`;     // the choice, inverse
  el.dataset.folder = item.folder;                                   // read by the harness
  const folder = span("wt-folder");                                  // fitted once placed (`draw`)
  folder.title = item.shown;                                         // whole on hover
  const branch = span("wt-branch", item.branch);                     // fitted then too
  branch.title = item.branch || "";                                  // whole on hover
  el.append(folder, branch);                                         // the folder, the branch
  if (item.own) el.append(span("dim", state.word));                  // the session's own, said in a word
  if (item.worked) el.append(span("dim", state.worked));             // a checkout worked in, said in a word
  const words = [item.shown, item.branch, item.own ? state.word : "", item.worked ? state.worked : ""];  // apart
  return write(el, { "aria-label": words.filter(Boolean).join(", ") });  // placed by the list
}

/**
 * The row under the pointer, by its place, or null outside every row.
 * @param {PointerEvent} ev the press or its release
 * @returns {number|null} its index
 */
function indexAt(ev) {
  const hit = document.elementFromPoint(ev.clientX, ev.clientY);     // what is under the pointer now
  const el = hit && hit.closest("#files .wt-list .wt-row, #files .wt-list .wt-name");  // its row
  if (el && el.classList.contains("wt-name")) return state.rows.length;  // the name's, after every folder
  return el ? state.rows.findIndex((r) => r.folder === el.dataset.folder) : null;  // by its folder
}

/**
 * A row picked: the list closes (the focus back), then the Files module sends `worktree` (`toggle-branch` for the
 * name's row, handed over as `{showName: true}`).
 * @param {number} index the row's place
 */
function choose(index) {
  const item = state.nameRow && index === state.rows.length ? { showName: true } : state.rows[index];  // what it is
  close();                                                           // the focus back first
  if (item) parts.pick(item);                                        // its folder, or the own
}

/**
 * A key while the list is open: ↑ ↓ move the choice, ↵ picks it, Esc closes; any other plain key goes nowhere; a
 * chord closes it and goes on.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!state.open) return void (state.down = null);                  // the page's keys as always; no press opens it now
  const chord = event.ctrlKey || event.altKey || event.metaKey;      // zoom, the reserved chord, the browser's
  if (chord) return close();                                         // closed; the chord acts as anywhere else
  event.preventDefault();                                            // nothing typed, nothing scrolled
  event.stopImmediatePropagation();                                  // no panel, no widget, no key map
  if (event.key === "Escape") return close();                        // never the session's, never `page:back`
  if (event.key === "Enter") return choose(state.cursor);            // picked
  const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];             // a move, or nothing
  if (!step) return;                                                 // any other key: nothing
  state.cursor = Math.max(0, Math.min(total() - 1, state.cursor + step));  // within the list, the name's row too
  draw();                                                            // the choice moved
}

/**
 * Every press: where the focus was before it moved. While the list is open, a press inside it is its own; a press
 * anywhere else, of any button, is consumed whole (down, up, click and a right press's context menu: nobody else
 * hears it, the browser's menu does not open) and the list closes.
 * @param {Event} event a pointer or mouse event
 */
function onPointer(event) {
  if (event.type === "pointerdown") {                                // a new press
    state.down = document.activeElement;                             // before the press moves the focus
    state.swallow = state.open && !parts.box.contains(event.target); // elsewhere, while open
  }
  if (!state.swallow) return;                                        // a press of the list, or none
  close();                                                           // the list goes (the focus back)
  event.preventDefault();                                            // no focus moved, no default action
  event.stopImmediatePropagation();                                  // nobody else hears it
}

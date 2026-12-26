// The file pane in `#filepane`: the open file's diff (`file-diff`) when it is changed, else its text (`file`),
// read-only, as `state.panels.file` says. A file of `model/file_views` has a second view, formatted (`file-formatted`,
// drawn by whom the answer names, `js/drawers`: this module knows no view): its kind's setting says which of the two is shown, and the switch in the head, there for a
// file of the table alone, goes to the other and keeps the place (`js/file_place`); its icon and its hint are what a
// click shows. The key does the same (`js/file_views`), and so does the menu of a right press (`js/pane_menu`). One that cannot be
// formatted is shown as its text, under a dim line that says why, its switch fainter. A press in the pane gives the
// file the keys: the body takes the focus, so that the keys that scroll, ↓ and ↑ among them, go on scrolling it, and
// keeps it from one view to the other; the list's other keys work there as before. A file that is not text is asked
// for as a picture (`js/picture`), and named when it is none, with what can be done with it instead (`js/file_offers`),
// as a text too long to be shown whole has it.
// The region and its 16 px gutter `#handle-file` are shown and hidden by `js/layout` alone, from `state.view.file` and
// the narrow rule (one owner); this module draws inside. The head draws the open file's kind (`panels.file.file_kind`,
// in its kind's colour; with none, the plain file) and says the path; the copy (`js/file_copy`, `copy`) puts
// the open file's whole text in the clipboard, the selected row's key and the path read at the press as `render` reads
// them, and answers on itself: once written, its icon is `check` for 1.5 s (in the accent, accent.css), then
// `copy` again; a press clears the check and its time at its start, so a press again while it shows starts the 1.5 s
// again and a refusal shows none (the message line says why); an answer that comes after another file was opened still
// copies and shows the check; the control left of the close (`x`) shows the file alone or brings the session back
// (`centre`): the file's column widening to the left, `panel-right-open`, while the session is shown, and
// `panel-right-close` while the file is alone (the pane is the window's right column); the close sends `close-file` (the
// HAIDES mark stands in the window's top bar, `js/topbar`, never here). The edge peek's right edge (`js/peek`) has the
// file a fold put away drawn here as a look (`peek`, `unpeek`): `peek.css` hides the switch, the copy, `×` and «file
// alone» then. The lines are fetched again when the file, its mode, its view, the selection or the Diff tab's panel
// changes (the checkout changed); a long file stays capped as the backend capped it; another file starts at its top. A
// failure (or «not built») is said as the table answered it.
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import * as paneKeys from "./pane_keys.js";                         // who had the keys before a file took its place
import * as panels from "./panels.js";                              // `centre`, closing an open panel first
import { div, fileIcon, fillLines } from "./diff.js";                // the file icon; a diff's lines (shared)
import * as drawers from "./drawers.js";                             // who draws a formatted view
import { copyFile } from "./file_copy.js";                          // the copy control's press
import { offers } from "./file_offers.js";                           // a file that cannot be shown, or not whole
import { lineAtTop, toLine } from "./file_place.js";                 // the place kept from one view to the other
import * as fileViews from "./file_views.js";                       // a file's two views: which, and the other
import { refused, say } from "./keymenu.js";                         // a refusal, said with its name once
import * as paneMenu from "./pane_menu.js";                         // a right press on the file, Ctrl+click on its name
import { inSight } from "./in_sight.js";                             // a line that is on the screen
import * as lineRef from "./line_ref.js";                            // the lines' numbers, pressed
import { coloured, control, icon, span } from "./look.js";           // the look's small builders
import { pictureOf } from "./picture.js";                            // a file that is a picture
import { getState, subscribe } from "./store.js";                    // the pushed state; every one

const COPY = "Copy the file";                                        // the copy's hint and name
const ALONE = "Show the file alone";                                 // the control's hint, the session shown
const BACK = "Bring the session back";                               // its hint, the file alone
const OPEN = "panel-right-open";                                     // its icon, the session shown: the column widens
const CLOSE = "panel-right-close";                                   // its icon, the file alone: the column narrows
const TEXT = "Show the text";                                        // the switch's hint, the file formatted
const PAGE = "Show it formatted";                                    // its hint, the text shown
const CHECKED_MS = 1500;                                             // how long the copy's check stands
let region = null;                                                   // `#filepane`
let copied = null;                                                   // the copy control
let checkTimer = null;                                               // the check's one timer, or null
let head = null;                                                     // the path
let glyph = null;                                                    // the head's icon: the open file's kind
let glyphKind = "";                                                  // the kind it draws ("" the plain file)
let view = null;                                                     // the switch: a file's other view
let alone = null;                                                    // the control: the file alone, or not
let body = null;                                                     // the lines
let drawn = "";                                                      // what the lines were fetched for
let shown = { file: "", page: false };                               // the file drawn last, and in which view
let formatted = null;                                                // the formatted view that stands there: its answer
                                                                     // as text, and its drawer's `placed`
let asking = 0;                                                      // the last fetch's number: older answers drop

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  region = el;                                                       // shown while a file is open
  const top = div("file-head");                                      // 40 px: icon, path, view, copy, file alone, ×
  head = span("path");                                               // the path, cut with … when narrow
  const close = span("file-close");                                  // 28×28, dim
  close.append(icon("x"));                                           // `x`
  write(close, { role: "button", "aria-label": "Close file", "aria-description": "" });  // read as a button, once
  close.title = "Close file";                                        // its hint
  close.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  close.addEventListener("click", () => { paneKeys.uncover(); sendCommand("close-file"); });  // the shared view closes it
  alone = control(icon(OPEN), ALONE, () => panels.centre().then((answer) => {  // the other way
    if (!answer.ok) say(refused("centre", answer.error));            // refused: said
  }));
  alone.classList.add("file-alone");                                // left of the close (hidden by the narrow rule)
  copied = control(icon("copy"), COPY, pressed);                     // the whole file to the clipboard
  copied.classList.add("file-copy");                                 // right of the path (hidden in the peek)
  view = control(icon("code"), TEXT, flip);                          // a file's other view
  view.classList.add("file-view");                                   // left of the copy (hidden in the peek)
  view.hidden = true;                                                // until such a file is open
  glyph = fileIcon();                                                // a plain file until a kind is pushed
  top.append(glyph, head, view, copied, alone, close);               // left to right
  body = div("file-body");                                           // the lines, scrolled by the wheel
  body.addEventListener("keydown", onArrow);                         // before the page's key map
  body.tabIndex = -1;                                                // takes the keys at a press
  top.addEventListener("click", (event) => { if (!close.contains(event.target)) takeKeys(); });  // a press on the head:
                                                                     // the file's too, but for its ×, which leaves the
                                                                     // keys to who has them
  paneMenu.mount(el, head, body);                                    // a right press anywhere: the file's menu
  lineRef.mount(body);                                               // its numbers answer the pointer and the keys
  el.replaceChildren(top, body);                                     // the pane's two parts
  subscribe(render);                                                 // drawn at every push
}

/**
 * The copy pressed: the open file of the selected row, read now from the pushed state as `render` reads them; any
 * check cleared at once, and shown again once the text is in the clipboard.
 */
function pressed() {
  const state = getState();                                          // the last push
  if (state.view.file === null) return;                              // no open file: nothing to copy
  face(false);                                                       // a press clears the check and its time
  copyFile(state.view.selected, state.view.file).then((ok) => { if (ok) face(true); });  // written: the check
}

/**
 * The copy's icon: the check, its one timer started again, which puts `copy` back after `CHECKED_MS`; or `copy`
 * now, the timer stopped.
 * @param {boolean} check the check shown
 */
function face(check) {
  clearTimeout(checkTimer);                                          // one timer at most
  checkTimer = check ? setTimeout(() => face(false), CHECKED_MS) : null;  // back to `copy` by itself
  const name = check ? "check" : "copy";                             // the icon it shows now
  if (copied.firstChild.dataset.icon !== name) copied.replaceChildren(icon(name));  // swapped only when it changes
}

/**
 * The switch pressed: the open file in its other view, as every file of its kind from now on (`js/file_views`).
 */
function flip() {
  const { file } = getState().panels;                                // the open file's facts, as pushed
  if (file && file.two_views) fileViews.show(file.two_views, file.path);  // the switch is there for such a file alone
}

/**
 * ↓ and ↑ in a file with no numbers to go along (`js/line_ref`): the file's, not the list's. The first branch of a tree
 * in sight takes the keys; with none the browser scrolls, as for PgDn, Space and End.
 * @param {KeyboardEvent} event the key
 */
function onArrow(event) {
  if (event.target !== body || body.tabIndex !== 0 || (event.key !== "ArrowDown" && event.key !== "ArrowUp")
    || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;  // not here
  event.stopPropagation();                                           // no other session
  const first = [...body.querySelectorAll('[role="treeitem"][tabindex]')].find((one) => inSight(one, body));
  if (first) { event.preventDefault(); first.focus({ preventScroll: true }); }  // its own keys from here (its drawer)
}

/**
 * The file has the keys: the focus to its body, which scrolls by them.
 */
function takeKeys() {
  body.focus({ preventScroll: true });                               // where it is scrolled
}

/**
 * A head's control as what a click would do: its icon, its hint and its name.
 * @param {HTMLElement} el the control
 * @param {string} name the icon
 * @param {string} words the hint
 */
function dress(el, name, words) {
  if (el.firstChild.dataset.icon !== name) el.replaceChildren(icon(name));  // swapped only when it changes
  el.title = words;                                                  // on hover
  write(el, { "aria-label": words });                                // read
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  if (!region) return;                                               // not mounted
  const path = state.view.file;                                      // the open file, or null (`js/layout` hides it)
  if (path === null) return closed();                                // `js/layout` hides it
  const panel = state.panels.file && state.panels.file.path === path ? state.panels.file : null;  // its facts
  const kind = (panel && panel.file_kind) || "";                    // its kind, as the backend gave it
  if (kind !== glyphKind) {                                          // another kind: drawn again
    const next = fileIcon(kind);                                     // its glyph and colour
    glyph.replaceWith(next);                                         // in the same place
    glyph = next;                                                    // the one drawn now
    glyphKind = kind;                                                // and its kind
  }
  titled(path);                                                      // the path, as opened
  const hidden = state.view.centre === false;                        // the file alone (the shared view)
  alone.classList.toggle("on", hidden);                              // lit while the session is hidden
  dress(alone, hidden ? CLOSE : OPEN, hidden ? BACK : ALONE);        // the other way
  const page = fileViews.asked(panel);                               // its view
  view.hidden = !(panel && panel.two_views);                         // only a file of the table has two
  switchTo(page, fileViews.reason(path));                            // the other one
  const key = JSON.stringify([state.view.selected, panel, state.panels.diff, page]);  // what the lines depend on
  if (key === drawn) return;                                         // nothing new
  drawn = key;                                                       // fetched for this from now on
  if (!panel) { body.replaceChildren(); formatted = null; lineRef.forget(); return; }  // no facts pushed for it: nothing drawn
  fetchFile(state.view.selected, panel);                             // its diff or its text
}

/**
 * No file is open: nothing of the last one is kept, and the next open fetches its own.
 */
function closed() {
  drawn = "";                                                        // fetched again when reopened
  formatted = null;                                                  // and drawn whole
  lineRef.forget();                                                  // no numbers to press
  fileViews.stays(null, "");                                         // no file that stays text
}

/**
 * The switch as what a click would show; fainter, with the reason as its words, while the file cannot be formatted.
 * @param {boolean} page the file is shown formatted
 * @param {string} why why it stays text, or ""
 */
function switchTo(page, why) {
  view.classList.toggle("idle", Boolean(why));                       // diff.css
  dress(view, page && !why ? "code" : "book-open", why || (page ? TEXT : PAGE));  // the text, the page, or why not
  write(view, { "aria-disabled": why ? true : null });               // and read so
}

/**
 * The head's words: the path, whole on hover; the region is named by it, to a reader.
 * @param {string} path the file, as opened
 */
function titled(path) {
  head.textContent = path;                                           // cut with … when narrow
  head.title = path;                                                 // whole, on hover
  write(region, { "aria-label": `File ${path}` });                   // which one the pane shows
}

/**
 * Draw the file the last fold put away, for the edge peek (`js/peek`): its path, and its lines fetched as
 * the pane fetches them (`file-diff` or `file`) for the selected session. Only while the region is hidden: no file is
 * open, so no push draws over it, and the next real open draws whole.
 * @param {{path: string, mode: string, note: object|null}} facts the answer of `folded-file`
 */
export function peek(facts) {
  if (!region) return;                                               // not mounted
  titled(facts.path);                                                // the path, as put away
  drawn = "";                                                        // the next real open fetches again
  fetchFile(getState().view.selected, facts);                        // its diff or its text
}

/**
 * The peek closed: a fetch still under way is not drawn. The region is hidden again; the next real open draws whole.
 */
export function unpeek() {
  asking += 1;                                                       // a later answer finds another number
}

/**
 * Fetch the file (`read`) and draw it, unless another fetch started since. The numbers of an open file can be pressed
 * (`js/line_ref`); in the edge peek, a look, they are text. The same file drawn again stays where it was scrolled; in
 * its other view it shows the same line; another file starts at its top.
 * @param {string} session the selected row's key
 * @param {{path: string, mode: string, note: object|null}} panel `model/state.FilePaneState`
 */
async function fetchFile(session, panel) {
  const mine = ++asking;                                             // this fetch's number
  const wanted = () => mine === asking;                              // until another file or state
  const { answer, page, why, picture, made } = await read(session, panel, wanted);  // what to draw
  if (mine !== asking) return;                                       // another file or state since: dropped
  const open = getState().view.file === panel.path;                  // not the peek's look
  if (page && made === null) return formatted.placed && formatted.placed();  // it stands there as it is: nothing moves
  const lines = page ? made.el : picture || div("file-lines");       // the file's block
  const numbered = open && !page && !picture;                        // it has numbers to press
  if (!page && !picture) (panel.mode === "diff" ? fillDiff : fillText)(lines, answer, numbered ? lineRef.gutter : undefined);
  fileViews.stays(panel.path, why);                                  // what a press of the switch answers now
  switchTo(fileViews.asked(panel), fileViews.reason(panel.path));    // fainter when it cannot be formatted
  const offered = open && !page && !picture && offers(panel, answer);  // what can be done with one that is not shown
  const under = offered && answer.result.lines.length === 0;         // after the words that name it; over a long text
  const notes = [panel.note && problem(panel.note), !under && offered,  // what the backend said of it
    why && answer.ok && !answer.result.note && div("diff-note", fileViews.reason(panel.path))].filter(Boolean);  // why
  const held = body.contains(document.activeElement), keys = lineRef.hasKeys();  // in the file; on a number of it
  place({ file: `${session}\n${panel.path}`, page }, [...notes, lines, ...(under ? [offered] : [])], made);  // where it was
  const seen = panel.two_views ? (page ? ", formatted" : ", as text") : "";  // which of its two views
  write(body, { role: numbered ? "group" : "document", tabindex: numbered ? -1 : 0,  // Tab stops at a number, or here
    "aria-label": `Contents${seen}` });                              // what a reader is told where the keys are
  if (numbered) lineRef.drawn(lines, session, panel.path, keys);     // its mark and the keys, where they were
  else lineRef.forget();                                             // no numbers to press
  if (held && !body.contains(document.activeElement)) takeKeys();    // the keys stay in the file
  formatted = page ? { file: shown.file, answer: made.alone ? made.answer : null, placed: made.placed } : null;
                                                                     // compared at the next one, if it is all of it
  if (page && made.placed) made.placed();                            // it stands in the pane
}

/**
 * Ask for the file as it is shown: its pieces for the formatted view (`file-formatted`); else, and when it cannot be
 * formatted, its diff (`file-diff`) or its text (`file`). One that is not text is asked for as a picture before
 * anything is drawn, so that what stood there gives its place to the picture at once.
 * @param {string} session the selected row's key
 * @param {object} panel `model/state.FilePaneState`
 * @param {function(): boolean} wanted whether the answer is still waited for: else nothing more is asked
 * @returns {Promise<{answer: object, page: boolean, why: string, picture: ?HTMLElement, made: ?object}>} the answer, the
 *   view it is for, why a file stays text, a picture, the formatted view (`compiled`; null when it stands there already)
 */
async function read(session, panel, wanted) {
  const args = { session, path: panel.path };                        // the file
  const asked = fileViews.asked(panel) ? await sendCommand("file-formatted", args) : null;  // `FormattedState`
  let why = !asked ? "" : asked.ok ? asked.result.why || asked.result.note || "" : asked.error;  // no pieces: its text
  const made = asked && !why && wanted() ? await compiled(session, panel, asked, wanted) : null;  // drawn, off the page
  if (made && made.why) why = made.why;                              // it cannot be drawn after all: its text
  if (asked && (!why || !wanted())) return { answer: asked, page: true, why: "", picture: null, made };  // so; dropped
  const answer = panel.mode === "diff" ? await sendCommand("file-diff", args)  // changed, against HEAD: `FileDiffState`
    : await sendCommand("file", args);                               // `FileTextState`
  const picture = answer.ok && answer.result.note && wanted()        // named, not drawn
    ? await pictureOf(session, panel.path) : null;                   // a picture, or why it is not shown
  return { answer, page: false, why, picture, made: null };          // drawn by the caller
}

/**
 * The formatted view drawn by whom its answer names, not in the page yet; nothing when the same answer stands there and
 * is all that was drawn (`alone`), so that a change elsewhere in the checkout folds no branch and moves nothing.
 * @param {string} session the selected row's key
 * @param {object} panel `model/state.FilePaneState`
 * @param {object} answer the table's answer (`model/state.FormattedState`)
 * @param {function(): boolean} wanted whether it is still waited for
 * @returns {Promise<?{el: HTMLElement, answer: string, why: ?string, keep: ?function, placed: ?function, reach: ?function}>}
 *   the block, the answer as text, and what the drawer answered (`js/drawers`)
 */
async function compiled(session, panel, answer, wanted) {
  const text = JSON.stringify(answer.result), file = `${session}\n${panel.path}`;  // compared whole
  if (shown.page && formatted && formatted.file === file && formatted.answer === text) return null;  // as it stands
  const el = div("file-page");                                       // the file's block
  const hooks = await drawers.draw(el, answer, { path: panel.path, session, body, toText: flip, shown: wanted });
  return { el, answer: text, ...hooks };                             // placed by the caller
}

/**
 * Put what was drawn in the pane, whole: the same file stays where it was scrolled, in its other view it shows the same
 * line, another file starts at its top.
 * @param {{file: string, page: boolean}} next the file (its session and its path) and its view
 * @param {Array<HTMLElement>} parts what it is drawn as
 * @param {?{keep: ?function, reach: ?function}} made the formatted view's own part in it
 */
function place(next, parts, made) {
  const same = next.file === shown.file;                             // drawn again
  const line = same && next.page !== shown.page ? lineAtTop(body) : null;  // the place, before the view goes
  if (same && made && made.keep) made.keep(body);                    // what the last drawing has already: no blank
  body.replaceChildren(...parts);                                    // replaced whole
  if (!same) body.scrollTo(0, 0);                                    // from its first line
  if (made && made.reach && line !== null) made.reach(line);         // a long one is made as it comes into sight
  toLine(body, line);                                                // nothing without a line
  shown = next;                                                      // what stands there now
}

/**
 * A `Problem` of the panel: its message said, its raw text on hover.
 * @param {{kind: string, message: string, raw: string|null}} note what could not be read
 * @returns {HTMLElement} the line
 */
function problem(note) {
  const el = div("problem", note.message);                           // yellow, as written
  if (note.raw) el.title = note.raw;                                 // the raw output, on hover
  return el;                                                         // placed by the caller
}

/**
 * Draw a `file-diff` answer into `el`, with no lead before its text (the Diff tab has one).
 * @param {HTMLElement} el where the lines go
 * @param {{ok: boolean, result?: object, error?: string}} answer the table's answer
 * @param {function(number, string): HTMLElement} [numbered] a gutter whose number can be pressed; left out, plain text
 */
function fillDiff(el, answer, numbered) {
  fillLines(el, answer, "", numbered);                               // `js/diff`'s own
}

/**
 * Draw a `file` answer into `el`: each line numbered in a dim gutter, its pieces in their syntax colours; the note
 * instead of lines, the cut, or the error.
 * @param {HTMLElement} el where the lines go
 * @param {{ok: boolean, result?: object, error?: string}} answer the table's answer
 * @param {function(number, string): HTMLElement} [numbered] a gutter whose number can be pressed; left out, plain text
 */
function fillText(el, answer, numbered) {
  if (!answer.ok) { el.replaceChildren(div("problem", answer.error)); return; }  // a failure (or «not built»), said
  const result = answer.result;                                      // `FileTextState`
  const parts = result.lines.map((pieces, i) => {                    // one line each
    const line = div("dline");                                       // 19 px, as written
    line.append(numbered ? numbered(i + 1, "   ") : span("gutter", `${String(i + 1).padStart(3)}   `));  // its number, dim
    return coloured(line, pieces);                                   // its text; placed below
  });
  if (result.note) parts.push(div("diff-note", result.note));        // a file that is not text, named
  if (result.cut) parts.push(div("diff-more", "… more lines"));      // cut by the backend's cap
  el.replaceChildren(...parts);                                      // replaced whole
}

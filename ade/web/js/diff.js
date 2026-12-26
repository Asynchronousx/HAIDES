// The Diff tab in `#diff-tab`, folded by file: the summary line, the
// index of the first group's files, every file a head with its lines folded at first (`js/diff_files`: the heads,
// their fold, their lines fetched with `file-diff` once unfolded and in view, shown 200 at a time), then the second
// group collapsed, whose files are heads too once it is opened. Where the session's CLI does not say which files are its
// own (`untold`), that group holds them all, open. A click on an index entry unfolds its file and brings its head into
// view; the touched paths git shows no change for are folded into one line at the end of the first
// index (`js/diff_listed`). From
// `shown.filter_from` files of the first group on, the filter's line stands above the index (`js/diff_filter`).
// What is drawn is pushed (`state.panels.diff`, `state.view.unfolded`) or fetched (`FileDiffState`): every word of the
// summary, every status, count and line comes from the backend. The page keeps only what is its own: the lines it
// fetched for the panel as last pushed and how many it shows, and whether this page opened the second group. A new
// panel draws the column again and makes every file's lines stale; a new unfolded list only opens or folds heads.
// `div`, `fileIcon` and `fillLines` are shared with the file pane (`js/filepane`). A line's syntax pieces, a file's
// icon kind and how many lines a cut left out are the backend's; the
// panel's `version` moves whenever a listed file may have changed, so its lines are fetched again even when the
// counts stay (CC4). While the selected session's tab is being read (`diff` in `panels.pending`, no panel yet), the
// body is the sign (`js/loading`); a read that failed leaves the body empty.
import { countsSaid } from "./aloud.js";                             // `+n,-n`, heard
import { write } from "./aria.js";                                   // what a reader is told
import * as filter from "./diff_filter.js";                         // the filter's line
import { listedLine } from "./diff_listed.js";                       // the touched paths with no change, folded
import * as files from "./diff_files.js";                           // the heads, their fold, their lines
import { coloured, counts, icon, kindIcon, span } from "./look.js";  // the look's small builders
import * as loading from "./loading.js";                             // the sign while the tab is read
import { hold } from "./pointed.js";                                 // the highlighted file (`o`)
import { subscribe } from "./store.js";                              // every pushed state

const TAGGED = new Set(["deleted", "binary", "conflict", "submodule"]);  // statuses said beside the path
const MARK = { "+": "add", "-": "del" };                             // a line's kind → its ground (diff.css)
let scroller = null;                                                 // the tab's column, scrolled by the wheel
let session = null;                                                  // the selected row's key the tab is for
let current = null;                                                  // the panel as last pushed
let drawn = "";                                                      // that panel's text, as drawn
let folds = "";                                                      // the pushed unfolded files, as drawn
let open = null;                                                     // the second group as pressed here; null: as it comes
const OTHERS = "Other changes in this folder";                       // that group's name, to a reader
const ALL = "Changes in this folder";                                // the same, where nobody says which are the session's
let sign = null;                                                     // the sign, put back while the tab is read

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  scroller = div("diff-scroll");                                     // the column: no native scroll bar
  sign = loading.sign();                                             // one sign, kept for the module's life
  el.replaceChildren(scroller);                                      // the tab's only child
  files.attach(scroller);                                            // its files' lines follow its scroll and size
  subscribe(render);                                                 // drawn at every push
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here: a new panel is drawn again whole (its
 * lines stale), a new unfolded list opens or folds the heads with no line read again.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  if (!scroller) return;                                             // not mounted
  if (state.view.selected !== session) {                             // another session: nothing of the old one
    session = state.view.selected;                                   // the tab is for this one now
    open = null;                                                     // its second group as it comes
    drawn = folds = "";                                              // drawn again
    filter.clear();                                                  // its filter empty
    files.reset(session);                                            // no line, count or place of the other checkout
  }
  const signed = !state.panels.diff && loading.waiting(state, "diff");  // no panel yet, its read under way
  const text = JSON.stringify([state.panels.diff, signed]), unfolded = JSON.stringify(state.view.unfolded);  // pushed
  if (text !== drawn) {                                              // a new panel, or the sign comes or goes
    drawn = text;                                                    // drawn from now on
    folds = unfolded;                                                // with the folds of this push
    current = state.panels.diff;                                     // for the second group's line
    files.renew(current, state.view.unfolded);                       // every file's lines read again, once in view
    return draw(current, signed);                                    // replaced whole
  }
  if (unfolded === folds) return;                                    // nothing new to draw
  folds = unfolded;                                                  // drawn from now on
  files.refold(state.view.unfolded);                                 // the heads only (no line read again)
}

/**
 * Draw one panel: the summary, its notes, the first group's index and heads, the second group's line (and, when
 * opened, its index and heads). The column keeps its place by a head's offset, and the focus stays on its head.
 * @param {object|null} panel `model/state.DiffPanel`, null when no session is selected or not read yet
 * @param {boolean} signed no panel yet and its read under way: the sign alone
 */
function draw(panel, signed) {
  const keep = files.anchor(), had = filter.held();                  // where the person was; the filter's keys
  if (!panel && signed) return loading.hold(scroller, sign);         // read under way: the sign, kept in place
  if (!panel) { scroller.replaceChildren(); return; }                // nothing selected, or failed: nothing drawn
  const parts = [hinted(div("diff-summary", panel.label), panel.raw)];  // the summary line, as pushed
  for (const note of panel.notes) parts.push(problem(note));         // what could not be read, said
  const opened = open ?? Boolean(panel.untold);                      // all that there is stands in view at once
  const listed = panel.untold ? panel.second : panel.first;          // the group that stands in view
  const many = listed.length >= panel.shown.filter_from;             // from 12 files on, as pushed
  if (many) parts.push(filter.filterLine(() => files.settle(files.anchor())));  // the filter; then the lines in view
  parts.push(index(panel.first, panel.listed, "Changed files"));     // this session's files
  if (panel.first.length) parts.push(files.heads(panel.first));      // their heads
  const name = panel.untold ? ALL : OTHERS;                          // never «other» where nobody told them apart
  if (panel.second.length) parts.push(other(panel.second.length, name, opened));  // the others, collapsed
  if (panel.second.length && opened) parts.push(index(panel.second, [], name), files.heads(panel.second));  // opened
  scroller.replaceChildren(...parts);                                // replaced whole
  filter.apply(scroller, had);                                       // what the typed text does not hold, hidden
  files.settle(keep);                                                // in place; the lines of what is in view
}

/**
 * A note of the panel: a `Problem`, its message said, its raw text on hover.
 * @param {{kind: string, message: string, raw: string|null}} note what could not be read
 * @returns {HTMLElement} the line
 */
function problem(note) {
  return hinted(div("problem", note.message), note.raw);             // yellow, as written; the raw output on hover
}

/**
 * A line with more to say on hover, when there is more.
 * @param {HTMLElement} el the line
 * @param {string|null|undefined} raw what the hover says
 * @returns {HTMLElement} the same line
 */
function hinted(el, raw) {
  if (raw) el.title = raw;                                           // as written
  return el;                                                         // placed by the caller
}

/**
 * The index: one 24 px line per file (icon, path, tag, counts), then, when there are any, the touched paths git shows
 * no change for, folded into one line (`js/diff_listed`). A click on a file's line unfolds its file and brings its
 * head into view.
 * @param {object[]} entries `FileState` of one group
 * @param {string[]} listed touched paths git does not report
 * @param {string} name what a reader is told the group is
 * @returns {HTMLElement} the index
 */
function index(entries, listed, name) {
  const el = write(div("diff-index"), { role: "group", "aria-label": name });  // 10 px under the summary
  for (const file of entries) {                                      // in git's order
    const path = span(file.status === "deleted" ? "path gone" : "path", file.path);  // struck through when deleted
    const line = pointed(div("diff-entry"), file.path, fileIcon(file.file_kind), path, tag(file), counts(file.counts));
    line.dataset.path = file.path;                                   // what the filter reads
    write(line, { role: "button", "aria-label": fileSaid(file), "aria-description": "" });  // said once
    line.addEventListener("click", () => files.reveal(file.path));   // its head, unfolded, in view
    el.append(line);                                                 // in order
  }
  if (listed.length) el.append(listedLine(listed));                  // folded, at the index's end
  return el;                                                         // placed by the caller
}

/**
 * The second group's line: its chevron (folded or open), then `other changes in this folder (n files)`; a click
 * opens or closes it on this page.
 * @param {number} n how many files
 * @param {string} name what the group is, `OTHERS` or `ALL`
 * @param {boolean} opened whether its files stand below
 * @returns {HTMLElement} the line
 */
function other(n, name, opened) {
  const el = write(div("diff-other"), { role: "button", "aria-expanded": opened });  // a dim line, pressed to open it
  const words = name[0].toLowerCase() + name.slice(1);               // as the lines beside it are written
  el.append(icon(opened ? "chevron-down" : "chevron-right"), `${words} (${n} file${n === 1 ? "" : "s"})`);
  el.addEventListener("click", () => {                               // this page's own choice
    open = !opened;                                                  // opened, or closed
    draw(current);                                                   // the same panel, drawn again
  });
  return el;                                                         // placed by the caller
}

/**
 * Draw a `file-diff` answer into `el`: the lines, the note instead of lines, or the error; the cut said.
 * @param {HTMLElement} el where the lines go
 * @param {{ok: boolean, result?: object, error?: string}} answer the table's answer
 * @param {string} lead what comes before each line's number (a space in the tab, nothing in the file pane)
 * @param {function(number, string): HTMLElement} [numbered] the gutter of a line that is in the file on disk, given
 *   its number and what follows it (`js/line_ref.gutter` in the file pane); left out, every gutter is plain text
 */
export function fillLines(el, answer, lead, numbered, sides = false) {
  if (!answer.ok) { el.replaceChildren(div("problem", answer.error)); return; }  // a failure, said
  const result = answer.result;                                      // `FileDiffState`
  const parts = result.lines.map((line) => diffLine(line, lead, numbered, sides));  // each line, its ground
  if (result.note) parts.push(hinted(div("diff-note", result.note), result.raw));  // «binary», «no change …», …
  if (result.cut) parts.push(div("diff-more", result.more ? `… ${result.more} more lines` : "… more lines"));  // cut
  el.replaceChildren(...parts);                                      // replaced whole
}

/**
 * One line of a diff, 19 px: a dim gutter (the line's number right-aligned in three, then `+`, `-` or a space)
 * and its text, on the added or removed ground.
 * @param {{kind: string, old: number|null, new: number|null, text: string}} line a `LineState`
 * @param {string} lead what comes before the number
 * @param {function(number, string): HTMLElement} [numbered] the gutter of a line that is in the file on disk
 * @param {boolean} [sides] and of a removed one, by its old number: `numbered`'s third argument then
 * @returns {HTMLElement} the line
 */
function diffLine(line, lead, numbered, sides) {
  const el = div(MARK[line.kind] ? `dline ${MARK[line.kind]}` : "dline");  // its ground
  const number = line.kind === "-" ? line.old : line.new;            // a removed line has only its old number
  const old = line.kind === "-";                                     // no line of the file as it is now
  el.append(numbered && (sides || !old) && number !== null ? numbered(number, ` ${line.kind} `, old)  // to be pressed
    : span("gutter", `${lead}${String(number ?? "").padStart(3)} ${line.kind} `));  // the dim gutter
  return coloured(el, line.pieces);                                  // its text, placed by the caller
}

/**
 * The 16 px file icon: the glyph of the kind the backend gave (`model.filekind`), in its kind's colour, as
 * `look.kindIcon` draws it.
 * @param {string} [kind] a kind of `model.filekind`; left out, a plain file (the pane's head)
 * @returns {SVGElement} the icon
 */
export function fileIcon(kind = "") {
  return kindIcon(kind);                                             // one glyph and one colour per kind
}

/**
 * The tag beside a path: the status of a file that is deleted or not drawn, else nothing. Shared with the heads
 * (`js/diff_files`).
 * @param {object} file a `FileState`
 * @returns {HTMLElement} the tag, empty for a changed, added or untracked file
 */
export function tag(file) {
  return span("tag", TAGGED.has(file.status) ? file.status : "");    // dim (diff.css)
}

/**
 * A file as a reader is told it: its path, the tag drawn beside it, its counts in words. Shared with the heads.
 * @param {object} file a `FileState`
 * @returns {string} e.g. `guide/old_menu.py, deleted, 41 lines removed`
 */
export function fileSaid(file) {
  const said = [file.path, TAGGED.has(file.status) ? file.status : "", countsSaid(file.counts)];  // as drawn, in words
  return said.filter(Boolean).join(", ");                            // what it has of them
}

/**
 * Fill a line with `children`, its whole path on hover, and make it the highlighted file of `o` while the pointer
 * rests on it.
 * @param {HTMLElement} el the line
 * @param {string} path relative to the checkout
 * @param {...Node} children what it shows
 * @returns {HTMLElement} the same element
 */
function pointed(el, path, ...children) {
  el.append(...children);                                            // what it shows
  el.title = path;                                                   // the whole path, on hover
  hold(el, path);                                                    // `o` opens it while the pointer rests here
  return el;                                                         // placed by the caller
}

/**
 * A div with its classes and a text.
 * @param {string} cls its classes
 * @param {string} [text] its text (never HTML)
 * @returns {HTMLElement} the div
 */
export function div(cls, text = "") {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by diff.css
  el.textContent = text;                                             // never HTML
  return el;                                                         // placed by the caller
}

// The filter over the list: `/` (`page:filter`, the focus in the list)
// opens a line under the Sessions head with a field; what is typed is sent as `filter` (debounced: the answer is the
// push), and the backend's results (`state.search`) decide what the list draws: the matching rows, then under a dim
// line `history` the matching hidden entries. The line is drawn whenever the pushed view holds a text (another window
// included), and nothing of it while it holds none. The field is never written from a push while it has the focus.
// ↑ ↓ move over the rows drawn, then over the hidden entries (their highlight this page's own); ↵ opens a row as ↵
// does, or restores an entry; Esc closes the line and gives the whole list back. The field's keydown stops every key
// but the window's chords. `js/keys` asks this module, through the functions `js/main` hands it, whether it holds a
// key, and to close the line first at Esc.
// The line is recognisable (the person met it after a key he did not know and could not tell what it was): a control
// in the Sessions head, a lens, opens and closes it and is lit while it is open; its field says what it filters; a
// `✕` at its right end closes it, as Esc does (Esc is named by Help and the key menu, not on the line). Closing gives the keys back where they were before it
// opened: the list, or the pane's terminal when the head's control was pressed from there.
// With nothing typed the list may begin with the folders the rows run in (`js/filter_folders`): the line then asks
// that module first for ↑ ↓ ↵ ⌫ and draws a chosen folder between its `/` and its field (the field says nothing then).
// The field keeps the keys throughout, yet draws no caret while a line of the offer or a hidden entry is highlighted,
// nor while a folder is chosen (from the press or ↵ that chooses it) and nothing is typed (`caret`: the class
// `no-caret` on the line, edit.css), worked out again at every change of the four, in the same frame; nor while the
// pointer rests on a line of the offer (the sheet's own rule). A press on a row (`pressed`, from `js/sessions`) and a change
// of the field's text end a highlighted hidden entry and a highlighted line of the offer at once: ↵ then opens the
// selected row. A screen reader hears the line ↑ or ↓ reached (`js/sessions_said`), and the field's text at any other
// key.
import { mute, write } from "./aria.js";                             // what a reader is told, or not
import { sendCommand } from "./api.js";                              // the one way out
import { chordOf, run } from "./keys.js";                            // a key's name; ↵'s open
import * as folders from "./filter_folders.js";                      // the folders offered, the one chosen
import { walked } from "./group_rows.js";                            // the rows drawn with the groups
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { control, icon, span } from "./look.js";                     // the look's small builders, the lens
import * as panels from "./panels.js";                               // an arrow's select, a panel closed first
import { entrySaid } from "./row_said.js";                           // a hidden entry, heard
import * as reader from "./sessions_said.js";                        // the line the keys are on, heard
import { several } from "./sources.js";                              // one account, or several
import { getState } from "./store.js";                               // the last push

const TYPED_MS = 150;                                                // the debounce of what is typed
const SHORT = ["Filter by name or folder", "Filter by name"];        // the empty field's words in a narrow bar
const WORDS = ["Filter by name, folder or state", ...SHORT];         // the first of them that fits, never one cut
const MORE = ["Filter by name, folder, CLI or state", "Filter by name, folder or CLI", ...SHORT];  // several accounts
let el = null;                                                       // the line
let field = null;                                                    // its field
let says = WORDS;                                                    // what it may say while empty, the longest first
let pen = null;                                                      // it measures them
let ctl = null;                                                      // the head's control that opens the line
let timer = null;                                                    // a text waiting to be sent
let hiddenAt = -1;                                                   // the highlighted hidden entry; -1: a row
let focusAsked = false;                                              // `/` asked for the field: given once drawn
let back = "list";                                                   // where the keys go when the line closes
let pressedFrom = "list";                                            // where they were at the control's press

/**
 * The line, built once (`js/sessions` places it under the head); hidden until the view holds a text. It says what it
 * is and how it closes: its field's words, then at its right end a dim `esc` and a `✕` that closes it as Esc does.
 * @returns {HTMLElement} the line
 */
export function line() {
  el = document.createElement("div");                                // the line
  el.className = "filter-line";                                      // styled by `edit.css`
  el.hidden = true;                                                  // nothing drawn while closed
  field = document.createElement("input");                           // the field
  field.className = "filter-field";                                  // its rules
  new ResizeObserver(fitWords).observe(field);                       // opened, or the bar drawn wider or narrower
  field.setAttribute("aria-label", "Filter the sessions");           // its name
  field.addEventListener("input", typed);                            // sent once typing rests
  field.addEventListener("keydown", onKey);                          // ↑ ↓ ↵ Esc; nothing else leaves it
  document.addEventListener("ade:caret", () => caret());             // a folder chosen or refused (`js/filter_folders`)
  const shut = control(icon("x"), "Close the filter (esc)", () => close());  // the close, as Esc
  shut.classList.add("filter-close");                                // named for the sheet and the checks
  el.append(span("filter-mark", "/"), folders.chip(), field, shut);  // the mark, a folder,
  return el;                                                         // the field, the way out; placed by `js/sessions`
}

/**
 * The control in the Sessions head that opens the line (`js/sessions_head` places it after the history's control): a
 * magnifying lens, so that it reads as a search (the key stays `/`, named in its title). A press opens the line and
 * gives its field the keys; a press while it is open closes it, as Esc does. Lit while open.
 * @returns {HTMLElement} the control
 */
export function headControl() {
  ctl = control(icon("search"), "Search the sessions (/)", () => (isOpen() ? close() : openFrom(pressedFrom)));  // one
  ctl.classList.add("filter-ctl");                                   // way or the other; named for the sheet, checks
  write(ctl, { "aria-expanded": false });                            // closed, until a push says otherwise
  ctl.addEventListener("pointerdown", () => { pressedFrom = focusNow(); });  // before the press moves the focus
  return ctl;                                                        // placed by `js/sessions_head`
}

/**
 * Draw the pushed state: the line while the view holds a text, its field written only while it lacks the focus.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const text = state.view.filter;                                    // null: closed
  if (el.hidden !== (text === null)) el.hidden = text === null;     // nothing of it while closed; a push that
                                                                     // changes nothing writes nothing (a press survives)
  if (ctl && ctl.classList.contains("on") !== (text !== null)) ctl.classList.toggle("on", text !== null);  // lit open
  if (ctl) write(ctl, { "aria-expanded": text !== null });           // the line is there, or not
  if (text === null) hiddenAt = -1;                                  // no highlight kept
  if (text !== null && document.activeElement !== field && field.value !== text) field.value = text;  // as pushed
  if (text !== null && focusAsked) { focusAsked = false; field.focus(); }  // drawn now: the keys go there
  hiddenAt = Math.min(hiddenAt, state.search.hidden.length - 1);     // still an entry, or a row
  folders.render(state);                                             // the folder in the line; its highlight
  says = folders.chosen(state) ? [""] : several(state) ? MORE : WORDS;  // a folder chosen: nothing
  fitWords();                                                        // in the font of now
  caret(state);                                                      // the caret, as this push leaves the line
}

/**
 * What the empty field says: the longest of its words that it has room for, so that none is cut inside a letter.
 */
function fitWords() {
  if (!field.clientWidth) return;                                    // not laid out: said once it is
  pen = pen || new OffscreenCanvas(1, 1).getContext("2d");           // at the first measure
  pen.font = getComputedStyle(field).font;                           // the bar's font and size
  const words = says.find((w) => pen.measureText(w).width <= field.clientWidth) ?? says.at(-1);  // or the shortest
  if (field.placeholder !== words) field.placeholder = words;        // written only when it changes
}

/**
 * Whether the field draws its caret, worked out from this page's own state: none while a line of the offer is
 * highlighted, while a hidden entry is, or while a folder is chosen and the field is empty; drawn otherwise. Called at
 * every change of the four (a push, a highlight set or ended, a key among the entries, the field's text, the close):
 * the highlight is told a reader then.
 * @param {object|null} [state] `model/state.State`, the last push when left out
 */
function caret(state = getState()) {
  const empty = !!state && folders.chosen(state) && field.value === "";  // a folder chosen, nothing typed
  const off = folders.highlighted() || hiddenAt >= 0 || empty;      // the highlight is elsewhere, or nothing follows
  if (el.classList.contains("no-caret") !== off) el.classList.toggle("no-caret", off);  // written only when it changes
  reader.light();                                                    // where the highlight is now
}

/**
 * Whether the line is open (the view holds a text).
 * @returns {boolean} open
 */
function isOpen() {
  const state = getState();                                          // the last push
  return !!state && state.view.filter !== null;                      // a text, even an empty one
}

/**
 * `/`: open the line (an empty text) and give its field the keys once the push draws it; open already, its field
 * takes them again.
 */
export function open() {
  openFrom(focusNow());                                              // `/` is pressed in the list
}

/**
 * Open the line, noting where the keys go back when it closes.
 * @param {string} from `list` or `terminal`: where the keys were before it opened
 */
function openFrom(from) {
  if (isOpen()) return void field.focus();                           // drawn already: its field takes the keys
  back = from;                                                       // given back at the close
  focusAsked = true;                                                 // given when the push draws the line
  send("");                                                          // the line opened, nothing typed
}

/**
 * Esc's step (`js/keys`), the `✕` and the head's control: close the line, if open, and give the whole list back,
 * the keys where they were before it opened (the list, or the pane's terminal).
 * @returns {boolean} whether it was open
 */
export function close() {
  if (!isOpen()) return false;                                       // nothing to close
  clearTimeout(timer);                                               // a text not sent yet is dropped
  send(null);                                                        // closed: the whole list
  hiddenAt = -1;                                                     // no highlight
  folders.reset();                                                   // none among the folders either
  caret();                                                           // no highlight left to hide it
  reader.stepped(false);                                             // the next opening starts in its field
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: back }));  // the keys where they were
  back = "list";                                                     // until the next opening says otherwise
  return true;                                                       // it was open
}

/**
 * Where the keys are now, as the line gives them back: the pane's terminal, or the list for anywhere else.
 * @returns {string} `terminal` or `list`
 */
function focusNow() {
  const at = document.activeElement;                                 // what has the focus
  return at instanceof Element && at.closest("#term") ? "terminal" : "list";  // the pane's widget, or the list
}

/**
 * Whether the line holds a value of the key map (`js/keys` asks before it runs one): ↑ ↓ over the folders offered,
 * the rows drawn and the hidden entries, ↵ on a highlighted folder or hidden entry; everything else as without the line.
 * @param {string} value a value of the key map
 * @returns {boolean} true: held here
 */
export function takes(value) {
  if (!isOpen()) return false;                                       // as without the line
  const up = value === "page:up";                                    // ↑, else ↓
  if ((up || value === "page:down") && folders.key(up ? "up" : "down", false, field.value)) return held();  // the offer
  if (value === "page:type" && folders.key("enter", false, field.value)) return held();  // a folder chosen
  if (up || value === "page:down") { move(up ? -1 : 1); return true; }  // over both
  if (value === "page:type" && hiddenAt >= 0) { restore(); return true; }  // a hidden entry: restored
  return false;                                                      // a row's ↵, and the rest
}

/**
 * A key the offer held: its highlight may have moved, ended or begun, so the caret is worked out again.
 * @returns {boolean} true: held
 */
function held() {
  caret();                                                           // as the highlight now stands
  return true;                                                       // held
}

/**
 * The hidden entries that match, under a dim line `history`, as rows of the list (`js/sessions` places them after the
 * rows drawn); none while the line is closed or none matches.
 * @param {object} state `model/state.State`
 * @returns {HTMLElement[]} the line `History` and the entries, or nothing
 */
export function hiddenRows(state) {
  const found = state.view.filter === null ? [] : state.search.hidden;  // the backend's results
  if (!found.length) return [];                                      // nothing drawn
  const title = mute(span("filter-history", "History"));             // the dim line; each entry says it
  return [title, ...found.map((e, i) => {                            // each entry, two lines as a row
    const row = document.createElement("div");                       // not a `.row`: never a list row's press
    row.className = `filter-hidden${i === hiddenAt ? " chosen" : ""}`;  // highlighted, or not
    row.dataset.sid = e.session_id;                                  // read by the harness
    row.append(span("name", e.name), span("where", ` · ${e.folder} · hidden ${e.since}`));
    write(row, { "aria-label": entrySaid(state, e) });               // heard as a row is
    row.addEventListener("click", () => { hiddenAt = i; restore(); });  // a click restores
    return row;                                                      // placed by the list
  })];
}

/**
 * Move over the rows drawn (those of `state.search.keys` in no folded group, selected as an arrow does), then over the hidden entries.
 * @param {number} delta -1 up, +1 down
 */
function move(delta) {
  const state = getState(), found = new Set(state.search.keys), hidden = state.search.hidden;  // what matches
  const keys = walked(state).map((row) => row.key).filter((key) => found.has(key));  // none inside a folded group
  if (hiddenAt >= 0) {                                               // among the hidden entries
    hiddenAt += delta;                                               // the next one
    if (hiddenAt < 0 && keys.length) panels.select({ session: keys[keys.length - 1] });  // back to the last row
    hiddenAt = Math.max(hiddenAt < 0 && keys.length ? -1 : 0, Math.min(hidden.length - 1, hiddenAt));
    return redraw();                                                 // drawn
  }
  const at = keys.indexOf(state.view.selected);                      // the selected row among those drawn
  const next = at < 0 ? (delta > 0 ? 0 : keys.length - 1) : at + delta;  // the next one
  if (next >= keys.length && hidden.length) { hiddenAt = 0; return redraw(); }  // past the last row: the history
  if (next >= 0 && next < keys.length && next !== at) panels.select({ session: keys[next] });  // as an arrow
}

/**
 * A press on a row of the list (`js/sessions`): the person acts elsewhere, so a highlighted hidden entry and a
 * highlighted line of the offer end, and ↵ then opens the selected row, from the field and from the list.
 */
export function pressed() {
  endHighlight();                                                    // none left highlighted
}

/**
 * End both highlights in place, a hidden entry's and the offer's line's (no push needed), and draw the caret again.
 */
function endHighlight() {
  hiddenAt = -1;                                                     // a row, no entry
  folders.unlight();                                                 // no line of the offer
  redraw();                                                          // drawn now, the caret with it
}

/**
 * The highlighted hidden entry restored (`restore`: back at its place, selected, woken when asleep).
 */
function restore() {
  const entry = getState().search.hidden[hiddenAt];                  // the one highlighted
  if (!entry) return;                                                // gone meanwhile
  sendCommand("restore", { session_id: entry.session_id }).then((answer) => {  // back in the list
    if (!answer.ok) say(refused("restore", answer.error));           // said
  });
  hiddenAt = -1;                                                     // the row takes the selection
  caret();                                                           // no entry highlighted now
}

/**
 * The highlight drawn on the hidden entries in place (a push draws it with them), and the caret with it.
 */
function redraw() {
  const drawnRows = document.querySelectorAll("#sessions .filter-hidden");  // as drawn
  drawnRows.forEach((row, i) => row.classList.toggle("chosen", i === hiddenAt));  // the highlighted one inverse
  caret();                                                           // hidden while an entry is highlighted
}

/**
 * The field's keys: ↑ ↓ move, ↵ opens or restores, Esc closes the line; the window's chords go on; every other key
 * is the field's own.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const chord = chordOf(event), state = getState();                  // its name; the chords the page keeps
  if (chord && state && state.window_keys.includes(chord)) return;   // the reserved chord, the zoom: as anywhere
  event.stopPropagation();                                           // the key map is not asked
  if (event.key !== "Enter") reader.stepped(event.key === "ArrowUp" || event.key === "ArrowDown");  // a line, or text
  if (event.key === "Escape") return void close();                   // the whole list back
  if (event.key === "ArrowUp" || event.key === "ArrowDown") {        // over what is drawn
    event.preventDefault();                                          // not the cursor
    const up = event.key === "ArrowUp";                              // the way
    return folders.key(up ? "up" : "down", true, field.value) ? void caret() : move(up ? -1 : 1);  // the offer, or moved
  }
  if (event.key === "Backspace" && folders.key("back", true, field.value)) return void event.preventDefault();  // ⌫
  if (event.key === "Enter" && folders.key("enter", true, field.value)) return void caret();  // a folder chosen
  if (event.key === "Enter") return hiddenAt >= 0 ? restore() : run("page:type");  // as ↵ in the list
}

/**
 * The field's text, sent once typing rests.
 */
function typed() {
  endHighlight();                                                    // the person acts in the field: both end now
  clearTimeout(timer);                                               // the last keystroke counts
  timer = setTimeout(() => send(field.value), TYPED_MS);             // then sent
}

/**
 * Send `filter` with `text` (null: closed).
 * @param {string|null} text what the line holds
 */
function send(text) {
  sendCommand("filter", text === null ? {} : { text }).then((answer) => {  // the push answers
    if (!answer.ok) say(refused("filter", answer.error));            // said
  });
}

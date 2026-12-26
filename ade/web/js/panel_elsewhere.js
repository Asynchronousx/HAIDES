// The new-session panel's last section: the listed
// sessions that run outside the app, as the backend answers `elsewhere` when the panel opens, after an `adopt`, and once
// a second while the panel is open and the window visible (from its last read of the CLIs' lists, in memory: nothing
// runs for it; a session that is not in the app's list changes nothing of the pushed state, so no push says it). The
// same answer draws nothing; another one keeps the highlight on its session, the keys and the scroll. Under a rule, a
// dim head «Or open a session that runs elsewhere» / «not in the list until opened», then one box of rows: the name strong and ` · folder` dim, under it where it runs (dim), at the right of each row «↵ open it
// here» (dim). With none, the section is not drawn. ↑ ↓ move, ↵ or a click adopts the highlighted row (`adopt`) and
// the panel closes, Esc closes the panel, ↑ from the first row gives the keys back above, ↓ from the last goes on to
// the panel's next stop (`hooks.next`); its keydown stops every key but
// the window's chords (the rule of `js/panel_history`), so a ↵ here never starts a session. Five rows in sight, the
// rest under `… n more` (`js/scroll`). The highlighted row is drawn as the selected session is (raised, the 2 px
// marker); a row under the pointer takes the raised ground (`elsewhere.css`). The page holds no rule: the words are
// the backend's.
import { sendCommand } from "./api.js";                              // the one way out
import { listed, point, write } from "./aria.js";                    // what a reader is told
import { chordOf } from "./keys.js";                                 // a key's name in the key map
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { span } from "./look.js";                                    // the look's small builders
import { said } from "./row_said.js";                                // a session in words
import { changedIn } from "./same.js";                               // the same answer draws nothing
import { makeList } from "./scroll.js";                              // clipped, `… n more`
import { getState } from "./store.js";                               // the window's chords

const HEAD = "Or open a session that runs elsewhere";                // the section's name
const EVERY_MS = 1000;                                               // how often the open panel asks again
const els = new Map();                                               // a session's key → its row, while listed
let timer = null;                                                    // the next question's clock
let asking = false;                                                  // one question at a time
let wrong = "";                                                      // the refusal said last; "" after an answer
let sessions = [];                                                   // the sessions elsewhere, as answered
let at = -1;                                                         // the highlighted row; -1: none
let parts = null;                                                    // the block's elements, while mounted
let hooks = { back() {}, next() { return false; }, close() {}, opened() {}, changed() {} };  // the stops above and below; its ways out

/**
 * Build the section for a panel just opened, and ask for the sessions elsewhere.
 * @param {{back: function(): void, next: function(): boolean, close: function(): void}} given give the keys back
 *   above; enter the next stop (false: none took them); close the panel
 * @returns {HTMLElement} the section, placed by `js/panel_tail` under the panel's column
 */
export function mount(given) {
  hooks = given;                                                     // the panel's ways out
  sessions = []; at = -1; asking = false; wrong = ""; els.clear();   // fresh
  const block = div("panel-elsewhere");                              // one column, the panel's width
  block.hidden = true;                                               // not drawn until the answer holds a row
  const list = div("elsewhere-list");                                // the box of rows, five in sight
  list.tabIndex = 0;                                                 // it takes the keys when entered
  write(list, { role: "listbox", "aria-label": HEAD });              // choices, named by the head
  list.addEventListener("keydown", onKey);                           // its own: never the panel box's
  block.append(div("rule"), head(), list);                           // under the panel's last block
  parts = { block, list, rows: makeList(list) };                     // by name
  load();                                                            // the backend's answer
  clearInterval(timer);                                              // an earlier panel's
  timer = setInterval(again, EVERY_MS);                              // followed from now on
  return block;                                                      // to the panel
}

/**
 * Give the section the keys (↓ from the panel's last stop): its first row highlighted.
 * @returns {boolean} false while it is not drawn (the keys stay where they are)
 */
export function enter() {
  if (!parts || !sessions.length) return false;                      // nothing to go to
  at = 0;                                                            // the first row
  draw();                                                            // highlighted
  parts.list.focus();                                                // the keys here
  return true;                                                       // entered
}

/** @returns {number} how many there are, for the line over them (`js/panel_tail`) */
export function counted() {
  return sessions.length;
}

/**
 * Give the section the keys from below (↑ from the panel's next stop): its last row highlighted.
 * @returns {boolean} false while it is not drawn (the keys stay where they are)
 */
export function enterLast() {
  if (!parts || !sessions.length) return false;                      // nothing to go to
  at = sessions.length - 1;                                          // the last row
  draw();                                                            // highlighted
  parts.list.focus();                                                // the keys here
  return true;                                                       // entered
}

/**
 * The clock's turn: asked again while the panel is open and the window visible; with the panel closed the clock stops.
 */
function again() {
  const panel = parts.block.closest("#panel");                       // null: taken out of the page
  if (!panel || panel.hidden) return clearInterval(timer);           // closed: no more questions
  if (!document.hidden && !asking) load();                           // never two under way
}

/**
 * Ask for the sessions elsewhere and draw them; an answer for a section built before is dropped. A refusal is said once,
 * until an answer comes or it is another one.
 */
function load() {
  const asked = parts;                                               // the section this answer is for
  asking = true;                                                     // until it is answered
  sendCommand("elsewhere").then((answer) => {                        // in the list's order
    if (!parts || parts !== asked) return;                           // the panel closed or opened again meanwhile
    asking = false;                                                  // the next one may go
    const before = wrong;                                            // what was said already
    wrong = answer.ok ? "" : answer.error;                           // now
    if (wrong && wrong !== before) say(refused("elsewhere", wrong));  // said
    if (!wrong) take(answer.result);                                 // drawn
  });
}

/**
 * An answer drawn, unless it is the one drawn: the highlight stays on its session, or goes to the one that took its
 * place; with the last one gone under the keys, they go back above.
 * @param {object[]} next `model/elsewhere_state.ElsewhereState` of each, in the list's order
 */
function take(next) {
  if (!changedIn(parts.block, next)) return;                         // the same: nothing touched
  const on = at >= 0 ? sessions[at].key : null, keys = parts.list.contains(document.activeElement);  // the person
  sessions = next;                                                   // as answered
  const still = sessions.findIndex((s) => s.key === on);             // where it stands now
  at = still >= 0 ? still : Math.min(at, sessions.length - 1);       // its neighbour, or none
  draw();                                                            // drawn
  hooks.changed();                                                   // the line over it says how many
  if (keys && !sessions.length) hooks.back();                        // the section left under the keys
}

/**
 * The rows as answered, the highlighted one drawn as the selected session is; the section not drawn with none.
 */
function draw() {
  parts.block.hidden = sessions.length === 0;                        // no session elsewhere: no section
  const rows = sessions.map((s, i) => kept(s, i));                   // a press under way keeps its row
  for (const key of [...els.keys()]) if (!sessions.some((s) => s.key === key)) els.delete(key);  // those that left
  listed(rows, "chosen");                                            // told a reader, the one the keys are on too
  point(parts.list, rows[at]);                                       // none: nothing named
  parts.rows.setRows(rows);                                          // placed
  if (at >= 0) parts.rows.reveal(at);                                // the highlighted one in sight
}

/**
 * A session's row: the one drawn already while nothing of it changed, or a new one; lit when the keys are on it.
 * @param {object} s `model/elsewhere_state.ElsewhereState`
 * @param {number} i its place
 * @returns {HTMLElement} the row
 */
function kept(s, i) {
  const text = JSON.stringify(s), had = els.get(s.key);              // what it is drawn from
  const el = had && had.text === text ? had.el : row(s);             // the same element, or a new one
  els.set(s.key, { el, text });                                      // kept
  el.classList.toggle("chosen", i === at);                           // raised and marked while highlighted
  return el;                                                         // placed by the list
}

/**
 * One row: `name · folder`, under it where it runs, «↵ open it here» at its right over both lines.
 * @param {object} s `model/elsewhere_state.ElsewhereState`
 * @returns {HTMLElement} the row
 */
function row(s) {
  const el = div("elsewhere-row");                                   // one session
  el.dataset.key = s.key;                                            // read by the harness
  const first = div("line");                                         // line 1
  first.append(span("name", s.name), span("where", ` · ${s.folder}`));  // strong, then dim
  write(first, { "aria-label": `${s.name}, ${s.folder}` });          // where a row is read cell by cell
  const second = div("line elsewhere-words");                        // line 2: where it runs
  second.textContent = s.words;                                      // the backend's words
  el.append(first, span("elsewhere-open", "↵ open it here"), second);  // the act at the right of both lines
  write(el, { "aria-label": said({ name: s.name, state: s.words, folder: s.folder }) });  // as any session is said
  el.addEventListener("click", () => adopt(s.key));                  // a click opens it here
  return el;                                                         // placed by the list
}

/**
 * The section's head: its name at the left, a dim note at the right (the panel's head vocabulary).
 * @returns {HTMLElement} the head
 */
function head() {
  const el = div("field-head");                                      // one dim line
  const name = document.createElement("label");                      // its name, which takes the room (panel.css)
  name.textContent = HEAD;                                           // as worded
  write(name, { role: "heading", "aria-level": 2 });                 // under the panel's title
  el.append(name, span("", "not in the list until opened"));         // name | note
  return el;                                                         // the first line of the section
}

/**
 * The section's keys: ↑ ↓ move (↑ from the first row gives the keys back above, ↓ from the last enters the next stop),
 * ↵ adopts, Esc closes the panel; every key but the window's chords stops here.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const chord = chordOf(event), state = getState();                  // its name; the chords the page keeps
  if (chord && state && state.window_keys.includes(chord)) return;   // the reserved chord, the zoom: as anywhere
  event.stopPropagation();                                           // never the panel box's, never the key map's
  if (event.key === "Escape") { event.preventDefault(); return hooks.close(); }  // the panel closes
  if (event.key === "Enter") { event.preventDefault(); return at >= 0 && adopt(sessions[at].key); }  // opened here
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;  // nothing else is the section's
  event.preventDefault();                                            // a row, not the page
  if (event.key === "ArrowUp" && at <= 0) { at = -1; draw(); return hooks.back(); }  // back to the prompt
  if (event.key === "ArrowDown" && at >= sessions.length - 1) { if (hooks.next()) { at = -1; draw(); } return; }  // next
  at = Math.max(0, Math.min(sessions.length - 1, at + (event.key === "ArrowDown" ? 1 : -1)));  // the next one
  draw();                                                            // highlighted
}

/**
 * `adopt`: the session joins the list, selected; the panel closes once it did. Refused: said, the panel stays and the
 * sessions elsewhere are asked again.
 * @param {string} key its row's key
 */
function adopt(key) {
  const from = hooks;                                                // the panel it is pressed in
  sendCommand("adopt", { session: key }).then((answer) => {          // never a start: nothing is launched
    if (answer.ok) return from.opened(answer.result.selected);       // in the list, selected; the keys in its pane
    say(refused("adopt", answer.error));                             // said
    if (parts && parts.block.isConnected) load();                    // what runs elsewhere now
  });
}

/**
 * A block.
 * @param {string} cls its classes
 * @returns {HTMLElement} a div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by `elsewhere.css` and `panel.css`
  return el;                                                         // placed by the caller
}

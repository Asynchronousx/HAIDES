// The agent view's row, at the top of the session list (`state.view.agents`: the backend's place for Claude Code's
// agent view, set when it opens and kept until the program ends by itself or the person removes the row). It looks
// like a session row, by the same classes (`.row`, two `.line`s): the name «Agent view», no
// dot, no counts; its second line the fixed words «Background sessions» (`SUBTITLE`: what the view holds, never the
// folder; the switcher's entry reads them too), the trash's armed words alone in their place while it is pressed once;
// its accessible name «Claude Code's agent view, » and the folder as pushed (`where`), both in the box that a rest of
// the pointer brings (`js/row_box`). It is lit
// (`.selected`, a selected session row's look) while the pane runs the view, and then no session row is
// (`js/sessions`). Not drawn while the filter's line is open or an account is left out; never renamed.
// A press (`press`): with the view not in the pane, `agent-view` with the kept folder, model and effort (each left out
// when null), then the keys to the pane; with the view in the pane, only the keys to the pane; in the edit mode,
// nothing. Its edit-mode control is the trash of a session row, whose second press sends `agent-view-close`
// (`removeAct`, the one path the session rows' menu takes too).
// `js/sessions` places its element first in `.rows`; `js/keys` reaches it from the first session row; `js/switcher`
// draws a plain copy of it (`entry`) first among its entries and chooses it by `press`.
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import * as edit from "./edit.js";                                   // the edit mode; the row's trash
import { refused, say } from "./keymenu.js";                         // a refusal, said with no panel open too
import { span } from "./look.js";                                    // the look's small builders
import { afterSelect, loginRuns, viewOf } from "./pane_views.js";    // the view in the pane; a login it ends
import * as panels from "./panels.js";                               // the open panel closed first
import { getState } from "./store.js";                               // the last push: the place, the pane
import { place } from "./twice.js";                                  // where a key bound to its act presses
import { narrowed } from "./whole_order.js";                         // whether the list draws every session

export const KEY = "agents";                                         // its `data-key`: never a session's, never sent
export const SUBTITLE = "Background sessions";                       // its second line, fixed: what the view holds
export const NAME = "Agent view";                                    // its name, where a session's stands
const SAID = "Claude Code's agent view";                             // its accessible name's start
const ACT = {                                                        // its trash: removed from the list, twice
  title: "Remove the agent view from the list", command: "agent-view-close",  // the hint; the name a refusal says
  send: () => sendCommand("agent-view-close"), again: "again to remove · esc cancel",  // the call; the armed words
  keyed: true,                                                       // a key bound to it presses the trash
};
let el = null;                                                       // the row's element, built once

/**
 * What its trash pressed once says, for the room there is (`js/hide_words` `fitRow`).
 * @returns {string[]} the longest first
 */
export function forms() {
  return [ACT.again, "again to remove", "again: remove"];            // the last one stands whole in the narrowest bar
}

/**
 * Whether the row is drawn: a place is set and nothing narrows the list.
 * @param {object|null} state `model/state.State`
 * @returns {boolean} drawn
 */
export function shown(state) {
  return Boolean(state && state.view.agents && !narrowed(state));  // a place, the whole list
}

/**
 * Whether the row is drawn lit: drawn, and the pane runs the agent view (alive or ended, as `viewOf` reads it).
 * @param {object|null} state `model/state.State`
 * @returns {boolean} lit
 */
export function lit(state) {
  return shown(state) && viewOf(state) === "agents";                 // the view in the pane
}

/**
 * What the row shows, as plain values (compared by `js/sessions` to decide a redraw), or null when it is not drawn.
 * @param {object} state `model/state.State`
 * @returns {object|null} `{lit, where, pending}`: `where` the folder as pushed, for its accessible name
 */
export function drawn(state) {
  if (!shown(state)) return null;                                    // no row
  const pending = edit.armedRow() === KEY ? edit.armedWords() : "";  // its trash pressed once
  return { lit: lit(state), where: state.view.agents.where, pending };  // the folder: its name's end
}

/**
 * The row's element, built once and patched with `v` (`drawn`); placed by `js/sessions`.
 * @param {object} v what it shows
 * @returns {HTMLElement} the row
 */
export function element(v) {
  if (!el) el = build();                                             // once
  const where = el.querySelector(".where");                          // its second line's text
  setIf(el, "className", `row${v.lit ? " selected" : ""}`);          // lit: a selected row's look
  write(el, { "aria-label": saidOf(v.where) });                      // heard with the folder, as pushed now
  setIf(where.firstChild, "data", v.pending ? "" : SUBTITLE);        // the fixed words, or none while armed
  setIf(where.lastChild, "textContent", v.pending);                  // `again to remove · esc cancel`, alone
  setIf(where.lastChild, "hidden", !v.pending);                      // only while armed
  return el;                                                         // first in the list
}

/**
 * A plain copy of the row for another list (`js/switcher`'s entries): its two lines as the row draws them,
 * «Agent view», no dot, the fixed words; its name to a reader with the folder; no edit control
 * and no armed words. A new element each call; its press is `press`.
 * @param {{where: string}} agents `state.view.agents`
 * @returns {HTMLElement} the entry, classed by its list
 */
export function entry(agents) {
  const copy = document.createElement("div");                        // one entry, two lines
  copy.dataset.key = KEY;                                            // the same key as the row
  write(copy, { "aria-label": saidOf(agents.where) });               // heard with the folder at its end
  copy.append(line(span("name", NAME)), line(span("where", SUBTITLE)));  // no dot, no counts
  return copy;                                                       // placed by its list
}

/**
 * The row's accessible name: the view's name, then the folder as the push gives it.
 * @param {string} where `state.view.agents.where`
 * @returns {string} what a screen reader says
 */
function saidOf(where) {
  return `${SAID}, ${where}`;                                       // the folder one breath away
}

/**
 * A press on the row (a pointer, or ↑ from the first session row): `agent-view` with the kept place when the pane does
 * not run the view, then the keys to the pane on an ok answer; only the keys when it does; nothing in the edit mode or
 * with no place. The open panel closes first; a live login it ends is said once; a refusal is said.
 * @param {object} [how] `focus` false: the keys stay where they are (an arrow never moves them)
 */
export function press({ focus = true } = {}) {
  const state = getState();                                          // the last push
  const place = state ? state.view.agents : null;                    // where it opens
  if (!place || edit.isOn()) return;                                 // no row, or the edit mode: nothing sent
  panels.closeOpen();                                                // the view shown, not a panel over it
  if (state.terminal.kind === "agents") return focus ? toPane() : undefined;  // in the pane already: the keys only
  const ran = loginRuns(state);                                      // a live login this press ends
  const args = { folder: place.folder };                             // the kept folder
  if (place.model) args.model = place.model;                         // the kept model, when one was chosen
  if (place.effort) args.effort = place.effort;                      // the kept effort, likewise
  sendCommand("agent-view", args).then((answer) => {                 // the view again, in the pane
    afterSelect(ran, answer);                                        // «the login was cancelled», once
    if (!answer.ok) return say(refused("agent-view", answer.error)); // the folder gone, a launch in the pane
    if (focus) toPane();                                             // the person drives it
  });
}

/**
 * Remove the row from the list: what its trash's second press sends, `agent-view-close`, by `edit.removeAct` (a
 * refusal said); the session rows' menu (`js/sessions_menu`) calls it.
 */
export function removeAct() {
  edit.removeAct(KEY, ACT);                                          // the trash's own path
}

/**
 * Ask the page to put the keys in the pane (`js/main` routes it).
 */
export function toPane() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // the terminal's widget
}

/**
 * The row's element: two lines, as a session row's, with the edit mode's trash after the name.
 * @returns {HTMLElement} the row
 */
function build() {
  const row = document.createElement("div");                         // one row, two lines
  row.dataset.key = KEY;                                             // read by the list's listener and the harness
  const where = span("where");                                       // the fixed words, or the armed words
  where.append(document.createTextNode(""), span("pending"));        // its two parts
  row.append(line(span("name", NAME), edit.rowControl(KEY, ACT)), line(where));  // no dot, no counts
  return row;                                                        // patched by `element`
}

/**
 * One line of the row: its parts side by side.
 * @param {...HTMLElement} parts left to right
 * @returns {HTMLElement} the line
 */
function line(...parts) {
  const div = document.createElement("div");                         // a line
  div.className = "line";                                            // one row of text
  div.append(...parts);                                              // in order
  return div;                                                        // placed by the caller
}

/**
 * Set one property only when it differs (a write of the same value is still a change of the page).
 * @param {object} target an element or a text node
 * @param {string} name the property
 * @param {*} value its value
 */
function setIf(target, name, value) {
  if (target[name] !== value) target[name] = value;                  // only what changed
}

place(ACT.command, () => {                                           // a key bound to it: a press of the row's trash
  if (!shown(getState()) || !el || !el.getClientRects().length) return false;  // no row in sight to say it in
  edit.pressControl(KEY, ACT);                                       // the first, or the second
  return true;
});

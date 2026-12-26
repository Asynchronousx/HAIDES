// A session row moved in the list by hand: the one way out for the drag (js/row_drag), the edit mode's two arrows and
// the keys Alt+↑ and Alt+↓. One `move` names the row and one neighbour, never a place's number, so that a list that
// changed meanwhile cannot put it elsewhere. The backend orders (`model/order`); the page only asks and draws. A refusal
// is said in the command's words, and nothing moved.
//
// A step goes one place up or down, through the places a drag goes through (`js/row_places`): into an open group, on
// through it and out of it, over a folded one. At an end of the list, and at the border between the pinned rows and the
// others, it does nothing (a pin has its own control and key; a drag shows the pin as it crosses). A group's line has
// the same two arrows, and goes over whole groups (`group-move`); so has a CLI's heading, which goes over whole headings, and
// by CLI a row or a group stops at the ends of its own. While
// the lens narrows the list (`js/whole_order`) two rows drawn one under the other may have others between them:
// nothing moves, the arrows are not drawn, a key says why. The arrows stand on each session row in the edit mode alone
// (order.css): up at the end of its first line, after the trash, down under it at the end of the second; one that leads
// nowhere is drawn fainter. A press on one is no row's press (`js/sessions` `keyAt`, `js/sessions_menu` `target`).
// The selected row, moved, is brought into view (`arrived`).
//
// After each move a screen reader is told where the row stands (`js/told`): «<name>, place 3 of 12». And the edit mode
// has one way back, a line under the rows drawn only when some row was moved by hand (`placed`): «newest first», every
// session again where its own start puts it, the pinned ones as they are.
import { sendCommand } from "./api.js";                              // the one way out
import { blocks, handOf } from "./group_rows.js";                    // the rows as they stand with the groups
import { chordWord, refused, say } from "./keymenu.js";              // a key as drawn; an answer the person should read
import { control, icon, span } from "./look.js";                     // the look's small builders
import { oneStep } from "./row_places.js";                           // the place next to the one a row has
import { getState } from "./store.js";                               // the rows as last pushed
import { tell } from "./told.js";                                    // the line a screen reader hears
import { wholeOrder } from "./whole_order.js";                       // whether a row can be moved

export const CONTROL = "row-move";                                   // the arrows' class: the sheet's, the checks'
const BACK = "Put every session back in the order of its start, newest on top; the pinned ones stay on top";
const PART = "move: the list shows only some of the sessions: show them all first";  // said to a key, not to an arrow
const parts = { root: null, back: null };                            // `#sessions`; the way back
let sent = null;                                                     // {key, stood}: the row a step asked to move, from
                                                                     // where

/**
 * Build the way back, once (`js/sessions`, after its rows).
 * @param {HTMLElement} el `#sessions`
 */
export function mount(el) {
  parts.root = el;                                                   // for the arrows
  parts.back = document.createElement("div");                        // under the rows, outside what scrolls
  parts.back.className = "order-back";                               // a dim line of the edit mode (order.css)
  parts.back.setAttribute("role", "button");                         // read as a button
  parts.back.title = BACK;                                           // its hint
  parts.back.hidden = true;                                          // until some row was moved
  const mark = span("order-back-mark");                              // the signs' column
  mark.append(icon("rotate-ccw"));                                   // back
  parts.back.append(mark, span("", "newest first"));                 // the words where the names begin
  parts.back.addEventListener("mousedown", (ev) => ev.preventDefault());  // the focus stays where it was
  parts.back.addEventListener("click", () => send({ newest: true }));  // one press
  el.append(parts.back);                                             // last in the section
  document.addEventListener("ade:edit", () => { if (getState()) draw(getState()); });  // the mode came: as they stand
}

/**
 * Ask for a row's new place, or for the order of the starts.
 * @param {{session: string, before?: string, after?: string, pinned?: boolean, into?: string}|{newest: true}} args the
 *   row, one neighbour, whether it ends among the pinned ones (left out: as the neighbour is) and the group it ends in
 *   (`none`: in none); or every row put back
 * @returns {Promise<object>} the answer: `result.place` is where the row stands now, from 1
 */
export async function send(args) {
  const was = groupOf(args.session);                                 // the group it is in, if any: read before it goes
  const answer = await sendCommand("move", args);                    // the list in its new order, pushed too
  if (!answer.ok) { sent = null; say(refused("move", answer.error)); return answer; }  // said, nothing changed
  const { key, place, of, group } = answer.result;                          // where it stands
  const row = key && getState().rows.find((r) => r.key === key);     // the row moved, its name as drawn
  const now = (getState().groups || []).find((one) => one.id === group);  // the group it is in now, by the answer
  const way = (now && now.id) === (was && was.id) ? "" : now ? `, into «${now.name}»` : `, out of «${was.name}»`;  // when
                                                                     // it changed
  if (row && place) tell(`${row.name}${way}, place ${place} of ${of}`);  // where it stands
  else if (args.newest) tell("newest first");                        // all of them
  return answer;                                                     // for a drag that waits for it
}

/**
 * Ask for a whole group's new place.
 * @param {{group: string, before?: string, after?: string, pinned: boolean}} args the group, a session it ends beside
 *   (one in a group: beside that whole group; for a CLI's heading: beside that one's), and whether it ends among the
 *   pinned ones; `into`, which the places of a session say (js/row_places), is dropped: a group goes into none, and a
 *   heading has no pin either
 * @returns {Promise<object>} the answer
 */
export async function sendGroup({ into, pinned, ...args }) {
  const answer = await sendCommand("group-move", heads(args.group) ? args : { ...args, pinned });  // it goes into none: not
                                                                     // asked. The list in its new order, pushed too
  if (!answer.ok) { say(refused("group-move", answer.error)); return answer; }  // said, nothing changed
  const now = (getState().groups || []).find((group) => group.id === args.group);  // its name as drawn
  if (now && answer.result.place) tell(`${now.name}, place ${answer.result.place} of ${answer.result.of}`);  // begins
  return answer;                                                     // for a drag that waits for it
}

/**
 * Whether a name is a CLI's heading's (`model/by_cli`).
 * @param {string} key a row's key, or a group's id
 * @returns {boolean} true: a heading
 */
function heads(key) {
  return key.startsWith("cli:");                                     // no session's key begins so
}

/**
 * Whether a name is a line's: a group's, or a heading's.
 * @param {string} key a row's key, or a group's id
 * @returns {boolean} false: a session
 */
function lineOf(key) {
  return heads(key) || key.startsWith("group:");                     // the app's own ids
}

/**
 * The group a session is in, as last pushed.
 * @param {string} [key] the row's key
 * @returns {object|undefined} the group
 */
function groupOf(key) {
  return handOf(getState(), getState().rows.find((each) => each.key === key));  // none: in no group
}

/**
 * The selected row one place up or down (Alt+↑, Alt+↓: `js/keys`, which knows the selection is a session's).
 * @param {number} delta -1 up, +1 down
 */
export function stepSelected(delta) {
  const state = getState();                                          // the selection now
  if (!state.view.selected) return say("move: no session is selected");  // said, not sent
  if (!wholeOrder(state)) return say(PART);                          // its neighbours here may not be its own
  step(state.view.selected, delta);                                  // one place
}

/**
 * One arrow of a session row, or of a group's line, for the edit mode.
 * @param {string} key the row's key, or the group's id
 * @param {number} delta -1 up, +1 down
 * @returns {HTMLElement} the control, placed by `js/sessions` at the end of the row's first or second line
 */
export function arrow(key, delta) {
  const way = delta < 0 ? "up" : "down", chord = chordWord(getState().keys, `page:move-${way}`);  // the key that does it
  const line = heads(key) ? "CLI" : "group";                         // whose line it is on
  const hint = lineOf(key) ? `Move this ${line} ${way}, or drag its line`  // heard as its name
    : `Move this session ${way}${chord ? ` (${chord})` : ""}, or drag its row`;
  const el = control(icon(delta < 0 ? "chevron-up" : "chevron-down"), hint, () => step(key, delta));
  el.classList.add(CONTROL);                                         // named for the sheet and the checks
  el.dataset.step = String(delta);                                   // which one (`draw`)
  el.addEventListener("mousedown", (ev) => ev.preventDefault());     // the focus stays where it was
  return el;                                                         // drawn in the edit mode only
}

/**
 * Draw what the order allows, after the rows: each arrow that leads nowhere fainter, all of them gone while the list
 * shows only some sessions; the way back when a row was moved by hand. Only in the edit mode (else none is seen).
 * @param {object} state `model/state.State`
 */
export function draw(state) {
  if (!parts.root || !parts.root.classList.contains("editing")) return;  // nothing of it is on the page
  const whole = wholeOrder(state);                                   // every row beside its own neighbours
  parts.root.classList.toggle("some", !whole);                       // the arrows not drawn (order.css)
  parts.back.hidden = !whole || ![...state.rows, ...(state.groups || [])].some((one) => one.placed);  // some moved
  const now = blocks(state);                                         // as they stand
  for (const el of parts.root.querySelectorAll(`.${CONTROL}`)) {     // each arrow
    const idle = !next(state, now, el.closest(".row, .group-line").dataset.key, Number(el.dataset.step));  // nowhere
    el.classList.toggle("idle", idle);                               // fainter
    el.setAttribute("aria-disabled", String(idle));                  // and read so
  }
}

/**
 * Whether the row a step moved stands at its new place in this push, once: `js/sessions` then brings it into view when
 * it is the selected one, as it does for a pin.
 * @param {object} state `model/state.State`
 * @returns {boolean} true: moved just now
 */
export function arrived(state) {
  if (!sent) return false;                                           // no step asked
  const now = standing(state, sent.key);                             // where it is
  if (now === sent.stood) return false;                              // not moved yet
  sent = null;                                                       // once
  return now !== null;                                               // gone: nothing to show
}

/**
 * Where a session stands, in one word: its place and its group (at a group's edge a step changes the group alone).
 * @param {object} state `model/state.State`
 * @param {string} key the row's key
 * @returns {?string} the two; null: not listed
 */
function standing(state, key) {
  const at = state.rows.findIndex((row) => row.key === key);         // its place
  return at < 0 ? null : `${at} ${state.rows[at].in_group || ""}`;   // and its group
}

/**
 * A row, or a group, one place up or down; nothing where there is none.
 * @param {string} key the row's key, or the group's id
 * @param {number} delta -1 up, +1 down
 */
function step(key, delta) {
  const state = getState(), to = next(state, blocks(state), key, delta);  // the place it goes to
  if (!to) return;                                                   // an end of the list, or the pins' border
  if (lineOf(key)) return void sendGroup({ group: key, ...to });     // the whole of it
  sent = { key, stood: standing(state, key) };                       // to bring into view once it moved
  send({ session: key, ...to });                                     // there
}

/**
 * The place one step away; a row that names no conversation goes nowhere.
 * @param {object} state `model/state.State`
 * @param {object[]} now `group_rows.blocks` of it
 * @param {string} key the row's key, or the group's id
 * @param {number} delta -1 up, +1 down
 * @returns {?object} what is asked for it (`row_places.oneStep`), or null
 */
function next(state, now, key, delta) {
  const row = state.rows.find((each) => each.key === key);           // a session; none: a group's id
  if (row ? !row.session_id : !lineOf(key)) return null;             // nothing to keep a place by, or gone
  return oneStep(now, key, delta);                                   // the drag's own places
}
